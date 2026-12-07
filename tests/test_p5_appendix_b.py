"""Phase 5 §2: clause-by-clause validation of the Appendix B sample against the gold set and the source text.

The clause text in data/sample was checked verbatim against the original assignment PDF by
scripts/verify_gold.py --original <pdf> (the PDF is not in the repo, D29); the test below re-runs that check
when the PDF is present on this machine and skips otherwise."""
import os
from datetime import date
from pathlib import Path

import pytest

from epc_engine.evaluate import field_checks, load_gold, match
from epc_engine.models import norm_text
from epc_engine.rules import dates, money
from tests.conftest import CLAUSE_TEXT

GOLD = load_gold()
REQUESTED = ["SCC 4.1", "SCC 7.2", "SCC 9.1", "SCC 12.1", "SCC 12.3", "SCC 14.1", "SCC 14.2", "SCC 16.2",
             "SCC 18.1", "SCC 22.1", "SCC 26.1"]
ORIGINAL = Path(os.environ.get("EPC_ORIGINAL_PDF") or
                Path.home() / "Downloads" / "Take-home assignment (basic) Product Manager, EPC Platform.pdf")


@pytest.mark.parametrize("cid", REQUESTED)
def test_clause_against_gold(reg, cid):
    c = reg.clause(cid)
    gc = next(g for g in GOLD["clauses"] if g["clause_id"] == cid)
    assert c is not None and c.page_start == gc["page"] and c.title == gc["title"]
    assert norm_text(c.versions[0].text).endswith(norm_text(CLAUSE_TEXT[cid]))
    assert len(c.versions) == (2 if cid == "SCC 12.1" else 1)          # only 12.1 is amended
    m = match(GOLD, reg.obligations)
    for g in [g for g in GOLD["obligations"] if g["clause_id"] == cid]:
        o = m[g["gid"]]
        assert o is not None, f"{g['gid']} not extracted"
        bad = [x for x in field_checks(g, o) if not x["ok"]]
        assert not bad, bad
        assert norm_text(o.evidence.quote) in norm_text(c.current.text) and o.evidence.page == gc["page"]


def test_scc_4_1_pbg_dates(reg):
    kd = {k.name: k for k in dates.key_dates(reg)}
    assert kd["PBG due"].value == date(2027, 1, 22)                                    # LOA + 21 days
    assert kd["PBG validity required until (planned)"].value == date(2029, 11, 30)     # DLP end + 90 days


def test_scc_7_2_unstated_terms_are_flagged_not_assumed(reg):
    o = reg.obligation("OBL-SCC7.2-01")
    assert o.parameters["recovery_method"] == "not_stated"
    assert any(f.code == "NOT_STATED:recovery_method" for f in o.flags)
    r = money.advance_schedule(reg, money.default_bills(reg))
    assert any(a.startswith("A3") for a in r.assumptions) and any(a.startswith("A10") for a in r.assumptions)


def test_scc_9_1_payment_and_retention(reg):
    assert dates.payment_due(reg, date(2028, 2, 20)).value == date(2028, 3, 21)        # leap-year February
    assert money.retention(reg, [(date(2027, 3, 1), 12.0)]).value[0]["retention_cr"] == pytest.approx(0.6)


def test_scc_12_1_uses_amended_rate_and_cites_both_sources(reg):
    o = reg.obligation("OBL-SCC12.1-01")
    assert o.parameters["rate_pct"] == 1 and o.clause_version == 2
    assert [a.source for a in o.amendment_evidence] == ["Corrigendum No. 2"]
    assert money.ld_completion(reg, 7).value == pytest.approx(1.0)


def test_scc_12_3_rounding_open_no_cap_and_legal(reg):
    o = reg.obligation("OBL-SCC12.3-02")
    assert "cap_pct" not in o.parameters and o.requires_legal
    assert money.ld_milestone(reg, 52).basis_status == "needs_reviewer_choice"


def test_scc_14_price_exception_and_missing_annexure(reg):
    o = reg.obligation("OBL-SCC14.2-01")
    assert any(f.code == "MISSING_REFERENCE" and "Annexure P-3" in f.message for f in o.flags)
    assert any(r.rule_code == "R05" for r in reg.risks) and any(r.rule_code == "R04" for r in reg.risks)
    assert reg.obligation("OBL-SCC14.1-01").parameters["price_basis"] == "firm"


def test_scc_16_2_wastage(reg):
    assert money.wastage_recovery(reg, 1000, 960, 2000).value == pytest.approx(45000)


def test_scc_18_1_requirement_vs_consequence(reg):
    r = dates.claim_notice_deadline(reg, date(2027, 12, 25))
    assert r.value == date(2028, 1, 8)
    assert "Contractual requirement" in r.notes[-2] and "legal review" in r.notes[-1]


def test_scc_22_1_dlp_later_of(reg):
    kd = {k.name: k for k in dates.key_dates(reg)}
    assert kd["DLP end (planned)"].value == date(2029, 9, 1)


def test_scc_26_1_not_applied_to_milestone_ld(reg):
    r = money.ld_milestone(reg, 30 * 7)
    assert r.value is None or r.value == pytest.approx(15.0)       # never capped at 100% or 10%
    risk = next(r for r in reg.risks if r.rule_code == "R02")
    assert "SCC 26.1" in risk.clauses and risk.requires_role == "legal"


def _has_original_pdf() -> bool:
    try:
        return ORIGINAL.is_file()
    except OSError:
        return False


@pytest.mark.skipif(not _has_original_pdf(), reason="original assignment PDF not accessible (not in repo, D29)")
def test_sample_text_is_verbatim_from_original_assignment():
    import importlib.util
    spec = importlib.util.spec_from_file_location("vg", Path(__file__).resolve().parents[1] / "scripts" / "verify_gold.py")
    vg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vg)
    assert vg.check(str(ORIGINAL)) == []


def test_gold_set_is_internally_consistent():
    import importlib.util
    spec = importlib.util.spec_from_file_location("vg", Path(__file__).resolve().parents[1] / "scripts" / "verify_gold.py")
    vg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vg)
    assert vg.check(None) == []
