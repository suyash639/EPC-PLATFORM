"""Phase 6A: field-level evidence. L1 (a number must play the role its parameter claims) and L2 (the
responsible party must be grounded in the text). Expected outcomes are read off the clause wording by hand.

Clause texts other than Appendix B are written here as adversarial variants. They use ordinary contract
wording so the checks cannot pass by being tuned to SCC 12.1."""
import json
from datetime import date

import pytest

from epc_engine import review, store
from epc_engine.models import Evidence, Obligation, Provenance
from epc_engine.pipeline import build_register
from epc_engine.rules import money
from epc_engine.validate import validate_obligation
from tests.conftest import approve_checked, confirm_open

SCC_12_1_V2 = ("If the Contractor fails to complete the Works within the Time for Completion, the Owner shall "
               "recover liquidated damages at 1% of the Contract Price for each week of delay or part thereof, "
               "subject to a maximum of 10% of the Contract Price.")
LD = {"rate_basis": "contract_price", "period": "week", "part_period_rounding": "up", "cap_basis": "contract_price"}


def mk(text, params, category="ld", otype="rate_rule", party="Contractor", quote=None, summary="", cid="SCC X"):
    o = Obligation(obligation_id="OBL-TEST-01", clause_id=cid, clause_version=1, category=category,
                   obligation_type=otype, obligated_party=party, summary=summary, parameters=params,
                   evidence=Evidence(doc_id="t", page=1, quote=quote or text),
                   provenance=Provenance(origin="ai", provider="test"))
    return validate_obligation(o, text, [cid])


def st(o, field):
    return o.evidence_for(field).status


def ld_value(reg, o, days):
    return money.ld(reg, o, days, "LD")


# ============================================================ L1 mandatory adversarial cases
def test_l1_1_correct_rate_and_cap_flow_through_the_pipeline_to_the_figure(reg):
    """Real sample, from the PDFs: the amended 1% and the 10% cap are supported, the rate's evidence cites
    Corrigendum No. 2, and after approval LD for 42 days is ₹6.00 Cr (6 weeks x 1% x ₹100 Cr)."""
    o = reg.obligation("OBL-SCC12.1-01")
    assert (o.parameters["rate_pct"], o.parameters["cap_pct"]) == (1, 10)
    assert st(o, "rate_pct") == "supported" and st(o, "cap_pct") == "supported"
    assert "Corrigendum No. 2" in o.evidence_for("rate_pct").source
    assert "Corrigendum" not in o.evidence_for("cap_pct").source          # the cap words are original
    assert "1% of the Contract Price for each week" in o.evidence_for("rate_pct").source_text
    r = money.ld_completion(reg, 42)
    assert r.basis_status == "preview" and r.value == pytest.approx(6.0)
    approve_checked(reg, "OBL-SCC12.1-01", "CM", "contracts_manager")
    r = money.ld_completion(reg, 42)
    assert r.basis_status == "approved" and r.value == pytest.approx(6.0)
    assert any("not amounts payable" in a for a in r.assumptions)


def test_l1_2_swapped_rate_and_cap_is_contradicted_and_gives_no_figure():
    o = mk(SCC_12_1_V2, {**LD, "rate_pct": 10, "cap_pct": 1})
    assert st(o, "rate_pct") == "contradicted" and st(o, "cap_pct") == "contradicted"
    assert "1" in o.evidence_for("rate_pct").reason              # says what the clause gives for the rate
    assert o.blocked and o.calc_blocking_flags


def test_l1_2_swapped_values_never_reach_a_calculation(reg):
    p = dict(reg.obligation("OBL-SCC12.1-01").parameters, rate_pct=10, cap_pct=1)
    review.edit(reg, "OBL-SCC12.1-01", "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    r = money.ld_completion(reg, 42)
    assert r.basis_status == "blocked" and r.value is None and r.display == "—"
    with pytest.raises(review.ReviewError, match="Blocked"):
        review.approve(reg, "OBL-SCC12.1-01", "CM", "contracts_manager")
    with pytest.raises(review.ReviewError, match="contradicts"):          # cannot be "confirmed" away
        review.decide_field(reg, "OBL-SCC12.1-01", "rate_pct", "CM", "contracts_manager", "looks fine")


NO_RATE = ("If the Contractor fails to complete the Works on time, liquidated damages shall be recovered for "
           "each week of delay, subject to a maximum of 10% of the Contract Price.")


def test_l1_3_missing_rate_never_calculates(reg):
    stated = mk(NO_RATE, {**LD, "rate_pct": "not_stated", "cap_pct": 10})
    assert any(f.code == "INVALID_PARAMETER" and f.blocking for f in stated.flags)
    assert ld_value(reg, stated, 42).basis_status == "blocked"
    borrowed = mk(NO_RATE, {**LD, "rate_pct": 10, "cap_pct": 10})          # model reuses the cap as a rate
    assert st(borrowed, "rate_pct") == "contradicted"
    assert ld_value(reg, borrowed, 42).value is None


NO_CAP = ("If the Contractor fails to complete the Works within the Time for Completion, liquidated damages "
          "at 1% of the Contract Price for each week of delay or part thereof shall be recovered.")


def test_l1_4_missing_cap(reg):
    ok = mk(NO_CAP, {k: v for k, v in LD.items() if k != "cap_basis"} | {"rate_pct": 1})
    assert st(ok, "rate_pct") == "supported" and ok.evidence_for("cap_pct") is None
    r = ld_value(reg, ok, 140)                                          # 20 weeks, no cap: 20%
    assert r.value == pytest.approx(20.0) and any("no cap" in n for n in r.notes)
    invented = mk(NO_CAP, {**LD, "rate_pct": 1, "cap_pct": 1})           # 1 exists, but as the rate
    assert st(invented, "cap_pct") == "contradicted"
    assert ld_value(reg, invented, 140).value is None


def test_l1_4_cap_omitted_although_clause_states_one_is_caught(reg):
    """The opposite failure: dropping a cap that IS there would overstate LD without any warning."""
    o = mk(SCC_12_1_V2, {k: v for k, v in LD.items() if k != "cap_basis"} | {"rate_pct": 1})
    assert st(o, "cap_pct") == "contradicted" and "not extracted" in o.evidence_for("cap_pct").reason
    assert ld_value(reg, o, 140).value is None


def test_l1_5_repeated_number_in_two_roles_is_supported_in_each():
    text = ("Liquidated damages shall be 10% of the Contract Price for each week of delay, subject to a maximum "
            "of 10% of the Contract Price.")
    o = mk(text, {**LD, "rate_pct": 10, "cap_pct": 10})
    assert st(o, "rate_pct") == "supported" and st(o, "cap_pct") == "supported"
    assert not o.calc_blocking_flags


def test_l1_5_two_values_for_one_role_needs_a_person():
    text = ("Liquidated damages shall be 1% of the Contract Price for each week of delay for the first four "
            "weeks, and 2% of the Contract Price for each week thereafter, subject to a maximum of 10% of the "
            "Contract Price.")
    o = mk(text, {**LD, "rate_pct": 1, "cap_pct": 10})
    assert st(o, "rate_pct") == "unverified" and "more than one value" in o.evidence_for("rate_pct").reason
    assert o.calc_blocking_flags


@pytest.mark.parametrize("text,params,field", [
    # rate charged per day, parameter says per week
    ("Liquidated damages at 1% of the Contract Price per day of delay, subject to a maximum of 10% of the "
     "Contract Price.", {**LD, "rate_pct": 1, "cap_pct": 10}, "rate_pct"),
    # the "10" is days, not a percentage
    ("The Contractor shall pay liquidated damages at 1% of the Contract Price per week, and shall notify the "
     "Engineer within 10 days.", {**LD, "rate_pct": 1, "cap_pct": 10}, "cap_pct"),
    # interest stated per month, parameter is per year
    ("A mobilisation advance of up to 10% of the Contract Price, at 1% interest per month, will be paid. The "
     "advance shall be recovered starting when 10% has been billed and ending when 80% has been billed.",
     {"max_pct": 10, "amount_basis": "contract_price", "interest_pct_pa": 1, "interest_type": "simple",
      "recovery_start_pct": 10, "recovery_end_pct": 80, "recovery_method": "not_stated"}, "interest_pct_pa"),
    # deadline unit: weeks in the text, days in the parameter
    ("Within 21 weeks of the LOA, the Contractor shall furnish the guarantee.",
     {"offset_value": 21, "offset_unit": "days", "from_event": "LOA"}, "offset_value"),
])
def test_l1_6_different_units_or_periods_are_contradicted(text, params, field):
    cat, ot = ("ld", "rate_rule") if "rate_pct" in params else (
        ("advance", "rate_rule") if "max_pct" in params else ("guarantee", "deadline"))
    o = mk(text, params, category=cat, otype=ot)
    assert st(o, field) == "contradicted", o.evidence_for(field).reason
    assert o.calc_blocking_flags


def test_l1_7_number_from_an_unrelated_sentence_is_not_accepted(reg):
    text = ("An advance of 10% of the Contract Price shall be paid. If the Contractor fails to complete the "
            "Works on time, liquidated damages at 1% of the Contract Price for each week of delay shall apply.")
    o = mk(text, {**LD, "rate_pct": 1, "cap_pct": 10})                   # 10 exists, but about the advance
    assert st(o, "cap_pct") in ("unverified", "contradicted")
    assert ld_value(reg, o, 140).value is None


def test_l1_8_amendment_changing_one_parameter_leaves_the_other_grounded():
    """A corrigendum raising the cap to 15%: the new cap is supported, the untouched rate still is, and a
    stale cap of 10 is rejected."""
    v1 = SCC_12_1_V2.replace("1% of the Contract Price for each week", "0.5% of the Contract Price for each week")
    v2 = v1.replace("maximum of 10%", "maximum of 15%")
    good = mk(v2, {**LD, "rate_pct": 0.5, "cap_pct": 15})
    assert st(good, "rate_pct") == "supported" and st(good, "cap_pct") == "supported"
    stale = mk(v2, {**LD, "rate_pct": 0.5, "cap_pct": 10})
    assert st(stale, "cap_pct") == "not_found" and stale.calc_blocking_flags


def test_l1_8_stale_rate_after_corrigendum_no_2_is_blocked(reg):
    p = dict(reg.obligation("OBL-SCC12.1-01").parameters, rate_pct=0.5)
    review.edit(reg, "OBL-SCC12.1-01", "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    assert money.ld_completion(reg, 42).basis_status == "blocked"


@pytest.mark.parametrize("field,bad", [("threshold_value", 2.5), ("wastage_allowance_pct", 1.5),
                                       ("recovery_multiplier", 2.5), ("max_pct", 80)])
def test_l1_other_financial_parameters_are_role_checked(reg, field, bad):
    oid = "OBL-SCC16.2-01" if field != "max_pct" else "OBL-SCC7.2-01"
    p = dict(reg.obligation(oid).parameters, **{field: bad})
    review.edit(reg, oid, "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    assert reg.obligation(oid).evidence_for(field).status == "contradicted"
    assert reg.obligation(oid).calc_blocking_flags


def test_l1_dlp_options_swapped_events_are_contradicted(reg):
    p = dict(reg.obligation("OBL-SCC22.1-01").parameters)
    p["options"] = [{"months": 18, "from_event": "final acceptance"}, {"months": 12, "from_event": "mechanical completion"}]
    review.edit(reg, "OBL-SCC22.1-01", "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    o = reg.obligation("OBL-SCC22.1-01")
    assert st(o, "options[0].months") == "contradicted" and st(o, "options[1].months") == "contradicted"


def test_l1_every_numeric_parameter_in_the_registry_has_a_role_check():
    from epc_engine.grounding import SPECS
    from epc_engine.llm.prompts import PARAM_REGISTRY
    from epc_engine.validate import NUMERIC
    for key, reg_ in PARAM_REGISTRY.items():
        for p in reg_["required"] + reg_["optional"]:
            if p in NUMERIC:
                assert p in SPECS.get(key, {}), f"{key}.{p} has no role check"


# ============================================================ L2 responsible party
SCC_16_2 = ("Pipes of 8-inch diameter and above will be supplied by the Owner free of cost. The Contractor shall "
            "account for all such material. Wastage beyond 2.5% shall be recovered from the Contractor at 1.5 "
            "times the issue rate.")
SUPPLY = "Pipes of 8-inch diameter and above will be supplied by the Owner free of cost."
ACCOUNT = "The Contractor shall account for all such material."
RECOVER = "Wastage beyond 2.5% shall be recovered from the Contractor at 1.5 times the issue rate."
MAT = {"threshold_value": 8, "threshold_unit": "inch diameter and above", "wastage_allowance_pct": 2.5,
       "recovery_multiplier": 1.5, "recovery_rate_basis": "issue rate", "supplied_by": "Owner"}


@pytest.mark.parametrize("quote,summary,right,wrong", [
    (SUPPLY, "Owner supplies pipes of 8-inch diameter and above free of cost", "Owner", "Contractor"),
    (ACCOUNT, "Contractor accounts for the Owner-supplied pipes", "Contractor", "Owner"),
    (RECOVER, "Wastage beyond 2.5% is recovered from the Contractor at 1.5 times the issue rate",
     "Contractor", "Owner"),
])
def test_l2_scc_16_2_each_duty_has_its_own_party(quote, summary, right, wrong):
    ok = mk(SCC_16_2, MAT, category="material", otype="restriction", party=right, quote=quote, summary=summary)
    assert st(ok, "obligated_party") == "supported", ok.evidence_for("obligated_party").reason
    e = ok.evidence_for("obligated_party")
    assert e.source_text == quote and e.action and e.page == 1
    rev = mk(SCC_16_2, MAT, category="material", otype="restriction", party=wrong, quote=quote, summary=summary)
    assert st(rev, "obligated_party") == "contradicted"
    assert "PARTY_MISMATCH" in {f.code for f in rev.flags if f.blocking}


def test_l2_scc_16_2_values_and_supplier_are_grounded():
    o = mk(SCC_16_2, MAT, category="material", otype="restriction", quote=RECOVER, summary="wastage recovery")
    for f in ("threshold_value", "wastage_allowance_pct", "recovery_multiplier", "supplied_by"):
        assert st(o, f) == "supported", (f, o.evidence_for(f).reason)
    swapped = mk(SCC_16_2, {**MAT, "supplied_by": "Contractor"}, category="material", otype="restriction",
                 quote=RECOVER, summary="wastage recovery")
    assert st(swapped, "supplied_by") == "contradicted"


def test_l2_scc_16_2_bundled_duties_of_both_parties_need_a_person(reg):
    """The demo fixture bundles the Owner's supply and the Contractor's duties in one obligation: the tool
    does not pick one; approval waits for a reviewer."""
    o = reg.obligation("OBL-SCC16.2-01")
    assert st(o, "obligated_party") == "unverified" and "different parties" in o.evidence_for("obligated_party").reason


def test_l2_owner_and_contractor_duties_independently():
    owner = "The Owner shall pay each certified bill within 30 days of certification."
    assert st(mk(owner, {}, category="payment", otype="condition", party="Owner"), "obligated_party") == "supported"
    assert st(mk(owner, {}, category="payment", otype="condition", party="Contractor"), "obligated_party") == "contradicted"
    con = "Within 21 days of the LOA, the Contractor shall furnish a Performance Bank Guarantee."
    assert st(mk(con, {}, category="payment", otype="condition", party="Contractor"), "obligated_party") == "supported"
    assert st(mk(con, {}, category="payment", otype="condition", party="Owner"), "obligated_party") == "contradicted"


@pytest.mark.parametrize("text,party,expected", [
    # passive with no agent: names nobody
    ("Wastage beyond 2.5% shall be recovered at 1.5 times the issue rate.", "Contractor", "unverified"),
    ("Running account bills shall be paid within 30 days of certification.", "Owner", "unverified"),
    # passive with an agent: names the party
    ("All pipes will be supplied by the Owner.", "Owner", "supported"),
    ("All pipes will be supplied by the Owner.", "Contractor", "contradicted"),
    # missing party in the extraction while the text names one
    ("The Contractor shall account for all material.", "", "contradicted"),
    # ambiguous responsibility
    ("Either party shall give 28 days notice of termination.", "Owner", "unverified"),
    ("The Owner or the Contractor shall notify the other within 7 days.", "Owner", "unverified"),
    # who holds the right / receives is not the responsible party
    ("The site shall be handed over to the Contractor progressively.", "Contractor", "contradicted"),
    ("The site shall be handed over to the Contractor progressively.", "Owner", "unverified"),
    ("The Owner may recover any sum due from the Contractor.", "Owner", "contradicted"),
    ("The Owner may recover any sum due from the Contractor.", "Contractor", "supported"),
])
def test_l2_passive_missing_and_ambiguous_parties(text, party, expected):
    o = mk(text, {}, category="payment", otype="condition", party=party)
    assert st(o, "obligated_party") == expected, o.evidence_for("obligated_party").reason
    if expected != "supported":
        assert o.blocked                                     # never silently accepted


def test_l2_on_the_sample_the_text_names_the_party_for_5_of_18(reg):
    named = sorted(o.obligation_id for o in reg.obligations if st(o, "obligated_party") == "supported")
    assert named == ["OBL-SCC12.1-01", "OBL-SCC25.1-01", "OBL-SCC26.1-01", "OBL-SCC4.1-01", "OBL-SCC4.1-02"]
    assert any(r.rule_code == "R16" for r in reg.risks)
    # an unconfirmed party holds approval, but numbers that are grounded still give a labelled preview
    assert money.retention(reg, [(date(2027, 3, 1), 10.0)]).basis_status == "preview"


# ============================================================ decisions, audit, safety
def test_confirm_requires_name_role_and_reason_and_is_audited(reg):
    oid = "OBL-SCC9.1-01"
    for who, role, why in (("", "contracts_manager", "x"), ("F", "finance", "x"), ("CM", "contracts_manager", " ")):
        with pytest.raises(review.ReviewError):
            review.decide_field(reg, oid, "obligated_party", who, role, why)
    assert not any(e.action == "confirm_field" for e in reg.audit)
    review.decide_field(reg, oid, "obligated_party", "CM", "contracts_manager", "Owner pays bills under 9.1")
    ev = [e for e in reg.audit if e.action == "confirm_field"][-1]
    assert ev.target_id == f"{oid}.obligated_party" and ev.before["status"] == "unverified" and ev.comment
    assert not reg.obligation(oid).blocked
    with pytest.raises(review.ReviewError, match="nothing to confirm"):
        review.decide_field(reg, "OBL-SCC4.1-01", "obligated_party", "CM", "contracts_manager", "x")


def test_editing_the_value_voids_the_confirmation(reg):
    oid = "OBL-SCC9.1-01"
    review.decide_field(reg, oid, "obligated_party", "CM", "contracts_manager", "checked")
    review.edit(reg, oid, "CM", "contracts_manager", {"obligated_party": "Contractor"}, "test")
    o = reg.obligation(oid)
    assert o.evidence_for("obligated_party").decision is None and o.blocked


def test_d53_contradicted_value_cannot_be_overridden_by_a_reason(reg):
    """D53 (user decision after Phase 6A): no reviewer override of a failed source check."""
    import inspect
    oid = "OBL-SCC12.1-01"
    p = dict(reg.obligation(oid).parameters, rate_pct=10, cap_pct=1)
    review.edit(reg, oid, "CM", "contracts_manager", {"parameters": p}, "source: clause text (test)")
    assert "override" not in inspect.signature(review.decide_field).parameters        # no override path exists
    for role in ("contracts_manager", "legal"):
        with pytest.raises(review.ReviewError, match="cannot be cleared with a reason"):
            review.decide_field(reg, oid, "rate_pct", "CM", role, "I am sure the validator is wrong")
    o = reg.obligation(oid)
    assert o.blocked and not any(e.action in ("confirm_field", "override_field") for e in reg.audit)
    assert money.ld_completion(reg, 42).value is None


def test_d53_edit_with_source_evidence_revalidates_then_normal_approval(reg):
    oid = "OBL-SCC12.1-01"
    good = dict(reg.obligation(oid).parameters)
    review.edit(reg, oid, "CM", "contracts_manager", {"parameters": dict(good, rate_pct=10, cap_pct=1)}, "test")
    # 1-2. an edit to a value must state the supporting source evidence
    with pytest.raises(review.ReviewError, match="source supports"):
        review.edit(reg, oid, "CM", "contracts_manager", {"parameters": good}, "  ")
    # 5. an edit that is still not supported by the clause stays blocked (and can be rejected)
    review.edit(reg, oid, "CM", "contracts_manager", {"parameters": dict(good, rate_pct=2)},
                "SCC 12.1 p.2 says 2%")
    assert reg.obligation(oid).blocked and money.ld_completion(reg, 42).value is None
    # 3-4. an edit the clause supports passes validation and goes through normal approval
    review.edit(reg, oid, "CM", "contracts_manager", {"parameters": good},
                "SCC 12.1 v2 p.2 as amended by Corrigendum No. 2 p.1: 1% per week, maximum 10%")
    o = reg.obligation(oid)
    assert not o.blocked and o.evidence_for("rate_pct").status == "supported"
    ev = [e for e in reg.audit if e.action == "edit"][-1]
    assert "Corrigendum No. 2" in ev.comment
    approve_checked(reg, oid, "CM", "contracts_manager")
    assert money.ld_completion(reg, 42).value == pytest.approx(6.0)


def test_d53_override_saved_before_the_policy_change_is_ignored(reg):
    from epc_engine.models import FieldDecision
    oid = "OBL-SCC12.1-01"
    p = dict(reg.obligation(oid).parameters, rate_pct=10, cap_pct=1)
    review.edit(reg, oid, "CM", "contracts_manager", {"parameters": p}, "test")
    o = reg.obligation(oid)
    for f in ("rate_pct", "cap_pct"):
        o.evidence_for(f).decision = FieldDecision(action="overridden", value=o.evidence_for(f).value,
                                                   reviewer="Old", role="contracts_manager", comment="legacy")
    review._revalidate(reg, o)
    assert o.blocked and any("overrides were withdrawn" in f.message for f in o.flags)
    assert not any("OVERRIDDEN" in f.code for f in o.flags)
    assert money.ld_completion(reg, 42).value is None
    with pytest.raises(review.ReviewError):
        review.approve(reg, oid, "CM", "contracts_manager")


def test_legal_item_evidence_is_decided_by_legal_only(reg):
    with pytest.raises(review.ReviewError, match="legal"):
        review.decide_field(reg, "OBL-SCC12.3-02", "obligated_party", "CM", "contracts_manager", "x")
    review.decide_field(reg, "OBL-SCC12.3-02", "obligated_party", "Counsel", "legal", "milestone LD on Contractor")


def test_decisions_survive_save_load_and_rebuild(reg, demo, tmp_path):
    review.decide_field(reg, "OBL-SCC9.1-01", "obligated_party", "CM", "contracts_manager", "checked")
    loaded = store.load(store.save(reg, tmp_path / "r.json"))
    assert loaded.obligation("OBL-SCC9.1-01").evidence_for("obligated_party").decision.reviewer == "CM"
    rebuilt = build_register(loaded.documents, demo, previous=loaded)
    e = rebuilt.obligation("OBL-SCC9.1-01").evidence_for("obligated_party")
    assert e.decision is not None and not rebuilt.obligation("OBL-SCC9.1-01").blocked


def test_export_carries_field_evidence_for_every_approved_item(reg):
    approve_checked(reg, "OBL-SCC9.1-01", "CM", "contracts_manager")
    row = json.loads(store.export_json(reg))["obligations"][0]
    fe = {e["field"]: e for e in row["field_evidence"]}
    assert fe["offset_value"]["status"] == "supported" and fe["offset_value"]["page"] == 1
    assert fe["obligated_party"]["decision"] == "confirmed" and fe["obligated_party"]["decided_by"] == "CM"


def test_approved_calculation_is_not_labelled_a_liability():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py").read_text()
    assert "not an approved liability" in src
