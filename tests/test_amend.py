"""Corrigendum mechanics (D8, D26, D27; E7-E9)."""
from datetime import date

from epc_engine.amend import apply_amendments, order_corrigenda, parse_corrigendum_info, precedence_rules
from epc_engine.models import HumanDecisions
from epc_engine.segment import segment
from tests.conftest import CLAUSE_TEXT, contract_doc, corr_doc


def _run(*corrs, decisions=None, bid_due=None):
    clauses, _ = segment(contract_doc())
    cc = []
    for i, (heading, body) in enumerate(corrs):
        cc += [c for c in segment(corr_doc(f"c{i}", heading, body))[0] if c.kind == "corrigendum"]
    infos, amendments, warnings = apply_amendments(clauses, cc, decisions or HumanDecisions(), bid_due)
    return {c.clause_id: c for c in clauses}, infos, amendments, warnings


C2 = ("Corrigendum No. 2 (issued 10 days before the bid due date).",
      'In SCC 12.1, the words "0.5% of the Contract Price for each week" are replaced by '
      '"1% of the Contract Price for each week". All other terms remain unchanged.')


def test_corrigendum_2_changes_scc_12_1_only(reg):
    c121, c123 = reg.clause("SCC 12.1"), reg.clause("SCC 12.3")
    assert len(c121.versions) == 2 and c121.versions[0].text == CLAUSE_TEXT["SCC 12.1"]
    assert "1% of the Contract Price for each week" in c121.current.text
    assert "0.5%" not in c121.current.text
    assert c121.current.created_by_amendment == "AMD-C2-01"
    # SCC 12.3 contains similar words and must be byte-identical (D8)
    assert len(c123.versions) == 1 and c123.current.text == CLAUSE_TEXT["SCC 12.3"]
    for cid, c in ((c.clause_id, c) for c in reg.clauses if c.kind == "clause" and c.clause_id != "SCC 12.1"):
        assert len(c.versions) == 1, cid
    a = reg.amendments[0]
    assert (a.status, a.parsed_by, a.target_clause_id, a.source_page) == ("applied", "deterministic", "SCC 12.1", 1)


def test_words_not_found_fail_loudly_and_change_nothing():
    clauses, _, amendments, _ = _run(("Corrigendum No. 3.", 'In SCC 12.3, the words "0.5% of the Contract Price '
                                      'for each week" are replaced by "1% of the Contract Price for each week".'))
    assert amendments[0].status == "failed_not_found"
    assert len(clauses["SCC 12.3"].versions) == 1


def test_ambiguous_words_fail():
    _, _, amendments, _ = _run(("Corrigendum No. 3.", 'In SCC 7.2, the words "10%" are replaced by "15%".'))
    assert amendments[0].status == "failed_ambiguous"


def test_missing_target_clause_fails():
    _, _, amendments, _ = _run(("Corrigendum No. 3.", 'In SCC 99.9, the words "a" are replaced by "b".'))
    assert amendments[0].status == "failed_not_found" and "not in the document set" in amendments[0].note


def test_non_standard_wording_is_not_applied():
    clauses, _, amendments, _ = _run(("Corrigendum No. 3.", "The rate of liquidated damages under SCC 12.1 is "
                                      "revised to 0.75% per week. All other terms remain unchanged."))
    assert [(a.status, a.parsed_by, a.target_clause_id) for a in amendments] == [("unparsed", "none", "SCC 12.1")]
    assert len(clauses["SCC 12.1"].versions) == 1


def test_overlapping_amendments_conflict_and_neither_applies():
    clauses, _, amendments, _ = _run(
        ("Corrigendum No. 2 (issued on 1 March 2026).", 'In SCC 12.1, the words "0.5% of the Contract Price" are replaced by "1% of the Contract Price".'),
        ("Corrigendum No. 3 (issued on 5 March 2026).", 'In SCC 12.1, the words "0.5% of the Contract Price for each week" are replaced by "2% of the Contract Price for each week".'))
    assert {a.status for a in amendments} == {"conflict"}
    assert len(clauses["SCC 12.1"].versions) == 1


def test_order_uses_dates_not_numbering():
    a = parse_corrigendum_info(segment(corr_doc("a", "Corrigendum No. 3 (issued on 1 March 2026).", "x."))[0][0])
    b = parse_corrigendum_info(segment(corr_doc("b", "Corrigendum No. 4 (issued on 20 February 2026).", "y."))[0][0])
    ordered = order_corrigenda([a, b], HumanDecisions(), None)
    assert [i.number for i in ordered] == [4, 3]
    assert "dates" in ordered[0].order_basis


def test_order_uses_explicit_reference_first():
    a = parse_corrigendum_info(segment(corr_doc("a", "Corrigendum No. 5 (issued on 1 March 2026).", "This supersedes Corrigendum No. 6."))[0][0])
    b = parse_corrigendum_info(segment(corr_doc("b", "Corrigendum No. 6 (issued on 5 March 2026).", "y."))[0][0])
    ordered = order_corrigenda([a, b], HumanDecisions(), None)
    assert [i.number for i in ordered] == [6, 5] and "explicit reference" in ordered[0].order_basis


def test_relative_dates_on_same_anchor_are_comparable():
    a = parse_corrigendum_info(segment(corr_doc("a", "Corrigendum No. 2 (issued 10 days before the bid due date).", "x."))[0][0])
    b = parse_corrigendum_info(segment(corr_doc("b", "Corrigendum No. 3 (issued 12 days before the bid due date).", "y."))[0][0])
    ordered = order_corrigenda([a, b], HumanDecisions(), None)
    assert [i.number for i in ordered] == [3, 2]          # No. 3 was issued earlier


def test_same_clause_ordered_only_by_numbering_is_not_applied_until_confirmed():
    c3 = ("Corrigendum No. 3.", 'In SCC 12.1, the words "subject to a maximum of 10% of the Contract Price" are '
          'replaced by "subject to a maximum of 5% of the Contract Price".')
    clauses, infos, amendments, _ = _run(C2, c3)
    assert {a.status for a in amendments} == {"order_unresolved"}
    assert len(clauses["SCC 12.1"].versions) == 1
    assert any("numbering" in i.order_basis for i in infos)
    # a human confirms the order -> both apply in that order
    clauses, infos, amendments, _ = _run(C2, c3, decisions=HumanDecisions(
        amendment_order=["Corrigendum No. 2", "Corrigendum No. 3"]))
    assert [a.status for a in amendments] == ["applied", "applied"]
    assert len(clauses["SCC 12.1"].versions) == 3
    assert "1% of the Contract Price for each week" in clauses["SCC 12.1"].current.text
    assert "maximum of 5%" in clauses["SCC 12.1"].current.text
    assert all(i.order_basis == "confirmed by a human reviewer" for i in infos)


def test_different_clauses_do_not_need_order():
    c3 = ("Corrigendum No. 3.", 'In SCC 9.1, the words "within 30 days" are replaced by "within 45 days".')
    clauses, _, amendments, _ = _run(C2, c3)
    assert [a.status for a in amendments] == ["applied", "applied"]


def test_gap_in_corrigendum_numbering_is_warned():
    _, _, _, warnings = _run(C2)
    assert any("Possible missing corrigendum: No. 1" in w and "not proof" in w for w in warnings)


def test_precedence_rules_labelled_as_assumptions(reg):
    rules = precedence_rules([c for c in reg.clauses if c.kind == "clause"])
    general = [r for r in rules if "corrigend" in r.rule.lower() or "SCC prevail" in r.rule]
    assert general and all(r.basis == "assumption" for r in general)


def test_precedence_clause_in_contract_is_shown_as_contract_basis():
    from epc_engine.ingest import document_from_pages
    doc = document_from_pages("p", "p.txt", ["SCC 2.1 Order of Precedence. The SCC shall prevail over the GCC."])
    rules = precedence_rules(segment(doc)[0])
    assert rules[0].basis == "contract" and rules[0].source == "SCC 2.1"
