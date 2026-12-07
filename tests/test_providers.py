import os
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
    assert len(calls) == 6                    # Phase 6A: 6 attempts, waits as the 429 says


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


def test_groq_rate_limit_waits_for_the_reset_the_provider_names():
    """Free-tier keys hit 429 on every few calls; the provider must wait as told, not give up after 1-2 s."""
    from epc_engine.llm.groq import MAX_RATE_WAIT, _seconds

    class R429(FakeResp):
        def __init__(self, headers):
            super().__init__(429, {})
            self.headers = headers
    replies = [R429({"x-ratelimit-reset-tokens": "52.3s"}), R429({"retry-after": "7"}),
               FakeResp(200, {"choices": [{"message": {"content": '{"obligations": []}'}}]})]
    waits = []
    p = GroqProvider("K", "m", post=lambda *a, **k: replies.pop(0), sleep=waits.append)
    assert p.complete_json("s", "u", {}, {}) == {"obligations": []}
    assert waits == [53.3, 8.0]
    assert _seconds("1m4.5s") == 64.5 and _seconds("120ms") == 0.12 and _seconds("x") is None
    replies[:] = [R429({"retry-after": "600"})] + [FakeResp(200, {"choices": [{"message": {"content": "{}"}}]})]
    waits.clear()
    p.complete_json("s", "u", {}, {})
    assert waits == [MAX_RATE_WAIT]                         # capped


def test_test_suite_never_reads_the_local_env_file(tmp_path, monkeypatch):
    from epc_engine.llm.localconfig import load_local_env
    assert os.environ.get("EPC_IGNORE_LOCAL_ENV") == "1" and not os.environ.get("GROQ_API_KEY")
    assert load_local_env() == []                                   # default path ignored under tests
    f = tmp_path / ".env"
    f.write_text("GROQ_MODEL=m\n")
    env = {}
    assert load_local_env(f, env) == ["GROQ_MODEL"]                # explicit path still works


def test_prompt_states_every_required_obligation_field():
    """Phase 6A post-review defect: prompt v1 never named the required fields, and Groq JSON mode does not
    enforce a schema, so the first live run failed 13/14 clauses on missing 'summary' / 'obligated_party'."""
    from epc_engine.llm.prompts import OBLIGATION_SCHEMA, SYSTEM
    from epc_engine.extract import ALLOWED
    item = OBLIGATION_SCHEMA["properties"]["obligations"]["items"]
    for f in item["required"]:
        assert f'"{f}"' in SYSTEM, f
    for f in ALLOWED:
        assert f'"{f}"' in SYSTEM, f


def test_missing_required_field_message_names_the_field(reg):
    import json as _j
    from epc_engine.extract import extract_clause
    bad = _j.dumps({"obligations": [{"category": "guarantee", "obligation_type": "deadline",
                                     "obligated_party": "Contractor", "parameters": {}, "quote": "x"}]})
    p = GroqProvider("K", "m", post=lambda *a, **k: FakeResp(200, {"choices": [{"message": {"content": bad}}]}))
    obs, st = extract_clause(reg.clause("SCC 4.1"), p, [])
    assert st.status == "failed" and "missing required field 'summary'" in st.message
