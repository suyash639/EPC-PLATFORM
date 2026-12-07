"""Phase 5 §6: human review and safety guarantees, plus the D33-D35 approval safeguards."""
import itertools
import json
import random
from datetime import date

import pytest

from epc_engine import review, store
from epc_engine.ingest import load_pdf
from epc_engine.pipeline import build_register, decide_amendment
from epc_engine.rules import dates, money
from tests.conftest import SAMPLE, approve_checked, confirm_open


# ---------------------------------------------------------------- unapproved never exported
@pytest.mark.parametrize("seed", range(20))
def test_export_equals_exactly_the_approved_set(reg, seed):
    """Random mixes of approve / reject / legal / edit: the export always equals the approved set."""
    rnd = random.Random(seed)
    for o in reg.obligations:
        act = rnd.choice(["approve", "reject", "legal", "edit", "none"])
        role = "legal" if o.requires_legal else "contracts_manager"
        if act == "approve":
            approve_checked(reg, o.obligation_id, "R", role)
        elif act == "reject":
            review.reject(reg, o.obligation_id, "R", role, "test")
        elif act == "legal":
            review.send_to_legal(reg, o.obligation_id, "R", "contracts_manager")
        elif act == "edit":
            approve_checked(reg, o.obligation_id, "R", role)
            review.edit(reg, o.obligation_id, "R", role, {"summary": o.summary + " (edited)"}, "source: clause text (test)")
    approved = {o.obligation_id for o in reg.obligations if o.review.status == "approved"}
    exported = {r["obligation_id"] for r in json.loads(store.export_json(reg))["obligations"]}
    assert exported == approved
    assert all(r["approved_by"] == "R" for r in json.loads(store.export_json(reg))["obligations"])


# ---------------------------------------------------------------- legal-sensitive needs Legal
def test_every_legal_item_needs_legal_role(reg):
    legal = [o for o in reg.obligations if o.requires_legal]
    assert [o.obligation_id for o in legal] == ["OBL-SCC12.3-02"]
    for o in legal:
        for role in ("contracts_manager", "finance"):
            assert not review.can_approve(reg, o.obligation_id, role)[0]
        review.send_to_legal(reg, o.obligation_id, "CM", "contracts_manager")
        with pytest.raises(review.ReviewError):
            review.reject(reg, o.obligation_id, "CM", "contracts_manager", "x")
        approve_checked(reg, o.obligation_id, "Counsel", "legal")
        assert o.review.role == "legal"
    r02 = next(r for r in reg.risks if r.rule_code == "R02")
    review.acknowledge_risk(reg, r02.risk_id, "Counsel", "legal", "reviewed")
    assert r02.status == "acknowledged"


# ---------------------------------------------------------------- every change is audited
def test_every_review_action_creates_an_audit_event(reg, demo):
    n = len(reg.audit)
    steps = [
        ("approve", lambda: review.approve(reg, "OBL-SCC4.1-01", "A", "contracts_manager")),
        ("edit", lambda: review.edit(reg, "OBL-SCC4.1-01", "A", "contracts_manager", {"summary": "s"}, "why")),
        ("reject", lambda: review.reject(reg, "OBL-SCC9.1-02", "A", "contracts_manager", "wrong")),
        ("send_to_legal", lambda: review.send_to_legal(reg, "OBL-SCC12.3-02", "A", "contracts_manager")),
        ("set_interpretation", lambda: review.set_interpretation(
            reg, "OBL-SCC12.3-02", "part_period_rounding", "up", "A", "contracts_manager", "c")),
        ("clear_interpretation", lambda: review.clear_interpretation(
            reg, "OBL-SCC12.3-02", "part_period_rounding", "A", "contracts_manager")),
        ("acknowledge_risk", lambda: review.acknowledge_risk(
            reg, next(r for r in reg.risks if r.rule_code == "R10").risk_id, "A", "contracts_manager")),
    ]
    for action, call in steps:
        call()
        n += 1
        e = reg.audit[-1]
        assert len(reg.audit) == n and e.action == action and e.actor == "A" and e.role and e.at
    edit_ev = next(e for e in reg.audit if e.action == "edit")
    assert edit_ev.before != edit_ev.after and edit_ev.comment == "why"


def test_multi_field_edit_audits_each_field_with_before_and_after(reg):
    o = reg.obligation("OBL-SCC9.1-02")
    n = len(reg.audit)
    review.edit(reg, o.obligation_id, "A", "legal", {"summary": "x", "conditions": ["c"]}, "source: clause text (test)")
    evs = reg.audit[n:]
    assert len(evs) == 2 and {e.after if isinstance(e.after, str) else tuple(e.after) for e in evs} == {"x", ("c",)}
    assert len(o.review.edits) == 2 and o.provenance.origin == "human_edit"


def test_amendment_decisions_are_audited(reg, demo, sample_docs):
    reg2 = build_register(list(reg.documents) + [load_pdf(SAMPLE / "variants" / "corrigendum_3_undated_same_clause.pdf")], demo)
    reg3 = decide_amendment(reg2, demo, "confirm_order", "CM", "contracts_manager",
                            order=["Corrigendum No. 2", "Corrigendum No. 3"], comment="per tender file")
    e = reg3.audit[-1]
    assert e.action == "amendment_confirm_order" and e.after == ["Corrigendum No. 2", "Corrigendum No. 3"]


def test_audit_survives_save_and_load(reg, tmp_path):
    approve_checked(reg, "OBL-SCC4.1-01", "A", "contracts_manager")
    back = store.load(store.save(reg, tmp_path / "r.json"))
    assert [e.model_dump() for e in back.audit] == [e.model_dump() for e in reg.audit]


# ---------------------------------------------------------------- invalid evidence blocks approval
BAD_EDITS = {
    "UNGROUNDED_QUOTE": {"evidence.quote": "The Contractor shall pay 2% per week."},
    "UNGROUNDED_NUMBER": {"parameters": "rate_pct=2"},
    "MISSING_PARAMETER": {"parameters": "drop cap_basis... drop rate_basis"},
    "UNKNOWN_PARAMETER": {"parameters": "add bonus_pct"},
    "INVALID_PARAMETER": {"parameters": "rate_pct='1%'"},
}


@pytest.mark.parametrize("code", list(BAD_EDITS))
def test_each_blocking_flag_prevents_approval_until_fixed(reg, code):
    oid = "OBL-SCC12.1-01"
    o = reg.obligation(oid)
    good = dict(o.parameters)
    p = dict(good)
    if code == "UNGROUNDED_QUOTE":
        review.edit(reg, oid, "A", "contracts_manager", {"evidence.quote": BAD_EDITS[code]["evidence.quote"]}, "source: clause text (test)")
    else:
        if code == "UNGROUNDED_NUMBER":
            p["rate_pct"] = 2
        elif code == "MISSING_PARAMETER":
            p.pop("rate_basis")
        elif code == "UNKNOWN_PARAMETER":
            p["bonus_pct"] = 1
        elif code == "INVALID_PARAMETER":
            p["rate_pct"] = "1%"
        review.edit(reg, oid, "A", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    assert any(f.code == code and f.blocking for f in o.flags)
    for role in ("contracts_manager", "legal"):
        with pytest.raises(review.ReviewError, match="Blocked by validation"):
            review.approve(reg, oid, "A", role)
    # fixing it re-validates and unblocks
    fix = {"parameters": good}
    if code == "UNGROUNDED_QUOTE":
        fix = {"evidence.quote": "liquidated damages at 1% of the Contract Price for each week of delay or part thereof"}
    review.edit(reg, oid, "A", "contracts_manager", fix, "source: clause text (test)")
    assert not o.calc_blocking_flags
    confirm_open(reg, oid, "A", "contracts_manager")      # a shorter quote may no longer name the party
    assert not o.blocked
    approve_checked(reg, oid, "A", "contracts_manager")


# ---------------------------------------------------------------- previews until every source is approved
CALCS = {
    "ld_completion": (lambda r: money.ld_completion(r, 42), ["OBL-SCC12.1-01"]),
    "retention": (lambda r: money.retention(r, [(date(2027, 2, 1), 10.0)]), ["OBL-SCC9.1-02"]),
    "advance": (lambda r: money.advance_schedule(r, money.default_bills(r)), ["OBL-SCC7.2-01"]),
    "wastage": (lambda r: money.wastage_recovery(r, 1000, 960, 2000), ["OBL-SCC16.2-01"]),
    "variation": (lambda r: money.variation_check(r, 10.0), ["OBL-SCC19.1-01"]),
    "claim_notice": (lambda r: dates.claim_notice_deadline(r, date(2027, 5, 1)), ["OBL-SCC18.1-01"]),
    "payment_due": (lambda r: dates.payment_due(r, date(2027, 5, 1)), ["OBL-SCC9.1-01"]),
    "dlp": (lambda r: next(k for k in dates.key_dates(r) if k.name.startswith("DLP")),
            ["OBL-SCC22.1-01", "OBL-SCC12.3-01", "OBL-SCC1.4-01"]),
    "pbg_validity": (lambda r: next(k for k in dates.key_dates(r) if k.name.startswith("PBG validity")),
                     ["OBL-SCC4.1-02", "OBL-SCC22.1-01"]),
}


@pytest.mark.parametrize("name", list(CALCS))
def test_calculation_is_preview_until_all_sources_approved(reg, name):
    fn, sources = CALCS[name]
    assert fn(reg).basis_status == "preview"
    for oid in sources[:-1]:                                    # partial approval is still a preview
        approve_checked(reg, oid, "A", "legal")
        assert fn(reg).basis_status == "preview"
    approve_checked(reg, sources[-1], "A", "legal")
    assert fn(reg).basis_status == "approved"
    review.edit(reg, sources[0], "A", "legal", {"summary": "edited"}, "source: clause text (test)")   # an edit returns it to preview
    assert fn(reg).basis_status == "preview"


# ---------------------------------------------------------------- D33-D35 safeguards (approved 2026-12-07)
def test_d33_missing_corrigendum_wording_is_possibility(reg):
    r = next(r for r in reg.risks if r.rule_code == "R13")
    w = next(w for w in reg.warnings if "corrigendum" in w.lower() and "No. 1" in w)
    for text in (r.title, r.rationale, w):
        assert "possible" in text.lower() or "may" in text.lower() or "suggests" in text.lower()
    assert "not proof" in r.rationale and "not proof" in w


@pytest.mark.parametrize("days", range(0, 120))
def test_d34_single_figure_iff_both_readings_equal(reg, days):
    """Exhaustive over 0-119 days: one figure exactly when completed-weeks and part-week-up amounts are equal
    (hand rule: 0.5% x floor(d/7) vs 0.5% x ceil(d/7), equal iff d is a multiple of 7)."""
    r = money.ld_milestone(reg, days)
    if days % 7 == 0:
        assert r.value == pytest.approx(0.5 * days / 7)
    else:
        assert r.value is None and r.basis_status == "needs_reviewer_choice"


def test_d35_manual_amendment_keeps_reference_text_reviewer_time_and_audit(sample_docs, demo, tmp_path):
    docs = [sample_docs[0].model_copy(deep=True), load_pdf(SAMPLE / "variants" / "corrigendum_3_reworded.pdf")]
    reg = build_register(docs, demo)
    sentence = reg.amendments[0].sentence
    reg2 = decide_amendment(reg, demo, "record_manual", "C. Manager", "contracts_manager",
                            source_label="Corrigendum No. 3", target="SCC 12.1",
                            old_text="0.5% of the Contract Price for each week",
                            new_text="0.75% of the Contract Price for each week", sentence=sentence,
                            comment="read from the signed corrigendum")
    a = next(a for a in reg2.amendments if a.parsed_by == "human")
    # original document reference
    assert a.source_label == "Corrigendum No. 3" and a.source_doc_id == "corrigendum_3_reworded" and a.source_page == 1
    # before / after text
    assert a.old_text == "0.5% of the Contract Price for each week"
    assert a.new_text == "0.75% of the Contract Price for each week" and a.sentence == sentence
    # reviewer identity + timestamp
    assert (a.recorded_by, a.recorded_role) == ("C. Manager", "contracts_manager") and a.recorded_at[:4] == "2026"
    # audit history
    e = next(e for e in reg2.audit if e.action == "amendment_record_manual")
    assert e.actor == "C. Manager" and e.target_id == a.amend_id
    assert e.before["text"] == a.old_text and e.after["text"] == a.new_text
    assert "corrigendum_3_reworded p.1" in e.after["source"] and e.comment == "read from the signed corrigendum"
    # clause versions keep the original
    c = reg2.clause("SCC 12.1")
    assert c.current.version == 2 and "0.5% of the Contract Price for each week" in c.versions[0].text
    # survives save / load and a rebuild
    back = store.load(store.save(reg2, tmp_path / "m.json"))
    b = next(x for x in back.amendments if x.parsed_by == "human")
    assert (b.recorded_by, b.recorded_at, b.source_doc_id) == (a.recorded_by, a.recorded_at, a.source_doc_id)
    again = build_register(back.documents, demo, previous=back)
    assert next(x for x in again.amendments if x.parsed_by == "human").recorded_by == "C. Manager"


def test_d35_manual_amendment_must_name_a_real_corrigendum(reg, demo):
    with pytest.raises(review.ReviewError, match="not a corrigendum in the document set"):
        decide_amendment(reg, demo, "record_manual", "CM", "contracts_manager", source_label="SCC 12.1",
                         target="SCC 12.1", old_text="0.5%", new_text="1%")


def test_ui_rounding_choice_has_no_preselected_answer():
    """Found in Phase 5 (U1): the radio pre-selected 'count any part week', nudging the reviewer (D25)."""
    from tests.test_app_smoke import _run_sample
    at = _run_sample()
    next(s for s in at.selectbox if s.label == "Review an obligation").set_value("OBL-SCC12.3-02").run()
    radio = next(r for r in at.radio if r.key == "int_OBL-SCC12.3-02")
    assert radio.value is None
    assert next(b for b in at.button if b.key == "intbtn_OBL-SCC12.3-02").disabled
    radio.set_value("completed_weeks").run()
    btn = next(b for b in at.button if b.key == "intbtn_OBL-SCC12.3-02")
    assert not btn.disabled
    btn.click().run()
    assert not at.exception
    reg = at.session_state["reg"]
    assert reg.interpretation("OBL-SCC12.3-02", "part_period_rounding").value == "completed_weeks"
    assert reg.audit[-1].action == "set_interpretation"
