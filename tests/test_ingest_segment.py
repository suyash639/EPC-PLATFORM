"""Segmentation: ids, pages, verbatim text, nothing dropped (design §13)."""
from epc_engine.ingest import load_pdf
from epc_engine.segment import segment
from tests.conftest import CLAUSE_TEXT, SAMPLE, text_doc

EXPECTED_PAGES = {"SCC 1.4": 1, "SCC 4.1": 1, "SCC 7.2": 1, "SCC 9.1": 1, "SCC 12.1": 2, "SCC 12.3": 2,
                  "SCC 14.1": 2, "SCC 14.2": 2, "SCC 16.2": 3, "SCC 18.1": 3, "SCC 19.1": 3, "SCC 22.1": 3,
                  "SCC 25.1": 3, "SCC 26.1": 3}


def test_fourteen_scc_clauses_with_pages_and_verbatim_text(sample_docs):
    clauses, warnings = segment(sample_docs[0])
    scc = {c.clause_id: c for c in clauses if c.kind == "clause"}
    assert set(scc) == set(EXPECTED_PAGES)
    for cid, page in EXPECTED_PAGES.items():
        assert scc[cid].page_start == page
        assert scc[cid].current.text == CLAUSE_TEXT[cid], cid
    assert warnings == []


def test_running_header_and_page_footer_removed(sample_docs):
    for c in segment(sample_docs[0])[0]:
        assert "FICTIONAL SAMPLE" not in c.current.text
        assert "Page 1 of 3" not in c.current.text


def test_corrigendum_heading_and_meta(sample_docs):
    clauses, _ = segment(sample_docs[1])
    corr = [c for c in clauses if c.kind == "corrigendum"]
    assert [c.clause_id for c in corr] == ["Corrigendum No. 2"]
    assert corr[0].heading_meta == "issued 10 days before the bid due date"
    assert sample_docs[1].doc_type == "corrigendum"


def test_inline_reference_is_not_mistaken_for_heading():
    # "SCC 12.1 shall not apply" at a line start must not start a new clause
    doc = text_doc("t", "SCC 12.3 Milestone Liquidated Damages. The ceiling in\nSCC 12.1 shall not apply to this clause.")
    clauses, _ = segment(doc)
    assert [c.clause_id for c in clauses] == ["SCC 12.3"]
    assert clauses[0].current.text.endswith("SCC 12.1 shall not apply to this clause.")


def test_preamble_kept_not_dropped():
    clauses, _ = segment(text_doc("t", "Some cover text.\nSCC 1.4 Time for Completion. Body."))
    assert clauses[0].kind == "preamble" and clauses[0].current.text == "Some cover text."


def test_unrecognised_numbering_warns_and_keeps_text():
    clauses, warnings = segment(load_pdf(SAMPLE / "variants" / "odd_numbering.pdf"))
    assert any("Clause 12(a)" in w for w in warnings)
    scc123 = next(c for c in clauses if c.clause_id == "SCC 12.3")
    assert "Bonus for Early Completion" in scc123.current.text      # kept, inside previous clause


def test_image_only_page_reported():
    doc = load_pdf(SAMPLE / "variants" / "appendix_b_scc_page2_image_only.pdf")
    assert any("Page 2 has no text layer" in w for w in doc.warnings)
    ids = {c.clause_id for c in segment(doc)[0]}
    assert "SCC 12.1" not in ids and "SCC 1.4" in ids


def test_clause_spanning_pages_tracks_page_end():
    clauses, _ = segment(text_doc("t", "SCC 1.4 Time for Completion. First part", "second part."))
    c = clauses[0]
    assert (c.page_start, c.page_end) == (1, 2)
    assert c.page_for_offset(c.current.text.index("second")) == 2
