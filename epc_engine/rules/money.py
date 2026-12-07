"""Money rules [Calc]: LD, retention, mobilisation advance (+ interest), wastage, variation band.

All ₹ outputs are illustrative exposure on an illustrative Contract Price (A1), not amounts payable.
"""
from __future__ import annotations

import math
import re
from datetime import date
from typing import Optional

from ..models import CalcResult, ContractRegister, Obligation
from .common import ILLUSTRATIVE, basis, blocked, cr, find, invalid, missing, notes_for

ROUNDING_CHOICES = {
    "up": "count any part week as a full week",
    "completed_weeks": "count completed weeks only",
}


def ld_obligations(reg: ContractRegister) -> list[Obligation]:
    return [o for o in reg.obligations if o.category == "ld" and o.review.status != "rejected"]


def is_milestone_ld(o: Obligation) -> bool:
    return any(r.type == "disapplies" for r in o.relationships) or "milestone" in f"{o.summary} {o.trigger}".lower()


def completion_ld_ob(reg): return next((o for o in ld_obligations(reg) if not is_milestone_ld(o)), None)
def milestone_ld_ob(reg): return next((o for o in ld_obligations(reg) if is_milestone_ld(o)), None)


def _weeks(days_late: int, rounding: str) -> int:
    return math.ceil(days_late / 7) if rounding == "up" else days_late // 7


def _rounding_for(reg: ContractRegister, o: Obligation) -> tuple[Optional[str], str]:
    stated = o.parameters.get("part_period_rounding")
    if stated in ROUNDING_CHOICES:
        return stated, f"from clause text ({o.clause_id})"
    it = reg.interpretation(o.obligation_id, "part_period_rounding")
    if it:
        return it.value, (f"reviewer choice by {it.reviewer} ({it.role}) on {it.at[:10]}: "
                          f"{ROUNDING_CHOICES[it.value]}. The clause is silent")
    return None, "clause is silent and no reviewer has chosen"


def ld(reg: ContractRegister, o: Optional[Obligation], days_late: int, label: str) -> CalcResult:
    if o is None:
        return missing(label, "LD obligation not extracted or rejected.")
    if (b := blocked(label, [o])):
        return b
    if days_late < 0:
        return invalid(label, f"days late must be 0 or more (got {days_late}).")
    cp = reg.inputs.contract_price_cr
    p = o.parameters
    rate, cap = float(p["rate_pct"]), p.get("cap_pct")
    rounding, why = _rounding_for(reg, o)
    notes = notes_for([o])
    assumptions = [ILLUSTRATIVE]
    if is_milestone_ld(o):
        notes.append(f"{o.clause_id} states that another clause's ceiling does not apply. No cap from any "
                     f"other clause (including any aggregate liability cap) is applied or asserted: the "
                     f"interaction is routed to Legal (D9).")
    elif cap is None:
        notes.append(f"{o.clause_id} as extracted states no cap, so none is applied. The validator checked "
                     f"the clause for cap wording (Phase 6A); confirm against the clause if in doubt.")

    def amount(r: str) -> tuple[int, float, float]:
        w = _weeks(days_late, r)
        pct = rate * w
        if cap is not None:
            pct = min(pct, float(cap))
        return w, pct, pct / 100 * cp

    if rounding is None:
        w_up, pct_up, a_up = amount("up")
        w_dn, pct_dn, a_dn = amount("completed_weeks")
        # D34 safeguard: one figure only when both readings genuinely give the same amount
        # (computed both ways and compared, not inferred from the day count).
        if math.isclose(a_up, a_dn, rel_tol=0, abs_tol=1e-9):
            why_same = (f"{days_late} days is a whole number of weeks" if w_up == w_dn else
                        f"both readings reach the {float(cap):g}% cap")
            return CalcResult(
                name=label, value=round(a_up, 4), display=cr(a_up),
                formula=(f"Reading A ({ROUNDING_CHOICES['completed_weeks']}): {w_dn} wk → {pct_dn:g}% = {cr(a_dn)}. "
                         f"Reading B ({ROUNDING_CHOICES['up']}): {w_up} wk → {pct_up:g}% = {cr(a_up)}. "
                         f"Both equal, so one figure is shown (CP {cr(cp)})."),
                inputs={"days_late": days_late, "weeks_reading_a": w_dn, "weeks_reading_b": w_up,
                        "rate_pct": rate, "contract_price_cr": cp},
                source_clauses=[o.clause_id], assumptions=assumptions, basis_status=basis([o]),
                notes=notes + [f"Part weeks: {why}. Both readings were computed and give the same amount "
                               f"({why_same}), so the open question does not change this figure (D34)."])
        return CalcResult(
            name=label, value=None, basis_status="needs_reviewer_choice",
            display=f"Reviewer must choose: {cr(a_dn)} – {cr(a_up)}",
            formula=(f"{rate:g}% × weeks × CP; part weeks: {why}. "
                     f"Reading A ({ROUNDING_CHOICES['completed_weeks']}): {w_dn} wk → {pct_dn:g}% = {cr(a_dn)}. "
                     f"Reading B ({ROUNDING_CHOICES['up']}): {w_up} wk → {pct_up:g}% = {cr(a_up)}."),
            inputs={"days_late": days_late, "rate_pct": rate, "contract_price_cr": cp},
            source_clauses=[o.clause_id], assumptions=assumptions,
            notes=notes + ["No single figure is shown until a reviewer records how part weeks are counted (D25)."])
    w, pct, amt = amount(rounding)
    capped = cap is not None and rate * w > float(cap)
    formula = (f"{rate:g}% × {w} week(s) [{days_late} days; part weeks: {why}]"
               + (f" = {rate * w:g}%, capped at {float(cap):g}%" if capped else f" = {pct:g}%")
               + f" × CP {cr(cp)}")
    res = CalcResult(name=label, value=round(amt, 4), display=cr(amt), formula=formula,
                     inputs={"days_late": days_late, "weeks": w, "rate_pct": rate, "cap_pct": cap,
                             "contract_price_cr": cp, "rounding": rounding},
                     source_clauses=[o.clause_id], assumptions=assumptions, basis_status=basis([o]), notes=notes)
    if rounding not in (p.get("part_period_rounding"),):
        res.notes.append(f"Part-week counting is a recorded reviewer interpretation ({rounding}), not clause text.")
    # superseded wording, for comparison only (deterministic: number read from the corrigendum's old words)
    for ev in o.amendment_evidence:
        m_old, m_new = re.search(r"(\d+(?:\.\d+)?)\s*%", ev.old_text), re.search(r"(\d+(?:\.\d+)?)\s*%", ev.new_text)
        if m_old and m_new and float(m_new[1]) == rate:
            old_rate = float(m_old[1])
            old_pct = min(old_rate * w, float(cap)) if cap is not None else old_rate * w
            res.notes.append(f"For comparison only: under the superseded wording ({old_rate:g}% per week, "
                             f"replaced by {ev.source}) the same delay gives {cr(old_pct / 100 * cp)}. "
                             f"Difference {cr((pct - old_pct) / 100 * cp)}.")
            if cap is not None:
                res.notes.append(f"Cap of {float(cap):g}% reached after {math.ceil(float(cap) / rate)} weeks "
                                 f"(was {math.ceil(float(cap) / old_rate)} weeks before {ev.source}).")
    return res


def ld_completion(reg: ContractRegister, days_late: int) -> CalcResult:
    return ld(reg, completion_ld_ob(reg), days_late, "LD: delay to completion")


def ld_milestone(reg: ContractRegister, days_late: int) -> CalcResult:
    return ld(reg, milestone_ld_ob(reg), days_late, "LD: delay to milestone (mechanical completion)")


# ------------------------------------------------------------------ retention
def retention(reg: ContractRegister, bills: list[tuple[date, float]]) -> CalcResult:
    o = find(reg, lambda o: o.category == "retention")
    if o is None:
        return missing("Retention held", "retention obligation not extracted.")
    if (b := blocked("Retention held", [o])):
        return b
    if any(g < 0 for _, g in bills):
        return invalid("Retention held", "bill amounts must not be negative.")
    pct = float(o.parameters["retention_pct"])
    rows, cum = [], 0.0
    for i, (d, gross) in enumerate(bills, 1):
        r = gross * pct / 100
        cum += r
        rows.append({"bill": i, "date": d.isoformat(), "gross_cr": round(gross, 4),
                     "retention_cr": round(r, 4), "cumulative_retention_cr": round(cum, 4)})
    return CalcResult(name="Retention held", value=rows, display=cr(cum),
                      formula=f"{pct:g}% × each running bill (gross)", source_clauses=[o.clause_id],
                      assumptions=[ILLUSTRATIVE, "Retention computed on the gross bill amount (clause says "
                                                 "'each running bill')."],
                      basis_status=basis([o]), notes=notes_for([o]))


# ------------------------------------------------------------------ mobilisation advance (A3, A10, A15)
A3 = ("A3: recovery method is NOT stated in the clause. Assumed pro-rata: each bill recovers "
      "advance × (amount billed inside the recovery band) ÷ (band width).")
A10 = ("A10: interest basis is NOT stated in the clause. Assumed simple interest on the OUTSTANDING "
       "(unrecovered) balance, actual/365, from disbursement to each bill date. The 'full advance' column "
       "shows the alternative reading for comparison.")


def advance_schedule(reg: ContractRegister, bills: list[tuple[date, float]],
                     advance_pct: Optional[float] = None) -> CalcResult:
    o = find(reg, lambda o: o.category == "advance")
    if o is None:
        return missing("Mobilisation advance recovery", "advance obligation not extracted.")
    if (b := blocked("Mobilisation advance recovery", [o])):
        return b
    if any(g < 0 for _, g in bills) or (advance_pct is not None and advance_pct < 0):
        return invalid("Mobilisation advance recovery", "bill amounts and the advance % must not be negative.")
    p = o.parameters
    cp = reg.inputs.contract_price_cr
    max_pct = float(p["max_pct"])
    adv_pct = max_pct if advance_pct is None else min(float(advance_pct), max_pct)
    A = adv_pct / 100 * cp
    s, e = float(p["recovery_start_pct"]) / 100 * cp, float(p["recovery_end_pct"]) / 100 * cp
    rate = float(p["interest_pct_pa"]) / 100
    disb = reg.inputs.advance_disbursed_date or reg.inputs.loa_date
    rows, cum, outstanding, last = [], 0.0, A, disb
    tot_int_out = tot_int_full = 0.0
    for i, (d, gross) in enumerate(sorted(bills), 1):
        prev = cum
        cum += gross
        in_band = max(0.0, min(cum, e) - max(prev, s))
        rec = min(outstanding, A * in_band / (e - s)) if e > s else 0.0
        days = max(0, (d - last).days)
        int_out = outstanding * rate * days / 365
        int_full = (A * rate * days / 365) if outstanding > 1e-9 else 0.0
        tot_int_out += int_out
        tot_int_full += int_full
        rows.append({"bill": i, "date": d.isoformat(), "gross_cr": round(gross, 4),
                     "cumulative_billed_cr": round(cum, 4), "billed_in_band_cr": round(in_band, 4),
                     "recovery_cr": round(rec, 4), "outstanding_before_cr": round(outstanding, 4),
                     "days_in_period": days, "interest_on_outstanding_cr": round(int_out, 4),
                     "interest_on_full_advance_cr": round(int_full, 4),
                     "outstanding_after_cr": round(outstanding - rec, 4)})
        outstanding -= rec
        last = d
    recovered = A - outstanding
    return CalcResult(
        name="Mobilisation advance: recovery and interest", value=rows,
        display=f"Advance {cr(A)}; recovered {cr(recovered)}; outstanding {cr(outstanding)}",
        formula=(f"Advance = {adv_pct:g}% × CP = {cr(A)}. Recovery band {p['recovery_start_pct']:g}%–"
                 f"{p['recovery_end_pct']:g}% of CP billed ({cr(s)}–{cr(e)}). Each bill recovers "
                 f"{cr(A)} × billed-in-band ÷ {cr(e - s)} (= {A / (e - s) * 100:.1f}% of each rupee billed "
                 f"in the band). Interest {p['interest_pct_pa']:g}% {p['interest_type']} p.a."),
        inputs={"contract_price_cr": cp, "advance_pct": adv_pct, "disbursed": disb.isoformat(),
                "total_interest_on_outstanding_cr": round(tot_int_out, 4),
                "total_interest_on_full_advance_cr": round(tot_int_full, 4)},
        source_clauses=[o.clause_id],
        assumptions=[A3, A10, f"A15: advance of {adv_pct:g}% of CP disbursed on {disb.isoformat()} "
                              f"(clause says 'up to {max_pct:g}%'; date not stated).", ILLUSTRATIVE],
        basis_status=basis([o]), notes=notes_for([o]))


# ------------------------------------------------------------------ wastage (SCC 16.2) and variation (SCC 19.1)
A18 = "A18: the wastage allowance is measured as a % of the quantity issued (the clause does not say % of what)."


def wastage_recovery(reg: ContractRegister, issued: float, accounted: float, issue_rate: float,
                     unit: str = "m") -> CalcResult:
    o = find(reg, lambda o: o.category == "material")
    if o is None:
        return missing("Owner-supplied material wastage recovery", "material obligation not extracted.")
    if (b := blocked("Owner-supplied material wastage recovery", [o])):
        return b
    if min(issued, accounted, issue_rate) < 0:
        return invalid("Owner-supplied material wastage recovery", "quantities and the issue rate must not be negative.")
    if accounted > issued:
        return invalid("Owner-supplied material wastage recovery",
                       f"quantity accounted for ({accounted:g}) exceeds quantity issued ({issued:g}); check the records.")
    p = o.parameters
    allow = float(p["wastage_allowance_pct"]) / 100 * issued
    wasted = max(0.0, issued - accounted)
    excess = max(0.0, wasted - allow)
    mult = float(p["recovery_multiplier"])
    amt = excess * mult * issue_rate
    return CalcResult(
        name="Owner-supplied material: wastage recovery", value=round(amt, 2), display=f"₹{amt:,.0f}",
        formula=(f"wastage {wasted:g} {unit} − allowance {p['wastage_allowance_pct']:g}% × {issued:g} = "
                 f"{excess:g} {unit} excess × {mult:g} × issue rate ₹{issue_rate:,.0f}/{unit}"),
        inputs={"issued": issued, "accounted_for": accounted, "issue_rate": issue_rate},
        source_clauses=[o.clause_id], assumptions=[A18, "Quantities and rates are user inputs (illustrative)."],
        basis_status=basis([o]), notes=notes_for([o]))


def variation_check(reg: ContractRegister, change_cr: float) -> CalcResult:
    o = find(reg, lambda o: o.category == "variation")
    if o is None:
        return missing("Variation band", "variation obligation not extracted.")
    if (b := blocked("Variation band", [o])):
        return b
    cp = reg.inputs.contract_price_cr
    band = float(o.parameters["band_pct"])
    pct = change_cr / cp * 100
    inside = abs(pct) <= band
    notes = notes_for([o])
    if o.parameters.get("eot_allowed") is False:
        notes.append("The clause says no extension of the Time for Completion is granted for variations "
                     "inside the band: check programme impact against LD exposure.")
    return CalcResult(
        name="Variation inside the owner's band?", value=inside,
        display=f"{'Inside' if inside else 'OUTSIDE'} band ({pct:+.1f}% of CP vs ±{band:g}%)",
        formula=f"|{change_cr:g}| ÷ CP {cp:g} = {abs(pct):.1f}% vs {band:g}%",
        source_clauses=[o.clause_id], assumptions=[ILLUSTRATIVE, "A17: % of the original Contract Price."],
        basis_status=basis([o]), notes=notes)


def default_bills(reg: ContractRegister, n: int = 18) -> list[tuple[date, float]]:
    """Illustrative billing profile: n equal monthly bills of CP/n, the first one month after LOA."""
    from dateutil.relativedelta import relativedelta
    cp = reg.inputs.contract_price_cr
    return [(reg.inputs.loa_date + relativedelta(months=i), cp / n) for i in range(1, n + 1)]
