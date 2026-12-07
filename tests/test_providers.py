"""Provider layer: no network in tests; no silent fallback (D3, D22, D31)."""
import json

import pytest
import requests

from epc_engine.extract import extract_clause
from epc_engine.llm.base import ConfigError, LLMError, NotAvailableInDemo
from epc_engine.llm.demo import DemoProvider
from epc_engine.llm.factory import get_provider
from epc_engine.llm.gemini import GeminiProvider
from epc_engine.llm.groq import GroqProvider


class FakeResp:
    def __init__(self, status, payload):
        self.status_code, self._p = status, payload

    def json(self):
        return self._p

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)


def test_factory_defaults_to_demo_and_never_falls_back():
    assert get_provider(env={}).name == "demo"
    with pytest.raises(ConfigError):
        get_provider(env={"LLM_PROVIDER": "groq"})
    with pytest.raises(ConfigError):
        get_provider(env={"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "k"})        # model missing
    with pytest.raises(ConfigError):
        get_provider(env={"LLM_PROVIDER": "openai"})
    p = get_provider(env={"LLM_PROVIDER": "groq", "GROQ_API_KEY": "k", "GROQ_MODEL": "m"})
    assert p.is_live and p.name == "groq"


def test_demo_refuses_unknown_text():
    d = DemoProvider()
    with pytest.raises(NotAvailableInDemo):
        d.complete_json("", "", {}, {"clause_id": "SCC 12.1", "clause_text": "changed text"})


def test_groq_request_and_parse():
    seen = {}

    def post(url, headers, data, timeout):
        seen.update(url=url, headers=headers, body=json.loads(data))
        return FakeResp(200, {"choices": [{"message": {"content": '{"obligations": []}'}}]})

    out = GroqProvider("KEY", "model-x", post=post).complete_json("sys", "usr", {}, {})
    assert out == {"obligations": []}
    assert seen["body"]["model"] == "model-x" and seen["body"]["temperature"] == 0
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert seen["headers"]["Authorization"] == "Bearer KEY"


def test_gemini_request_and_parse():
    seen = {}

    def post(url, headers, data, timeout):
        seen.update(url=url, body=json.loads(data), headers=headers)
        return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": '```json\n{"obligations": []}\n```'}]}}]})

    out = GeminiProvider("KEY", "gem-x", post=post).complete_json("sys", "usr", {}, {})
    assert out == {"obligations": []}
    assert "gem-x:generateContent" in seen["url"] and seen["headers"]["x-goog-api-key"] == "KEY"
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"


def test_retry_on_429_then_fail_without_fallback():
    calls = []

    def post(url, headers, data, timeout):
        calls.append(1)
        return FakeResp(429, {})

    p = GroqProvider("K", "m", post=post, sleep=lambda s: None)
    with pytest.raises(LLMError):
        p.complete_json("s", "u", {}, {})
    assert len(calls) == 3


def test_no_retry_on_401():
    calls = []
    p = GroqProvider("K", "m", post=lambda *a, **k: calls.append(1) or FakeResp(401, {}), sleep=lambda s: None)
    with pytest.raises(LLMError):
        p.complete_json("s", "u", {}, {})
    assert len(calls) == 1


def test_live_failure_marks_clause_failed_not_demo(reg):
    p = GroqProvider("K", "m", post=lambda *a, **k: FakeResp(500, {}), sleep=lambda s: None)
    obs, status = extract_clause(reg.clause("SCC 18.1"), p, [])
    assert obs == [] and status.status == "failed" and "no demo fallback" in status.message


def test_invalid_json_gets_one_repair_retry(reg):
    answers = iter(['{"obligations": [{"category": "nonsense"}]}', '{"obligations": []}'])
    p = GroqProvider("K", "m", post=lambda *a, **k: FakeResp(200, {"choices": [{"message": {"content": next(answers)}}]}))
    obs, status = extract_clause(reg.clause("SCC 18.1"), p, [])
    assert status.status == "no_obligations"


def test_live_output_is_validated_like_demo(reg):
    """A live model that invents a number is blocked by the same grounding checks."""
    from epc_engine.validate import validate_obligation
    bad = {"obligations": [{"category": "notice", "obligation_type": "deadline", "obligated_party": "Contractor",
                            "summary": "Notify within 21 days", "quote": "within 14 days of the event giving rise to it",
                            "parameters": {"days": 21, "from_event": "event", "recipient": "EIC", "form": "in writing",
                                           "consequence": "deemed waived"}}]}
    p = GroqProvider("K", "m", post=lambda *a, **k: FakeResp(200, {"choices": [{"message": {"content": json.dumps(bad)}}]}))
    obs, status = extract_clause(reg.clause("SCC 18.1"), p, [])
    o = validate_obligation(obs[0], reg.clause("SCC 18.1").current.text, ["SCC 18.1"])
    assert o.provenance.origin == "ai" and o.blocked and o.validation.ungrounded_numbers == [21.0]
