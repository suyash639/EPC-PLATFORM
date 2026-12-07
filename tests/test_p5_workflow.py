"""Phase 5 §1: the complete workflow, stage by stage, starting from uploaded PDF bytes (as the app's uploader
passes them) and ending in the approved-only export. Each stage asserts its own output, so a failure names
the stage that broke."""
import csv
import io
import json
from datetime import date

import pytest

from epc_engine import review, store
from epc_engine.amend import apply_amendments
from epc_engine.ingest import load_pdf_bytes
from epc_engine.models import HumanDecisions, Inputs
from epc_engine.pipeline import SAMPLE_FILES, build_register
from epc_engine.rules import dates, money
from epc_engine.segment import segment
from tests.conftest import CLAUSE_TEXT, approve_checked, confirm_open


@pytest.fixture(scope="module")
def uploaded():
    return [load_pdf_bytes(p.read_bytes(), p.name) for p in SAMPLE_FILES]


def test_stage1_upload_and_text_extraction(uploaded):
    contract, corr = uploaded
    assert (contract.page_count, corr.page_count) == (3, 1)
    assert contract.doc_type == "contract" and corr.doc_type == "corrigendum"
    assert not contract.warnings and not corr.warnings            # every page has a text layer
    text = " ".join(p.text for p in contract.pages)
    assert "FICTIONAL SAMPLE" not in text and "Page 1 of 3" not in text   # running header/footer stripped


def test_stage2_segmentation_matches_source_verbatim(uploaded):
    clauses, warns = segment(uploaded[0])
    real = [c for c in clauses if c.kind == "clause"]
    assert [c.clause_id for c in real] == list(CLAUSE_TEXT) and not warns
    for c in real:
        assert c.current.text.endswith(CLAUSE_TEXT[c.clause_id])


def test_stage3_amendment_application(uploaded):
    clauses, _ = segment(uploaded[0])
    corr, _ = segment(uploaded[1])
    infos, ams, warns = apply_amendments(clauses, [c for c in corr if c.kind == "corrigendum"], HumanDecisions(), None)
    assert [(a.target_clause_id, a.status) for a in ams] == [("SCC 12.1", "applied")]
    by = {c.clause_id: c for c in clauses}
    assert "1% of the Contract Price for each week" in by["SCC 12.1"].current.text
    assert by["SCC 12.1"].versions[0].text.count("0.5% of the Contract Price for each week") == 1   # v1 kept
    assert "0.5% of the Contract Price per week" in by["SCC 12.3"].current.text                       # untouched
    assert any("Possible missing corrigendum" in w for w in warns)


def test_stages4_to_10_extract_validate_risk_review_calc_export(uploaded, demo):
    reg = build_register([d.model_copy(deep=True) for d in uploaded], demo,
                         Inputs(contract_price_cr=100, loa_date=date(2027, 1, 1)))
    # 4. extraction: every clause processed, every obligation a draft tagged [AI]
    assert {x.status for x in reg.extraction} == {"ok"} and len(reg.extraction) == 14
    assert len(reg.obligations) == 18 and {o.review.status for o in reg.obligations} == {"draft"}
    # 5. validation: all grounded, none blocked, page located by code
    assert not any(o.calc_blocking_flags for o in reg.obligations)
    # Phase 6A: every number supported by its role wording; parties named by the text for 5 of 18
    fe = [e for o in reg.obligations for e in o.field_evidence]
    assert all(e.status == "supported" for e in fe if e.field != "obligated_party")
    assert sum(e.status == "supported" for e in fe if e.field == "obligated_party") == 5
    assert all(o.validation.quote_found and o.validation.numbers_grounded and o.evidence.page for o in reg.obligations)
    # 6. risks
    assert {"R01", "R02", "R03", "R04", "R13"} <= {r.rule_code for r in reg.risks}
    # 9a. before approval: calculations are previews, export is empty
    assert money.ld_completion(reg, 42).basis_status == "preview"
    assert json.loads(store.export_json(reg))["obligations"] == []
    # 7. human approval, with the right roles
    for o in reg.obligations:
        if o.requires_legal:
            review.send_to_legal(reg, o.obligation_id, "C. Manager", "contracts_manager")
            approve_checked(reg, o.obligation_id, "L. Counsel", "legal", "12.3 x 26.1 reviewed")
        else:
            approve_checked(reg, o.obligation_id, "C. Manager", "contracts_manager")
    # 8. calculations now on approved inputs
    assert money.ld_completion(reg, 42).basis_status == "approved"
    assert money.ld_completion(reg, 42).value == pytest.approx(6.0)
    assert {k.basis_status for k in dates.key_dates(reg)} == {"approved"}
    # 9b. export: approved only, with provenance and the approver
    out = json.loads(store.export_json(reg))["obligations"]
    assert len(out) == 18
    ld = next(r for r in out if r["obligation_id"] == "OBL-SCC12.1-01")
    assert ld["parameters"]["rate_pct"] == 1 and ld["amended_by"] == ["Corrigendum No. 2 (corrigendum_2 p.1)"]
    assert ld["approved_by"] == "C. Manager" and ld["source_page"] == 2
    assert next(r for r in out if r["obligation_id"] == "OBL-SCC12.3-02")["approver_role"] == "legal"
    rows = list(csv.DictReader(io.StringIO(store.export_csv(reg))))
    assert len(rows) == 18
    # 10. audit trail covers every decision
    assert sum(e.action == "approve" for e in reg.audit) == 18
