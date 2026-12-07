"""Document -> obligation -> review -> calculation -> export, end to end on the generated PDFs."""
import json
from datetime import date

import pytest

from epc_engine import review, store
from epc_engine.ingest import load_pdf
from epc_engine.models import Inputs
from epc_engine.pipeline import SAMPLE_FILES, build_register, decide_amendment
from epc_engine.rules import money
from tests.conftest import SAMPLE, approve_checked, confirm_open


def test_full_workflow_demo(sample_docs, demo):
    reg = build_register([d.model_copy(deep=True) for d in sample_docs], demo,
                         Inputs(contract_price_cr=100, loa_date=date(2027, 1, 1)))
    assert len(reg.obligations) == 18 and all(x.status == "ok" for x in reg.extraction)
    assert all(o.review.status == "draft" and o.tag == "[AI]" for o in reg.obligations)
    for o in reg.obligations:
        if o.requires_legal:
            review.send_to_legal(reg, o.obligation_id, "CM", "contracts_manager")
            approve_checked(reg, o.obligation_id, "Counsel", "legal")
        else:
            approve_checked(reg, o.obligation_id, "CM", "contracts_manager")
    assert money.ld_completion(reg, 42).basis_status == "approved"
    out = json.loads(store.export_json(reg))
    assert len(out["obligations"]) == 18 and all(r["tag"] == "[Human]" for r in out["obligations"])


def test_rebuild_keeps_reviews_for_unchanged_clauses(reg, demo):
    approve_checked(reg, "OBL-SCC4.1-01", "CM", "contracts_manager")
    again = build_register(reg.documents, demo, previous=reg)
    assert again.obligation("OBL-SCC4.1-01").review.status == "approved"


def test_wrong_words_variant_fails_and_keeps_original(sample_docs, demo):
    docs = [sample_docs[0].model_copy(deep=True), load_pdf(SAMPLE / "variants" / "corrigendum_3_wrong_words.pdf")]
    reg = build_register(docs, demo)
    a = reg.amendments[0]
    assert (a.target_clause_id, a.status) == ("SCC 12.3", "failed_not_found")
    assert reg.clause("SCC 12.3").current.version == 1
    assert any(r.rule_code == "R14" and r.severity == "critical" for r in reg.risks)


def test_reworded_variant_demo_mode_then_human_records_it(sample_docs, demo):
    docs = [sample_docs[0].model_copy(deep=True), load_pdf(SAMPLE / "variants" / "corrigendum_3_reworded.pdf")]
    reg = build_register(docs, demo)
    assert reg.amendments[0].status == "unparsed"
    assert reg.clause("SCC 12.1").current.version == 1
    reg2 = decide_amendment(reg, demo, "record_manual", "CM", "contracts_manager",
                            source_label="Corrigendum No. 3", target="SCC 12.1",
                            old_text="0.5% of the Contract Price for each week",
                            new_text="0.75% of the Contract Price for each week",
                            sentence=reg.amendments[0].sentence)
    a = next(a for a in reg2.amendments if a.parsed_by == "human")
    assert a.status == "applied" and reg2.clause("SCC 12.1").current.version == 2
    # demo has no reference extraction for this new text -> nothing invented
    x = next(x for x in reg2.extraction if x.clause_id == "SCC 12.1")
    assert x.status == "not_available_in_demo" and not reg2.obligations_for("SCC 12.1")
    assert money.ld_completion(reg2, 7).basis_status == "missing"


def test_undated_corrigendum_same_clause_needs_order(sample_docs, demo):
    docs = [d.model_copy(deep=True) for d in sample_docs] + \
           [load_pdf(SAMPLE / "variants" / "corrigendum_3_undated_same_clause.pdf")]
    reg = build_register(docs, demo)
    assert {a.status for a in reg.amendments} == {"order_unresolved"}
    assert reg.clause("SCC 12.1").current.version == 1
    reg2 = decide_amendment(reg, demo, "confirm_order", "CM", "contracts_manager",
                            order=["Corrigendum No. 2", "Corrigendum No. 3"])
    assert [a.status for a in reg2.amendments] == ["applied", "applied"]
    assert reg2.clause("SCC 12.1").current.version == 3
    assert reg2.audit[-1].action == "amendment_confirm_order"


def test_image_only_page_cascades_visibly(demo):
    docs = [load_pdf(SAMPLE / "variants" / "appendix_b_scc_page2_image_only.pdf"), load_pdf(SAMPLE_FILES[1])]
    reg = build_register(docs, demo)
    assert any("no text layer" in w for w in reg.warnings)
    assert reg.amendments[0].status == "failed_not_found"
    assert money.ld_completion(reg, 7).basis_status == "missing"


def test_ai_parsed_amendment_is_draft_until_approved(sample_docs):
    """Live mode on a reworded corrigendum: AI draft is shown but not applied until a human approves."""
    from tests.test_providers import FakeResp
    from epc_engine.llm.groq import GroqProvider

    op = {"operations": [{"target_clause_id": "SCC 12.1", "op": "replace_words",
                          "old_text": "0.5% of the Contract Price for each week",
                          "new_text": "0.75% of the Contract Price for each week"}]}
    p = GroqProvider("K", "m", post=lambda *a, **k: FakeResp(200, {"choices": [{"message": {"content": json.dumps(op)}}]}))
    docs = [sample_docs[0].model_copy(deep=True), load_pdf(SAMPLE / "variants" / "corrigendum_3_reworded.pdf")]
    reg = build_register(docs, p)
    a = next(a for a in reg.amendments if a.parsed_by == "ai")
    assert a.status == "pending_review" and reg.clause("SCC 12.1").current.version == 1
    reg2 = decide_amendment(reg, p, "approve_ai", "CM", "contracts_manager", amend_id=a.amend_id)
    assert next(x for x in reg2.amendments if x.amend_id == a.amend_id).status == "applied"
    assert "0.75%" in reg2.clause("SCC 12.1").current.text
