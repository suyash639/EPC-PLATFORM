"""Phase 5 §3: adversarial and failure cases. Each test names the scenario from the Phase 5 brief. The
standard asserted throughout: fail visibly, change nothing silently, never invent data."""
import json
from datetime import date

import pytest
import requests

from epc_engine import review, store
from epc_engine.extract import extract_clause
from epc_engine.ingest import load_pdf, load_pdf_bytes
from epc_engine.llm.base import ConfigError
from epc_engine.llm.factory import get_provider
from epc_engine.llm.gemini import GeminiProvider
from epc_engine.llm.groq import GroqProvider
from epc_engine.models import Inputs
from epc_engine.pipeline import SAMPLE_FILES, build_register
from epc_engine.rules import dates, money
from tests.conftest import SAMPLE, contract_doc, corr_doc, text_doc, approve_checked, confirm_open
from tests.test_providers import FakeResp

V = SAMPLE / "variants"


def _sample(sample_docs):
    return [d.model_copy(deep=True) for d in sample_docs]


# 1 ------------------------------------------------------------ scanned / image-only
def test_image_only_page_variant(demo):
    reg = build_register([load_pdf(V / "appendix_b_scc_page2_image_only.pdf"), load_pdf(SAMPLE_FILES[1])], demo)
    assert any("page 2" in w.lower() and "no text layer" in w for w in reg.warnings)
    assert reg.clause("SCC 12.1") is None and reg.clause("SCC 4.1") is not None
    assert reg.amendments[0].status == "failed_not_found"               # its target is on the unreadable page
    assert any(r.rule_code == "R14" and r.severity == "critical" for r in reg.risks)
    assert money.ld_completion(reg, 42).basis_status == "missing"


def test_fully_scanned_document_produces_nothing_and_says_so(demo):
    import pymupdf
    src = pymupdf.open(V / "appendix_b_scc_page2_image_only.pdf")
    out = pymupdf.open()
    out.insert_pdf(src, from_page=1, to_page=1)                           # only the image page
    doc = load_pdf_bytes(out.tobytes(), "scanned.pdf")
    reg = build_register([doc], demo)
    assert [c for c in reg.clauses if c.kind == "clause"] == [] and reg.obligations == []
    assert any("no text layer" in w for w in reg.warnings)
    assert json.loads(store.export_json(reg))["obligations"] == []
    assert all(k.basis_status == "missing" for k in dates.key_dates(reg))


def test_corrupt_upload_is_rejected():
    with pytest.raises(ValueError, match="could not be opened as a PDF"):
        load_pdf_bytes(b"not a pdf at all", "fake.pdf")


# 2 ------------------------------------------------------------ missing Corrigendum No. 1 (D33 safeguard)
def test_missing_corrigendum_1_is_a_possibility_not_a_finding(reg):
    r = next(r for r in reg.risks if r.rule_code == "R13")
    assert r.title.startswith("Possible missing corrigendum")
    assert "not proof" in r.rationale and "may" in r.rationale
    assert "is missing" not in r.title.lower()


def test_no_r13_when_numbering_starts_at_1(demo):
    reg = build_register([contract_doc(), corr_doc("c1", "Corrigendum No. 1", "All other terms remain unchanged.")], demo)
    assert not any(r.rule_code == "R13" for r in reg.risks)


# 3 ------------------------------------------------------------ conflicting amendments
def test_conflicting_amendments_neither_applied(demo):
    c2 = corr_doc("c2", "Corrigendum No. 2 (issued on 1 March 2026).",
                  'In SCC 12.1, the words "0.5% of the Contract Price for each week" are replaced by "1% of the Contract Price for each week".')
    c3 = corr_doc("c3", "Corrigendum No. 3 (issued on 1 March 2026).",
                  'In SCC 12.1, the words "0.5% of the Contract Price" are replaced by "0.75% of the Contract Price".')
    reg = build_register([contract_doc(), c2, c3], demo)
    st = {a.source_label: a.status for a in reg.amendments}
    assert set(st.values()) <= {"conflict", "order_unresolved"} and "applied" not in st.values()
    assert reg.clause("SCC 12.1").current.version == 1
    assert any(r.rule_code == "R14" for r in reg.risks)


def test_undated_same_clause_variant_waits_for_human(sample_docs, demo):
    reg = build_register(_sample(sample_docs) + [load_pdf(V / "corrigendum_3_undated_same_clause.pdf")], demo)
    assert {a.status for a in reg.amendments} == {"order_unresolved"}


# 4 ------------------------------------------------------------ ambiguous clause numbering
def test_odd_numbering_variant_warns_and_keeps_text(demo):
    doc = load_pdf(V / "odd_numbering.pdf")
    reg = build_register([doc], demo)
    assert any("12(a)" in w for w in reg.warnings)
    assert any("12(a)" in c.current.text for c in reg.clauses)      # text kept inside the previous clause


def test_duplicate_clause_number_blocks_and_never_guesses(sample_docs, demo):
    """Found in Phase 5 (B11): the corrigendum used to amend one copy while LD read the other at 0.5%."""
    dup = text_doc("old_scc", "SCC 12.1 Liquidated Damages. If the Contractor fails to complete the Works within "
                   "the Time for Completion, the Owner shall recover liquidated damages at 0.5% of the Contract "
                   "Price for each week of delay or part thereof, subject to a maximum of 10% of the Contract Price.")
    reg = build_register(_sample(sample_docs) + [dup], demo)
    a = reg.amendments[0]
    assert a.status == "failed_ambiguous" and "more than one document" in a.note
    assert all(len(c.versions) == 1 for c in reg.clauses if c.clause_id == "SCC 12.1")
    ids = [o.obligation_id for o in reg.obligations]
    assert len(ids) == len(set(ids))                                    # no id collision
    ld = [o for o in reg.obligations if o.clause_id == "SCC 12.1"]
    assert ld and all(o.blocked for o in ld)
    assert money.ld_completion(reg, 42).basis_status == "blocked"
    assert any(r.rule_code == "R15" and r.severity == "critical" for r in reg.risks)


# 5 ------------------------------------------------------------ missing Annexure P-3
def test_missing_annexure(reg):
    o = reg.obligation("OBL-SCC14.2-01")
    assert not o.validation.refs_resolved and "Annexure P-3" in o.validation.missing_refs
    assert not o.calc_blocking_flags                                     # reviewable, but flagged
    assert any(r.rule_code == "R04" and "Annexure P-3" in r.clauses for r in reg.risks)


# 6 ------------------------------------------------------------ unclear triggering dates
def test_trigger_event_other_than_loa_is_not_dated_from_loa(reg):
    """Found in Phase 5 (B10): a deadline running from site handover was silently dated from the LOA."""
    o = reg.obligation("OBL-SCC1.4-01")
    o.parameters["from_event"] = "date of site handover"
    r = next(k for k in dates.key_dates(reg) if k.name.startswith("Completion due"))
    assert r.basis_status == "missing" and "site handover" in r.notes[0]


def test_dlp_option_with_undatable_event_is_not_half_computed(reg):
    """Found in Phase 5 (B9): 'whichever ends later' was computed from the one option that could be dated."""
    o = reg.obligation("OBL-SCC22.1-01")
    o.parameters["options"][0]["from_event"] = "taking-over certificate"
    kd = {k.name: k for k in dates.key_dates(reg)}
    dlp = next(v for k, v in kd.items() if k.startswith("DLP end"))
    assert dlp.basis_status == "missing" and "cannot be decided" in dlp.notes[0]
    assert next(v for k, v in kd.items() if k.startswith("PBG validity")).basis_status == "missing"


def test_planned_dates_are_labelled(reg):
    kd = dates.key_dates(reg)
    dlp = next(k for k in kd if k.name.startswith("DLP end"))
    assert "(planned)" in dlp.name and any(a.startswith("A16") for a in dlp.assumptions)


# 7 ------------------------------------------------------------ invalid financial parameters
@pytest.mark.parametrize("value", ["1%", "one percent", None, True, -1, 150])
def test_invalid_ld_rate_blocks_and_never_crashes(reg, value):
    """Found in Phase 5 (B2): a non-numeric rate crashed the risk engine; a negative or >100% rate passed."""
    p = dict(reg.obligation("OBL-SCC12.1-01").parameters, rate_pct=value)
    review.edit(reg, "OBL-SCC12.1-01", "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    o = reg.obligation("OBL-SCC12.1-01")
    assert o.blocked
    assert money.ld_completion(reg, 42).basis_status == "blocked"
    ok, why = review.can_approve(reg, "OBL-SCC12.1-01", "contracts_manager")
    assert not ok and "Blocked by validation" in why


def test_recovery_band_inverted_blocks(reg):
    p = dict(reg.obligation("OBL-SCC7.2-01").parameters, recovery_start_pct=80, recovery_end_pct=10)
    review.edit(reg, "OBL-SCC7.2-01", "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    assert any(f.code == "INVALID_PARAMETER" for f in reg.obligation("OBL-SCC7.2-01").flags)
    assert money.advance_schedule(reg, money.default_bills(reg)).basis_status == "blocked"


def test_hallucinated_number_gives_no_preview_figure(reg):
    """Found in Phase 5 (B1): an ungrounded 5% rate still produced a ₹10 Cr 'preview'."""
    p = dict(reg.obligation("OBL-SCC12.1-01").parameters, rate_pct=5)
    review.edit(reg, "OBL-SCC12.1-01", "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    r = money.ld_completion(reg, 42)
    assert r.value is None and r.basis_status == "blocked" and "UNGROUNDED_NUMBER" in r.notes[0]


@pytest.mark.parametrize("call", [
    lambda reg: money.ld_completion(reg, -10),
    lambda reg: money.retention(reg, [(date(2027, 2, 1), -10.0)]),
    lambda reg: money.advance_schedule(reg, [(date(2027, 2, 1), -10.0)]),
    lambda reg: money.wastage_recovery(reg, 1000, 900, -5),
    lambda reg: money.wastage_recovery(reg, 1000, 1200, 2000),
])
def test_invalid_user_inputs_give_no_figure(reg, call):
    """Found in Phase 5 (B3, B6): negative inputs produced negative LD, retention and wastage figures."""
    r = call(reg)
    assert r.basis_status == "invalid_input" and r.value is None


def test_contract_price_must_be_positive():
    with pytest.raises(ValueError):
        Inputs(contract_price_cr=0)
    with pytest.raises(ValueError):
        Inputs(contract_price_cr=-100)


# 8 ------------------------------------------------------------ unreadable clauses
def test_unreadable_clause_text_in_demo_mode_is_not_invented(demo):
    garbled = text_doc("garbled", "SCC 12.1 Liquidated Damages. Ïf thé Cöntractör fäils tö cömplete �� 0.5% �")
    reg = build_register([garbled], demo)
    x = reg.extraction[0]
    assert x.status == "not_available_in_demo" and reg.obligations == []


def test_unreadable_clause_in_live_mode_fails_after_one_repair(reg):
    calls = []

    def post(*a, **k):
        calls.append(1)
        return FakeResp(200, {"choices": [{"message": {"content": "I cannot read this clause."}}]})
    p = GroqProvider("K", "m", post=post, sleep=lambda s: None)
    obs, st = extract_clause(reg.clause("SCC 18.1"), p, [])
    assert obs == [] and st.status == "failed" and "no demo fallback" in st.message


# 9 ------------------------------------------------------------ unsupported amendment wording
def test_reworded_corrigendum_not_applied_in_demo(sample_docs, demo):
    reg = build_register([_sample(sample_docs)[0], load_pdf(V / "corrigendum_3_reworded.pdf")], demo)
    assert reg.amendments[0].status == "unparsed" and reg.clause("SCC 12.1").current.version == 1
    assert any(r.rule_code == "R14" for r in reg.risks)


def test_corrigendum_aimed_at_wrong_words(sample_docs, demo):
    reg = build_register([_sample(sample_docs)[0], load_pdf(V / "corrigendum_3_wrong_words.pdf")], demo)
    assert reg.amendments[0].status == "failed_not_found" and reg.clause("SCC 12.3").current.version == 1


# 10 ----------------------------------------------------------- missing API credentials
@pytest.mark.parametrize("env", [{"LLM_PROVIDER": "groq"}, {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "k"},
                                 {"LLM_PROVIDER": "groq", "GROQ_API_KEY": " ", "GROQ_MODEL": "m"}])
def test_missing_credentials_raise_and_never_fall_back(env):
    with pytest.raises(ConfigError, match="NOT fall back"):
        get_provider(env=env)


def test_app_with_live_mode_and_no_key_shows_error_and_builds_nothing(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from tests.test_app_smoke import APP
    for k in ("GROQ_API_KEY", "GROQ_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception
    assert any("NOT fall back" in e.value for e in at.error)
    next(b for b in at.button if "Load sample" in b.label).click().run()
    assert not at.exception and at.session_state["reg"] is None        # nothing built, no demo data shown


# 11 ----------------------------------------------------------- live provider timeout / invalid response
def test_groq_timeout_retries_then_fails_without_fallback(reg):
    calls = []

    def post(*a, **k):
        calls.append(k.get("timeout"))
        raise requests.Timeout("read timed out")
    p = GroqProvider("K", "m", timeout=5, post=post, sleep=lambda s: None)
    obs, st = extract_clause(reg.clause("SCC 4.1"), p, [])
    assert len(calls) == 6 and calls[0] == 5                            # 6 attempts, timeout passed through
    assert obs == [] and st.status == "failed" and "no demo fallback" in st.message


@pytest.mark.parametrize("payload", [{"choices": []}, {"unexpected": True}, {"choices": [{"message": {}}]}])
def test_groq_malformed_response_shape(reg, payload):
    p = GroqProvider("K", "m", post=lambda *a, **k: FakeResp(200, payload))
    obs, st = extract_clause(reg.clause("SCC 4.1"), p, [])
    assert st.status == "failed" and obs == []


def test_gemini_malformed_and_safety_block(reg):
    for payload in [{"candidates": []}, {"promptFeedback": {"blockReason": "SAFETY"}}]:
        p = GeminiProvider("K", "m", post=lambda *a, **k: FakeResp(200, payload))
        obs, st = extract_clause(reg.clause("SCC 4.1"), p, [])
        assert st.status == "failed" and obs == []


def test_live_schema_violation_after_repair_fails(reg):
    bad = json.dumps({"obligations": [{"category": "ld", "invented_field": 1}]})
    p = GroqProvider("K", "m", post=lambda *a, **k: FakeResp(200, {"choices": [{"message": {"content": bad}}]}))
    obs, st = extract_clause(reg.clause("SCC 4.1"), p, [])
    assert st.status == "failed" and "schema" in st.message


def test_partial_live_failure_only_affects_that_clause(sample_docs):
    """One clause times out; the rest are processed; no demo data fills the gap."""
    from epc_engine.llm.demo import DemoProvider
    demo = DemoProvider()

    def post(url, headers, data, timeout):
        body = json.loads(data)
        if "SCC 18.1" in body["messages"][1]["content"]:
            raise requests.Timeout("timed out")
        cid = body["messages"][1]["content"].split("\n")[0].replace("Clause id: ", "")
        text = body["messages"][1]["content"].split("<<<\n")[1].split("\n>>>")[0]
        out = demo.complete_json("", "", {}, {"clause_id": cid, "clause_text": text})
        return FakeResp(200, {"choices": [{"message": {"content": json.dumps(out)}}]})
    p = GroqProvider("K", "m", post=post, sleep=lambda s: None)
    reg = build_register(_sample(sample_docs), p)
    st = {x.clause_id: x.status for x in reg.extraction}
    assert st["SCC 18.1"] == "failed" and sum(v == "ok" for v in st.values()) == 13
    assert not reg.obligations_for("SCC 18.1")
    assert all(o.provenance.origin == "ai" for o in reg.obligations)
    assert dates.claim_notice_deadline(reg, date(2027, 5, 1)).basis_status == "missing"


# 12 ----------------------------------------------------------- reviewer permission violations
PERMISSION_CASES = [
    ("finance approves", lambda r: review.approve(r, "OBL-SCC4.1-01", "F", "finance")),
    ("blank name approves", lambda r: review.approve(r, "OBL-SCC4.1-01", " ", "contracts_manager")),
    ("finance rejects", lambda r: review.reject(r, "OBL-SCC4.1-01", "F", "finance", "x")),
    ("blank name rejects", lambda r: review.reject(r, "OBL-SCC4.1-01", "", "contracts_manager", "x")),
    ("reject without reason", lambda r: review.reject(r, "OBL-SCC4.1-01", "CM", "contracts_manager", " ")),
    ("CM approves legal item", lambda r: review.approve(r, "OBL-SCC12.3-02", "CM", "contracts_manager")),
    ("CM rejects legal item", lambda r: review.reject(r, "OBL-SCC12.3-02", "CM", "contracts_manager", "x")),
    ("finance edits", lambda r: review.edit(r, "OBL-SCC9.1-02", "F", "finance", {"summary": "x"}, "source: clause text (test)")),
    ("blank name edits", lambda r: review.edit(r, "OBL-SCC9.1-02", "", "contracts_manager", {"summary": "x"}, "source: clause text (test)")),
    ("edit non-editable field", lambda r: review.edit(r, "OBL-SCC9.1-02", "CM", "contracts_manager", {"category": "ld"}, "source: clause text (test)")),
    ("finance sets interpretation", lambda r: review.set_interpretation(
        r, "OBL-SCC12.3-02", "part_period_rounding", "up", "F", "finance")),
    ("finance clears interpretation", lambda r: review.clear_interpretation(
        r, "OBL-SCC12.3-02", "part_period_rounding", "F", "finance")),
    ("CM acknowledges legal risk", lambda r: review.acknowledge_risk(
        r, next(k for k in r.risks if k.rule_code == "R02").risk_id, "CM", "contracts_manager")),
    ("blank name sends to legal", lambda r: review.send_to_legal(r, "OBL-SCC4.1-01", "", "finance")),
]


@pytest.mark.parametrize("name,call", PERMISSION_CASES, ids=[c[0] for c in PERMISSION_CASES])
def test_permission_violation_refused_and_not_audited(reg, name, call):
    """Several of these were allowed before Phase 5 (B5)."""
    before = (len(reg.audit), [o.review.status for o in reg.obligations], len(reg.interpretations),
              [r.status for r in reg.risks])
    with pytest.raises(review.ReviewError):
        call(reg)
    after = (len(reg.audit), [o.review.status for o in reg.obligations], len(reg.interpretations),
             [r.status for r in reg.risks])
    assert before == after                                              # nothing changed, nothing logged


def test_amendment_decisions_need_cm_or_legal(reg, demo):
    from epc_engine.pipeline import decide_amendment
    with pytest.raises(review.ReviewError):
        decide_amendment(reg, demo, "confirm_order", "F", "finance", order=["Corrigendum No. 2"])
    with pytest.raises(review.ReviewError):
        decide_amendment(reg, demo, "record_manual", "CM", "contracts_manager", source_label="Corrigendum No. 9",
                         target="SCC 12.1", old_text="0.5%", new_text="1%")


# 13 ----------------------------------------------------------- export of unapproved obligations
def test_export_excludes_every_non_approved_state(reg, demo):
    approve_checked(reg, "OBL-SCC4.1-01", "CM", "contracts_manager")                 # stays approved
    approve_checked(reg, "OBL-SCC9.1-01", "CM", "contracts_manager")
    review.edit(reg, "OBL-SCC9.1-01", "CM", "contracts_manager", {"summary": "changed"}, "source: clause text (test)")   # back to draft
    review.reject(reg, "OBL-SCC14.1-01", "CM", "contracts_manager", "wrong")             # rejected
    review.send_to_legal(reg, "OBL-SCC12.3-02", "CM", "contracts_manager")              # needs_legal
    ids = [r["obligation_id"] for r in json.loads(store.export_json(reg))["obligations"]]
    assert ids == ["OBL-SCC4.1-01"]
    assert store.export_csv(reg).count("OBL-") == 1


def test_export_after_clause_changes_drops_stale_approval(reg, demo, sample_docs):
    """Approve 12.1, then a new corrigendum changes 12.1: the approval does not carry over."""
    from epc_engine.pipeline import decide_amendment
    approve_checked(reg, "OBL-SCC12.1-01", "CM", "contracts_manager")
    docs = list(reg.documents) + [load_pdf(V / "corrigendum_3_undated_same_clause.pdf")]
    reg2 = build_register(docs, demo, previous=reg)
    reg2 = decide_amendment(reg2, demo, "confirm_order", "CM", "contracts_manager",
                            order=["Corrigendum No. 2", "Corrigendum No. 3"])
    assert reg2.clause("SCC 12.1").current.version == 3
    assert not any(r["obligation_id"].startswith("OBL-SCC12.1")
                   for r in json.loads(store.export_json(reg2))["obligations"])


# ---------------------------------------------------------------- known limitations, pinned so they stay visible
def test_l1_swapped_rate_and_cap_is_blocked_and_never_calculated(reg):
    """Was KNOWN LIMITATION L1 in Phase 5 (swap passed every check; LD showed ₹1.00 Cr instead of ₹6.00 Cr).
    Phase 6A: each number must sit in its role's wording, so the swap is contradicted and nothing is calculated."""
    p = dict(reg.obligation("OBL-SCC12.1-01").parameters, rate_pct=10, cap_pct=1)
    review.edit(reg, "OBL-SCC12.1-01", "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    o = reg.obligation("OBL-SCC12.1-01")
    codes = {f.code for f in o.flags if f.blocking}
    assert {"FIELD_CONTRADICTED:rate_pct", "FIELD_CONTRADICTED:cap_pct"} <= codes
    r = money.ld_completion(reg, 42)
    assert r.basis_status == "blocked" and r.value is None


def test_l2_wrong_party_is_never_silently_accepted(reg):
    """Was KNOWN LIMITATION L2. Where the text names the party, a wrong one is contradicted; where it names
    nobody (SCC 9.1 'shall be paid'), approval waits for a person to confirm. Either way it is never accepted."""
    review.edit(reg, "OBL-SCC4.1-01", "CM", "contracts_manager", {"obligated_party": "Owner"}, "source: clause text (test)")
    assert "PARTY_MISMATCH" in {f.code for f in reg.obligation("OBL-SCC4.1-01").flags if f.blocking}
    review.edit(reg, "OBL-SCC9.1-01", "CM", "contracts_manager", {"obligated_party": "Contractor"}, "source: clause text (test)")
    o = reg.obligation("OBL-SCC9.1-01")
    assert "PARTY_UNVERIFIED" in {f.code for f in o.flags if f.blocking}
    with pytest.raises(review.ReviewError, match="Blocked"):
        review.approve(reg, "OBL-SCC9.1-01", "CM", "contracts_manager")
