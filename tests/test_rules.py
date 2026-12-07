"""Rule engine [Calc] (design §6; D20, D25, D28)."""
from datetime import date

import pytest

from tests.conftest import approve_checked, confirm_open

from epc_engine import review
from epc_engine.models import Inputs
from epc_engine.rules import dates, money


def _kd(reg):
    return {k.name: k for k in dates.key_dates(reg)}


def test_key_dates_planned(reg):
    kd = _kd(reg)
    assert kd["PBG due"].value == date(2027, 1, 22)
    assert kd["Mechanical completion due (milestone)"].value == date(2028, 3, 1)
    assert kd["Completion due (Time for Completion)"].value == date(2028, 7, 1)
    assert kd["DLP end (planned)"].value == date(2029, 9, 1)            # later of 2029-07-01, 2029-09-01
    assert kd["PBG validity required until (planned)"].value == date(2029, 11, 30)
    assert any("A16" in a for a in kd["DLP end (planned)"].assumptions)
    assert all(k.basis_status == "preview" for k in kd.values())           # nothing approved yet


def test_actual_dates_override_planned_dlp_later_of(reg):
    # MC+18m = 2029-07-15; FA+12m = 2030-06-01 -> later of = 2030-06-01
    reg.inputs.actual_mc_date = date(2028, 1, 15)
    reg.inputs.actual_fa_date = date(2029, 6, 1)
    kd = _kd(reg)
    assert kd["DLP end"].value == date(2030, 6, 1)
    assert kd["PBG validity required until"].value == date(2030, 8, 30)


def test_month_end_clamps(reg):
    reg.inputs.loa_date = date(2027, 1, 31)
    kd = _kd(reg)
    assert kd["Mechanical completion due (milestone)"].value == date(2028, 3, 31)
    reg.inputs.loa_date = date(2026, 10, 31)
    assert _kd(reg)["Completion due (Time for Completion)"].value == date(2028, 4, 30)


@pytest.mark.parametrize("days,weeks", [(1, 1), (7, 1), (8, 2), (42, 6)])
def test_ld_completion_rounds_part_weeks_up(reg, days, weeks):
    r = money.ld_completion(reg, days)
    assert r.inputs["weeks"] == weeks and r.value == pytest.approx(weeks * 1.0)


def test_ld_completion_capped_and_uses_corrigendum_rate(reg):
    assert money.ld_completion(reg, 42).value == pytest.approx(6.0)     # 6% of 100 Cr (Corr. 2 rate)
    r = money.ld_completion(reg, 12 * 7)
    assert r.value == pytest.approx(10.0) and "capped at 10%" in r.formula
    notes = " ".join(money.ld_completion(reg, 42).notes)
    assert "₹3.00 Cr" in notes and "after 10 weeks (was 20 weeks" in notes


def test_ld_completion_preview_until_approved(reg):
    assert money.ld_completion(reg, 42).basis_status == "preview"
    approve_checked(reg, "OBL-SCC12.1-01", "R1", "contracts_manager")
    assert money.ld_completion(reg, 42).basis_status == "approved"


def test_milestone_ld_needs_reviewer_choice_and_is_never_capped(reg):
    r = money.ld_milestone(reg, 52)                    # 7 weeks 3 days
    assert r.value is None and r.basis_status == "needs_reviewer_choice"
    assert "₹3.50 Cr" in r.display and "₹4.00 Cr" in r.display
    review.set_interpretation(reg, "OBL-SCC12.3-02", "part_period_rounding", "completed_weeks", "R1",
                              "contracts_manager")
    r = money.ld_milestone(reg, 52)
    assert r.value == pytest.approx(3.5) and "reviewer choice" in r.formula
    big = money.ld_milestone(reg, 30 * 7)              # 30 weeks -> 15%, above the 12.1 ceiling: no cap
    assert big.value == pytest.approx(15.0)
    assert any("Legal" in n for n in big.notes)


def test_milestone_whole_weeks_needs_no_choice(reg):
    r = money.ld_milestone(reg, 56)
    assert r.value == pytest.approx(4.0)


def test_advance_recovery_pro_rata_and_interest_basis_exposed(reg):
    bills = money.default_bills(reg)                   # 18 x 5.556 Cr
    r = money.advance_schedule(reg, bills)
    rows = r.value
    assert sum(x["recovery_cr"] for x in rows) == pytest.approx(10.0, abs=1e-3)
    first = next(x for x in rows if x["recovery_cr"] > 0)
    assert first["cumulative_billed_cr"] > 10.0 and first["cumulative_billed_cr"] - first["gross_cr"] < 10.0
    assert all(x["recovery_cr"] == 0 for x in rows if x["cumulative_billed_cr"] - x["gross_cr"] >= 80.0)
    assert any(a.startswith("A3") for a in r.assumptions) and any(a.startswith("A10") for a in r.assumptions)
    assert "OUTSTANDING" in next(a for a in r.assumptions if a.startswith("A10"))
    assert r.inputs["total_interest_on_outstanding_cr"] < r.inputs["total_interest_on_full_advance_cr"]
    # 1/7 of each rupee billed inside the band
    assert "14.3% of each rupee" in r.formula


def test_advance_interest_on_outstanding_balance_by_hand(reg):
    reg.inputs.advance_disbursed_date = date(2027, 1, 1)
    bills = [(date(2028, 1, 1), 20.0)]                 # 365 days; cumulative 20 -> 10 Cr in band
    row = money.advance_schedule(reg, bills).value[0]
    assert row["interest_on_outstanding_cr"] == pytest.approx(10.0 * 0.10)        # full 10 Cr outstanding
    assert row["recovery_cr"] == pytest.approx(10.0 * 10.0 / 70.0, abs=1e-4)


def test_retention_wastage_variation(reg):
    assert money.retention(reg, [(date(2027, 2, 1), 10.0)]).value[0]["retention_cr"] == pytest.approx(0.5)
    w = money.wastage_recovery(reg, issued=1000, accounted=960, issue_rate=2000)
    assert w.value == pytest.approx((40 - 25) * 1.5 * 2000)
    assert money.wastage_recovery(reg, issued=1000, accounted=980, issue_rate=2000).value == 0
    v = money.variation_check(reg, 30.0)
    assert v.value is False and "OUTSIDE" in v.display
    assert money.variation_check(reg, -20.0).value is True


def test_claim_notice_separates_requirement_from_consequence(reg):
    r = dates.claim_notice_deadline(reg, date(2027, 5, 10))
    assert r.value == date(2027, 5, 24)
    text = " ".join(r.notes)
    assert "Contractual requirement" in text and "legal review" in text


def test_rejected_obligation_makes_calc_missing(reg):
    review.reject(reg, "OBL-SCC12.1-01", "R1", "contracts_manager", "wrong")
    assert money.ld_completion(reg, 7).basis_status == "missing"
