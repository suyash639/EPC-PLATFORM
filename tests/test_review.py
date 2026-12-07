"""Human review gating and audit (D23; design §8)."""
import json

import pytest

from tests.conftest import approve_checked, confirm_open

from epc_engine import review, store
from epc_engine.review import ReviewError


def test_legal_flag_blocks_contracts_manager(reg):
    ok, why = review.can_approve(reg, "OBL-SCC12.3-02", "contracts_manager")
    assert not ok and "Legal" in why
    with pytest.raises(ReviewError):
        review.approve(reg, "OBL-SCC12.3-02", "CM", "contracts_manager")
    review.send_to_legal(reg, "OBL-SCC12.3-02", "CM", "contracts_manager", "12.3 x 26.1")
    assert reg.obligation("OBL-SCC12.3-02").review.status == "needs_legal"
    assert any(r.rule_code == "R02" and r.status == "sent_to_legal" for r in reg.risks)
    approve_checked(reg, "OBL-SCC12.3-02", "Counsel", "legal", "approved as extracted; cap question open")
    assert reg.obligation("OBL-SCC12.3-02").review.status == "approved"


def test_finance_cannot_approve(reg):
    assert not review.can_approve(reg, "OBL-SCC7.2-01", "finance")[0]


def test_blocked_item_cannot_be_approved_until_fixed(reg):
    review.edit(reg, "OBL-SCC18.1-01", "CM", "contracts_manager", {"parameters": {
        **reg.obligation("OBL-SCC18.1-01").parameters, "days": 21}}, "typo test")
    o = reg.obligation("OBL-SCC18.1-01")
    assert o.blocked and o.provenance.origin == "human_edit"
    with pytest.raises(ReviewError):
        review.approve(reg, o.obligation_id, "CM", "contracts_manager")
    assert any(r.rule_code == "R12" for r in reg.risks)
    review.edit(reg, o.obligation_id, "CM", "contracts_manager", {"parameters": {**o.parameters, "days": 14}}, "source: clause text (test)")
    approve_checked(reg, o.obligation_id, "CM", "contracts_manager")
    assert [e.field for e in o.review.edits] == ["parameters", "parameters"]


def test_reject_needs_reason_and_everything_is_audited(reg):
    with pytest.raises(ReviewError):
        review.reject(reg, "OBL-SCC1.4-02", "CM", "contracts_manager", "")
    review.reject(reg, "OBL-SCC1.4-02", "CM", "contracts_manager", "not an obligation")
    approve_checked(reg, "OBL-SCC1.4-01", "CM", "contracts_manager")
    actions = [(e.action, e.target_id, e.actor) for e in reg.audit]
    assert ("reject", "OBL-SCC1.4-02", "CM") in actions and ("approve", "OBL-SCC1.4-01", "CM") in actions


def test_interpretation_only_for_unstated_params_and_audited(reg):
    with pytest.raises(ReviewError):
        review.set_interpretation(reg, "OBL-SCC12.1-01", "part_period_rounding", "completed_weeks", "CM",
                                  "contracts_manager")       # clause states "or part thereof"
    with pytest.raises(ReviewError):
        review.set_interpretation(reg, "OBL-SCC12.3-02", "part_period_rounding", "up", "F", "finance")
    review.set_interpretation(reg, "OBL-SCC12.3-02", "part_period_rounding", "up", "CM", "contracts_manager")
    assert reg.audit[-1].action == "set_interpretation"


def test_export_contains_approved_only(reg):
    approve_checked(reg, "OBL-SCC12.1-01", "CM", "contracts_manager", "checked vs corrigendum")
    data = json.loads(store.export_json(reg))
    assert [o["obligation_id"] for o in data["obligations"]] == ["OBL-SCC12.1-01"]
    rec = data["obligations"][0]
    assert rec["approved_by"] == "CM" and rec["source_page"] == 2 and rec["prompt_version"] == "extract-v1"
    assert rec["amended_by"] == ["Corrigendum No. 2 (corrigendum_2 p.1)"]
    csv_text = store.export_csv(reg)
    assert csv_text.count("\n") == 2 and "OBL-SCC12.1-01" in csv_text


def test_save_load_roundtrip(reg, tmp_path):
    approve_checked(reg, "OBL-SCC4.1-01", "CM", "contracts_manager")
    p = store.save(reg, tmp_path / "r.json")
    back = store.load(p)
    assert back.obligation("OBL-SCC4.1-01").review.status == "approved"
    assert back.clause("SCC 12.1").current.version == 2
