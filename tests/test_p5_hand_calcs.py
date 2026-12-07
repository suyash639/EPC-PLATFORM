"""Phase 5 §4: financial calculations checked against hand-worked values.

Every expected number here was worked out by hand (shown in the comments) and typed in as a literal.
None is computed with engine code, so a shared bug cannot make engine and expectation agree.
CP = ₹100 Cr and LOA = 1 Jan 2027 unless stated. Figures are illustrative exposure, not amounts payable.
"""
from datetime import date

import pytest

from epc_engine import review
from epc_engine.rules import dates, money


# ---------------------------------------------------------------- SCC 12.1 as amended: 1%/week or part, cap 10%
@pytest.mark.parametrize("days,weeks,cr", [
    (1, 1, 1.00),     # 1/7 -> part week counts -> 1 wk x 1% x 100
    (7, 1, 1.00),
    (8, 2, 2.00),     # 1 wk + 1 day -> 2 wk
    (42, 6, 6.00),    # 6 wk exactly
    (63, 9, 9.00),
    (64, 10, 10.00),  # 9 wk + 1 day -> 10 wk -> 10% = cap
    (70, 10, 10.00),  # cap reached exactly
    (71, 11, 10.00),  # 11% capped at 10%
    (365, 53, 10.00),
])
def test_ld_12_1_amended(reg, days, weeks, cr):
    r = money.ld_completion(reg, days)
    assert r.inputs["weeks"] == weeks and r.value == pytest.approx(cr)


def test_ld_12_1_superseded_comparison_and_other_cp(reg):
    notes = " ".join(money.ld_completion(reg, 42).notes)
    assert "₹3.00 Cr" in notes                    # 6 wk x 0.5% x 100 = 3.00 under the old wording
    assert "after 10 weeks (was 20 weeks" in notes  # 10/1 = 10 wk; 10/0.5 = 20 wk
    reg.inputs.contract_price_cr = 250
    assert money.ld_completion(reg, 10).value == pytest.approx(5.00)   # 2 wk x 1% x 250


# ---------------------------------------------------------------- SCC 12.3: 0.5%/week, rounding NOT stated, no cap
@pytest.mark.parametrize("days,a,b", [
    (6, 0.00, 0.50),    # completed weeks 0 -> 0;  part week up 1 -> 0.5% x 100
    (52, 3.50, 4.00),   # 7 wk 3 d: 7 x 0.5 = 3.5;  8 x 0.5 = 4.0
    (60, 4.00, 4.50),   # 8 wk 4 d
])
def test_ld_12_3_two_readings(reg, days, a, b):
    r = money.ld_milestone(reg, days)
    assert r.value is None and r.basis_status == "needs_reviewer_choice"
    assert f"₹{a:.2f} Cr" in r.formula and f"₹{b:.2f} Cr" in r.formula
    review.set_interpretation(reg, "OBL-SCC12.3-02", "part_period_rounding", "completed_weeks", "CM",
                              "contracts_manager", "test")
    assert money.ld_milestone(reg, days).value == pytest.approx(a)
    review.set_interpretation(reg, "OBL-SCC12.3-02", "part_period_rounding", "up", "CM", "contracts_manager")
    assert money.ld_milestone(reg, days).value == pytest.approx(b)


@pytest.mark.parametrize("days,cr", [(0, 0.00), (56, 4.00), (210, 15.00)])
def test_ld_12_3_whole_weeks_single_figure(reg, days, cr):
    # 0 wk; 8 wk x 0.5 = 4.0; 30 wk x 0.5 = 15.0 (above 12.1's 10% ceiling: not capped, SCC 12.3 disapplies it)
    r = money.ld_milestone(reg, days)
    assert r.value == pytest.approx(cr) and "Reading A" in r.formula and "Reading B" in r.formula


def test_d34_single_figure_only_when_amounts_really_equal(reg):
    """D34 safeguard: single figure only if both readings give the same AMOUNT. With a hypothetical 2% cap,
    52 days gives 3.5% and 4.0%, both capped to 2% (₹2.00 Cr): equal, so one figure. 10 days gives 0.5% vs
    1.0%: different, so the reviewer must choose."""
    reg.obligation("OBL-SCC12.3-02").parameters["cap_pct"] = 2      # test-only, bypasses validation on purpose
    r = money.ld_milestone(reg, 52)
    assert r.value == pytest.approx(2.00) and "2% cap" in " ".join(r.notes)
    assert money.ld_milestone(reg, 10).basis_status == "needs_reviewer_choice"


# ---------------------------------------------------------------- SCC 7.2 mobilisation advance
def test_advance_three_bills_by_hand(reg):
    """Advance 10% x 100 = 10 Cr, disbursed 1 Jan 2027. Band 10-80 Cr billed (70 Cr). Recovery = 10/70 of
    billing inside the band. Interest 10% simple p.a., actual/365, on the OUTSTANDING balance (A10).
      bill 1  1 Jul 2027  10 Cr  cum 10  in band 0   rec 0         days 181  int 10 x .1 x 181/365 = 0.495890
      bill 2  1 Jan 2028  20 Cr  cum 30  in band 20  rec 2.857143  days 184  int 10 x .1 x 184/365 = 0.504110
      bill 3  1 Jul 2028  50 Cr  cum 80  in band 50  rec 7.142857  days 182  int 7.142857 x .1 x 182/365 = 0.356164
      total recovered 10.000000; interest on outstanding 1.356164; on full advance 10 x .1 x 547/365 = 1.498630
    """
    bills = [(date(2027, 7, 1), 10.0), (date(2028, 1, 1), 20.0), (date(2028, 7, 1), 50.0)]
    r = money.advance_schedule(reg, bills)
    rows = r.value
    assert [x["days_in_period"] for x in rows] == [181, 184, 182]
    assert [x["recovery_cr"] for x in rows] == pytest.approx([0.0, 2.857143, 7.142857], abs=1e-4)
    assert [x["interest_on_outstanding_cr"] for x in rows] == pytest.approx([0.495890, 0.504110, 0.356164], abs=1e-4)
    assert rows[-1]["outstanding_after_cr"] == pytest.approx(0.0, abs=1e-4)
    assert r.inputs["total_interest_on_outstanding_cr"] == pytest.approx(1.356164, abs=1e-4)
    assert r.inputs["total_interest_on_full_advance_cr"] == pytest.approx(1.498630, abs=1e-4)


def test_advance_partial_advance_and_billing_beyond_band(reg):
    """Advance 5% = 5 Cr. One bill of 100 Cr: in band 70, recovery 5 x 70/70 = 5 (all). Nothing billed later
    is recovered again."""
    r = money.advance_schedule(reg, [(date(2027, 6, 1), 100.0), (date(2027, 7, 1), 10.0)], advance_pct=5)
    assert [x["recovery_cr"] for x in r.value] == pytest.approx([5.0, 0.0])
    # asking for more than the clause allows is capped at 'up to 10%'
    assert money.advance_schedule(reg, [(date(2027, 6, 1), 1.0)], advance_pct=15).inputs["advance_pct"] == 10


# ---------------------------------------------------------------- SCC 9.1 retention 5% of each running bill
def test_retention_by_hand(reg):
    r = money.retention(reg, [(date(2027, 3, 1), 10.0), (date(2027, 4, 1), 20.0), (date(2027, 5, 1), 50.0)])
    assert [x["retention_cr"] for x in r.value] == pytest.approx([0.5, 1.0, 2.5])   # 5% each
    assert r.value[-1]["cumulative_retention_cr"] == pytest.approx(4.0)


# ---------------------------------------------------------------- SCC 16.2 owner-supplied material
@pytest.mark.parametrize("issued,acc,rate,amt", [
    (1000, 960, 2000, 45000),   # waste 40, allowance 2.5% x 1000 = 25, excess 15 x 1.5 x 2000
    (1000, 975, 2000, 0),       # waste 25 = allowance exactly
    (2000, 1900, 1000, 75000),  # waste 100, allowance 50, excess 50 x 1.5 x 1000
    (1000, 1000, 2000, 0),      # nothing wasted
])
def test_wastage_by_hand(reg, issued, acc, rate, amt):
    assert money.wastage_recovery(reg, issued, acc, rate).value == pytest.approx(amt)


# ---------------------------------------------------------------- SCC 22.1 / 4.1 DLP and PBG validity
def test_dlp_and_pbg_planned_by_hand(reg):
    """MC due = LOA + 14 m = 1 Mar 2028; completion = LOA + 18 m = 1 Jul 2028.
    DLP = later of (FA + 12 m = 1 Jul 2029, MC + 18 m = 1 Sep 2029) = 1 Sep 2029.
    PBG validity = 1 Sep 2029 + 90 d: Sep 30 d -> 1 Oct (+30), 31 Oct (+60), 30 Nov (+90) = 30 Nov 2029."""
    kd = {k.name: k.value for k in dates.key_dates(reg)}
    assert kd["Mechanical completion due (milestone)"] == date(2028, 3, 1)
    assert kd["Completion due (Time for Completion)"] == date(2028, 7, 1)
    assert kd["DLP end (planned)"] == date(2029, 9, 1)
    assert kd["PBG validity required until (planned)"] == date(2029, 11, 30)


def test_dlp_and_pbg_actual_dates_by_hand(reg):
    """Actual MC 15 May 2028 -> +18 m = 15 Nov 2029; actual FA 20 Dec 2028 -> +12 m = 20 Dec 2029.
    Later = 20 Dec 2029. +90 d: 31 Dec (+11), 31 Jan (+42), 28 Feb 2030 (+70), 20 Mar 2030 (+90)."""
    reg.inputs.actual_mc_date, reg.inputs.actual_fa_date = date(2028, 5, 15), date(2028, 12, 20)
    kd = {k.name: k.value for k in dates.key_dates(reg)}
    assert kd["DLP end"] == date(2029, 12, 20)
    assert kd["PBG validity required until"] == date(2030, 3, 20)


def test_claim_notice_and_payment_by_hand(reg):
    assert dates.claim_notice_deadline(reg, date(2027, 12, 25)).value == date(2028, 1, 8)     # +14 d
    assert dates.payment_due(reg, date(2028, 2, 20)).value == date(2028, 3, 21)              # +30 d, 29 Feb 2028
