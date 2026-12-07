"""Grounding checks (D19; E5, E6, E10)."""
from epc_engine.validate import numbers_in_text, validate_obligation


def _ob(reg, oid):
    return reg.obligation(oid)


def test_all_demo_obligations_grounded_except_known_flags(reg):
    for o in reg.obligations:
        assert o.validation.quote_found, o.obligation_id
        assert o.validation.numbers_grounded, o.obligation_id
        assert not o.calc_blocking_flags, o.obligation_id
        # Phase 6A: the only thing that may hold approval on the sample is an unnamed responsible party
        assert {f.code for f in o.flags if f.blocking} <= {"PARTY_UNVERIFIED"}, o.obligation_id
        assert o.evidence.page is not None


def test_fake_quote_blocks(reg):
    o = _ob(reg, "OBL-SCC18.1-01")
    o.evidence.quote = "within 21 days of the event"
    validate_obligation(o, reg.clause("SCC 18.1").current.text, [c.clause_id for c in reg.clauses])
    assert not o.validation.quote_found and o.blocked
    assert any(f.code == "UNGROUNDED_QUOTE" for f in o.flags)


def test_fake_number_blocks(reg):
    o = _ob(reg, "OBL-SCC18.1-01")
    o.parameters["days"] = 21
    validate_obligation(o, reg.clause("SCC 18.1").current.text, [c.clause_id for c in reg.clauses])
    assert o.validation.ungrounded_numbers == [21.0] and o.blocked


def test_missing_and_unknown_parameters_block(reg):
    o = _ob(reg, "OBL-SCC12.1-01")
    del o.parameters["cap_pct"]                       # optional -> still fine
    o.parameters.pop("period")
    o.parameters["bonus_pct"] = 1
    validate_obligation(o, reg.clause("SCC 12.1").current.text, [c.clause_id for c in reg.clauses])
    assert o.validation.missing_params == ["period"] and o.validation.unknown_params == ["bonus_pct"]
    assert o.blocked


def test_annexure_p3_flagged_missing(reg):
    o = _ob(reg, "OBL-SCC14.2-01")
    assert o.validation.missing_refs == ["Annexure P-3"]
    assert any(f.code == "MISSING_REFERENCE" for f in o.flags) and not o.calc_blocking_flags


def test_number_parsing_handles_written_forms():
    assert {18.0, 8.0, 2.5, 1.5}.issubset(numbers_in_text("18 (eighteen) months; 8-inch; 2.5%; 1.5 times"))


def test_amended_clause_cites_both_sources(reg):
    o = _ob(reg, "OBL-SCC12.1-01")
    assert o.clause_version == 2 and o.parameters["rate_pct"] == 1
    assert (o.evidence.doc_id, o.evidence.page) == ("appendix_b_scc", 2)
    ev = o.amendment_evidence[0]
    assert (ev.source, ev.doc_id, ev.page) == ("Corrigendum No. 2", "corrigendum_2", 1)
