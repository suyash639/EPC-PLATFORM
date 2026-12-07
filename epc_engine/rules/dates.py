"""Key-date engine [Calc]. Calendar months/days (A11). Planned dates are labelled (A16)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from ..models import CalcResult, ContractRegister, Obligation
from .common import add_offset, basis, blocked, find, ids, missing, notes_for, text_of

A11 = "A11: months are calendar months (month-end clamps, e.g. 31 Jan + 1 month = 28/29 Feb); days are calendar days."


def completion_ob(reg): return find(reg, lambda o: o.category == "time" and o.obligation_type == "deadline"
                                    and "mechanical" not in text_of(o))
def mc_ob(reg): return find(reg, lambda o: o.obligation_type == "deadline" and "mechanical completion" in text_of(o))
def pbg_due_ob(reg): return find(reg, lambda o: o.category == "guarantee" and o.obligation_type == "deadline")
def pbg_ob(reg): return find(reg, lambda o: o.category == "guarantee" and o.obligation_type != "deadline")
def dlp_ob(reg): return find(reg, lambda o: o.category == "dlp")
def retention_ob(reg): return find(reg, lambda o: o.category == "retention")
def notice_ob(reg): return find(reg, lambda o: o.category == "notice")
def payment_ob(reg): return find(reg, lambda o: o.category == "payment" and o.obligation_type == "deadline")


TRIGGER_WORDS = {"LOA": ("loa", "letter of acceptance"), "certification date": ("certif",)}


def _offset_date(name: str, start: date, o: Optional[Obligation], start_label: str) -> CalcResult:
    if o is None:
        return missing(name, "the obligation that defines it was not extracted or was rejected.")
    if (b := blocked(name, [o])):
        return b
    p = o.parameters
    trig = str(p.get("from_event", ""))
    words = TRIGGER_WORDS.get(start_label, ())
    if words and not any(w in trig.lower() for w in words):
        # Phase 5 fix B10: never date an obligation from the LOA when its trigger is a different event.
        return missing(name, f"{o.obligation_id} runs from '{trig or 'an unstated event'}', not from the "
                             f"{start_label}. The date of that event is not known to the tool.")
    try:
        d = add_offset(start, p["offset_value"], p["offset_unit"])
    except (KeyError, ValueError, TypeError) as exc:
        return missing(name, f"{o.obligation_id} parameters unusable ({exc}).")
    return CalcResult(name=name, value=d, display=d.isoformat(),
                      formula=f"{start_label} ({start.isoformat()}) + {p['offset_value']:g} {p['offset_unit']}",
                      inputs={start_label: start.isoformat()}, source_clauses=[o.clause_id],
                      assumptions=[A11], basis_status=basis([o]), notes=notes_for([o]))


def key_dates(reg: ContractRegister) -> list[CalcResult]:
    inp = reg.inputs
    loa = inp.loa_date
    out: list[CalcResult] = []
    pbg_due = _offset_date("PBG due", loa, pbg_due_ob(reg), "LOA")
    completion = _offset_date("Completion due (Time for Completion)", loa, completion_ob(reg), "LOA")
    mc = _offset_date("Mechanical completion due (milestone)", loa, mc_ob(reg), "LOA")
    out += [pbg_due, mc, completion]

    # DLP end: later of options, actual dates if entered else planned (A16)
    d_o = dlp_ob(reg)
    mc_date = inp.actual_mc_date or mc.value
    fa_date = inp.actual_fa_date or completion.value
    planned = []
    if not inp.actual_mc_date:
        planned.append("MC = planned MC due")
    if not inp.actual_fa_date:
        planned.append("FA = planned completion due")
    if d_o is None or mc_date is None or fa_date is None:
        dlp = missing("DLP end", "DLP clause or the MC/FA dates are not available.")
    elif (b := blocked("DLP end", [d_o])):
        dlp = b
    else:
        events = {"final acceptance": fa_date, "mechanical completion": mc_date}
        parts, ends = [], []
        for opt in d_o.parameters.get("options", []):
            ev = str(opt.get("from_event", "")).lower()
            start = next((v for k, v in events.items() if k in ev), None)
            if start is None:
                parts.append(f"{opt} (event date unknown)")
                continue
            end = add_offset(start, opt["months"], "months")
            ends.append(end)
            parts.append(f"{opt['from_event']} {start.isoformat()} + {opt['months']} m = {end.isoformat()}")
        combine = d_o.parameters.get("combine")
        if len(ends) != len(d_o.parameters.get("options", [])) or not ends:
            # Phase 5 fix B9: "later of" over only the options we could date would understate the DLP.
            dlp = missing("DLP end", "a DLP option's trigger event could not be dated: " + "; ".join(parts)
                          + ". 'Whichever ends later' cannot be decided from a subset of the options.")
        elif combine != "later_of":
            dlp = missing("DLP end", f"cannot combine options ({combine}).")
        else:
            end = max(ends)
            label = "DLP end" + (" (planned)" if planned else "")
            dlp = CalcResult(name=label, value=end, display=end.isoformat(),
                             formula="later of: " + "; ".join(parts),
                             inputs={"MC": mc_date.isoformat(), "FA": fa_date.isoformat()},
                             source_clauses=ids([d_o, mc_ob(reg), completion_ob(reg)]),
                             assumptions=[A11] + ([f"A16: planned dates used ({', '.join(planned)}); "
                                                   f"enter actual dates when known."] if planned else []),
                             basis_status=basis([d_o, mc_ob(reg), completion_ob(reg)]),
                             notes=notes_for([d_o]))
    out.append(dlp)

    g = pbg_ob(reg)
    if g is None or dlp.value is None:
        out.append(missing("PBG validity required until", "PBG clause or DLP end unavailable."))
    elif (b := blocked("PBG validity required until", [g])):
        out.append(b)
    else:
        p = g.parameters
        try:
            v = add_offset(dlp.value, p["validity_offset_value"], p["validity_offset_unit"])
            out.append(CalcResult(
                name="PBG validity required until" + (" (planned)" if planned else ""), value=v,
                display=v.isoformat(),
                formula=f"DLP end ({dlp.value.isoformat()}) + {p['validity_offset_value']:g} {p['validity_offset_unit']}",
                source_clauses=ids([g, d_o]), assumptions=dlp.assumptions,
                basis_status=basis([g, d_o]), notes=notes_for([g])))
        except (KeyError, ValueError, TypeError) as exc:
            out.append(missing("PBG validity required until", f"{g.obligation_id} parameters unusable ({exc})."))

    r = retention_ob(reg)
    if r is not None and dlp.value is not None and r.calc_blocking_flags:
        out.append(blocked("Retention release: eligible after", [r]))
    elif r is not None and dlp.value is not None:
        out.append(CalcResult(
            name="Retention release: eligible after" + (" (planned)" if planned else ""),
            value=dlp.value, display=dlp.value.isoformat(),
            formula="released after the DLP ends", source_clauses=ids([r, d_o]),
            assumptions=dlp.assumptions, basis_status=basis([r, d_o]), notes=notes_for([r])))
    return out


def claim_notice_deadline(reg: ContractRegister, event_date: date) -> CalcResult:
    o = notice_ob(reg)
    if o is None:
        return missing("Claim notice deadline", "no notice obligation extracted.")
    if (b := blocked("Claim notice deadline", [o])):
        return b
    d = event_date + timedelta(days=int(o.parameters["days"]))
    return CalcResult(
        name="Claim notice deadline", value=d, display=d.isoformat(),
        formula=f"event date ({event_date.isoformat()}) + {o.parameters['days']} days",
        source_clauses=[o.clause_id], assumptions=[A11], basis_status=basis([o]),
        notes=notes_for([o]) + [
            "Contractual requirement: written notice to the "
            f"{o.parameters.get('recipient', 'Engineer-in-Charge')} by this date.",
            f"The clause says a claim not notified is '{o.parameters.get('consequence')}'. Whether that applies "
            "to a particular claim depends on facts and law: legal review, not a tool conclusion (D16)."])


def payment_due(reg: ContractRegister, certification_date: date) -> CalcResult:
    o = payment_ob(reg)
    if o is None:
        return missing("Payment due", "no payment-term obligation extracted.")
    return _offset_date("Payment due (from certification)", certification_date, o, "certification date")
