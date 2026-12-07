"""Conditions attached to the user's approval of D49 and D51 (2026-12-08).

D49 safeguard: a calculation that relies on an unconfirmed responsible party stays a labelled PREVIEW and the
obligation can never enter the approved register or the approved export, including through a saved or
hand-edited register file.

D51 condition: automated configuration tests for missing and invalid credentials; API keys stay local and
never appear in Git-tracked files, documentation, logs or reports.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import requests

from epc_engine import review, store
from epc_engine.extract import extract_clause
from epc_engine.llm.base import ConfigError, LLMError, redact
from epc_engine.llm.factory import get_provider
from epc_engine.llm.gemini import GeminiProvider
from epc_engine.llm.groq import GroqProvider
from epc_engine.rules import money
from tests.conftest import approve_checked, confirm_open

ROOT = Path(__file__).resolve().parents[1]
FAKE_KEY = "gsk_FAKEtestKEY_0123456789_never_real"


# ------------------------------------------------------------------ D49 safeguard
def test_d49_unconfirmed_party_calculation_is_a_labelled_preview_and_cannot_be_approved(reg):
    oid = "OBL-SCC9.1-02"                                   # retention: party not named by the text
    o = reg.obligation(oid)
    assert any(f.code == "PARTY_UNVERIFIED" for f in o.flags) and not o.calc_blocking_flags
    r = money.retention(reg, money.default_bills(reg))
    assert r.basis_status == "preview" and r.value is not None
    assert any("cannot be approved yet" in n and "PARTY_UNVERIFIED" in n for n in r.notes)
    with pytest.raises(review.ReviewError):
        review.approve(reg, oid, "CM", "contracts_manager")
    assert oid not in [x["obligation_id"] for x in store.approved_records(reg)]


def _force_approved(reg, oid):
    """Simulate a register saved before Phase 6A, or edited by hand: 'approved' without passing validation."""
    o = reg.obligation(oid)
    o.review.status = "approved"
    o.review.reviewer, o.review.role = "Old", "contracts_manager"
    return o


def test_d49_forced_approval_with_unconfirmed_party_never_reaches_approved_outputs(reg):
    oid = "OBL-SCC9.1-02"
    o = _force_approved(reg, oid)
    assert o.blocked                                                   # PARTY_UNVERIFIED still blocks
    assert oid not in [x["obligation_id"] for x in store.approved_records(reg)]
    assert oid not in json.dumps(json.loads(store.export_json(reg))["obligations"])
    assert money.retention(reg, money.default_bills(reg)).basis_status == "preview"


def test_d49_and_d53_saved_register_is_revalidated_and_stale_approvals_withdrawn(reg, tmp_path):
    # a contradicted value (D53) and an unconfirmed party (D49), both marked approved in the saved file
    oid_c = "OBL-SCC12.1-01"
    p = dict(reg.obligation(oid_c).parameters, rate_pct=10, cap_pct=1)
    review.edit(reg, oid_c, "CM", "contracts_manager", {"parameters": p}, "test")
    for oid in (oid_c, "OBL-SCC9.1-02"):
        o = _force_approved(reg, oid)
        o.flags = [f for f in o.flags if not f.blocking]               # stale file: flags stripped too
    path = store.save(reg, tmp_path / "old.json")
    loaded = store.load(path)
    for oid in (oid_c, "OBL-SCC9.1-02"):
        assert loaded.obligation(oid).review.status == "draft"
        ev = [e for e in loaded.audit if e.action == "approval_withdrawn_on_load" and e.target_id == oid]
        assert ev and ev[0].actor == "system" and ev[0].after["blocking"]
    assert store.approved_records(loaded) == []
    assert money.ld_completion(loaded, 42).value is None               # contradicted: no figure at all


def test_d49_genuinely_approved_items_survive_reload(reg, tmp_path):
    oid = "OBL-SCC9.1-02"
    confirm_open(reg, oid)
    approve_checked(reg, oid, "CM", "contracts_manager")
    loaded = store.load(store.save(reg, tmp_path / "ok.json"))
    assert loaded.obligation(oid).review.status == "approved"
    assert not any(e.action == "approval_withdrawn_on_load" for e in loaded.audit)
    assert oid in [x["obligation_id"] for x in store.approved_records(loaded)]


# ------------------------------------------------------------------ D51: missing credentials
@pytest.mark.parametrize("prov", ["groq", "gemini"])
@pytest.mark.parametrize("env_extra,missing", [
    ({}, ["API_KEY", "MODEL"]),
    ({"MODEL": "m"}, ["API_KEY"]),
    ({"API_KEY": FAKE_KEY}, ["MODEL"]),
    ({"API_KEY": "   ", "MODEL": "m"}, ["API_KEY"]),               # blank counts as missing
])
def test_d51_missing_credentials_raise_config_error_naming_variables_only(prov, env_extra, missing):
    env = {"LLM_PROVIDER": prov} | {f"{prov.upper()}_{k}": v for k, v in env_extra.items()}
    with pytest.raises(ConfigError) as e:
        get_provider(env=env)
    msg = str(e.value)
    for m in missing:
        assert f"{prov.upper()}_{m}" in msg
    assert FAKE_KEY not in msg and "NOT fall back" in msg


def test_d51_unknown_provider_is_refused_not_defaulted():
    with pytest.raises(ConfigError, match="Unknown LLM_PROVIDER"):
        get_provider(env={"LLM_PROVIDER": "openai"})


# ------------------------------------------------------------------ D51: invalid credentials
class _Resp:
    def __init__(self, status, body, headers=None):
        self.status_code, self._b, self.headers = status, body, headers or {}

    def json(self):
        return self._b

    def raise_for_status(self):
        if self.status_code >= 400:
            # mimic a provider that echoes the key back in its error text
            raise requests.HTTPError(f"{self.status_code} Client Error: invalid key {FAKE_KEY}", response=self)


@pytest.mark.parametrize("cls,status", [(GroqProvider, 401), (GroqProvider, 403), (GeminiProvider, 400),
                                        (GeminiProvider, 403)])
def test_d51_invalid_key_fails_once_without_fallback_and_key_is_redacted(reg, cls, status):
    calls = []

    def post(*a, **k):
        calls.append(k.get("headers", {}))
        return _Resp(status, {"error": {"message": "API key not valid"}})
    p = cls(FAKE_KEY, "m", post=post, sleep=lambda s: None)
    obs, st = extract_clause(reg.clause("SCC 4.1"), p, [])
    assert obs == [] and st.status == "failed" and "no demo fallback" in st.message
    assert len(calls) == 1                                      # an auth error is not retried
    assert FAKE_KEY not in st.message and "[REDACTED]" in st.message
    assert all(FAKE_KEY not in json.dumps(k) or "Authorization" in k or "x-goog-api-key" in k for k in calls)


def test_d51_redact_helper():
    assert redact(f"bad key {FAKE_KEY}!", FAKE_KEY) == "bad key [REDACTED]!"
    assert redact("nothing here", "") == "nothing here"


# ------------------------------------------------------------------ D51: keys never leave the machine
def _run(args, env):
    return subprocess.run([sys.executable, *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)


def test_d51_config_check_prints_names_and_status_never_values(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GROQ_", "GEMINI_", "LLM_"))}
    env.pop("EPC_IGNORE_LOCAL_ENV", None)
    env.update(GROQ_API_KEY=FAKE_KEY, GEMINI_MODEL="gemini-x")       # real env wins over any .env
    out = _run(["scripts/check_llm_config.py"], env)
    assert out.returncode == 0
    text = out.stdout + out.stderr
    assert FAKE_KEY not in text and "gemini-x" not in text
    assert "GROQ_API_KEY    set" in text
    assert "gemini: NOT configured" in text


def test_d51_live_evaluation_without_complete_credentials_reports_not_run_without_the_key(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GROQ_", "GEMINI_", "LLM_"))}
    env.update(EPC_IGNORE_LOCAL_ENV="1", GROQ_API_KEY=FAKE_KEY)        # key but no model
    out = _run(["scripts/evaluate.py", "--provider", "groq", "--out", str(tmp_path)], env)
    assert out.returncode == 2
    md, js = (tmp_path / "groq.md").read_text(), (tmp_path / "groq.json").read_text()
    assert "NOT RUN" in md and json.loads(js)["status"] == "not_run"
    for text in (md, js, out.stdout, out.stderr):
        assert FAKE_KEY not in text


def test_d51_env_file_is_git_ignored_and_no_tracked_file_contains_a_key():
    ignored = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=ROOT)
    assert ignored.returncode == 0, ".env must be git-ignored"
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert ".env" not in tracked
    import re
    key_rx = re.compile(r"gsk_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{30,}")
    for f in tracked:
        path = ROOT / f
        if path.suffix in {".png", ".pdf", ".docx", ".jpg"} or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        hits = [m for m in key_rx.findall(text) if "FAKE" not in m]
        assert not hits, f"possible API key in tracked file {f}"
