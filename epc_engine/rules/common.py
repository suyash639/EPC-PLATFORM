"""Helpers shared by the deterministic rule engine [Calc].

Parameters are read FROM OBLIGATIONS, never from constants, so an approved corrigendum flows into
every number (D20). A result is 'approved' only if every obligation it used is approved; otherwise
it is labelled 'preview' (E11).
"""
from __future__ import annotations

from datetime import date
from typing import Callable, Optional

from dateutil.relativedelta import relativedelta

from ..models import CalcResult, ContractRegister, Obligation

ILLUSTRATIVE = "A1: Contract Price is an illustrative input; ₹ figures are exposure, not amounts payable."


def find(reg: ContractRegister, pred: Callable[[Obligation], bool]) -> Optional[Obligation]:
    hits = [o for o in reg.obligations if o.review.status != "rejected" and pred(o)]
    return hits[0] if hits else None


def text_of(o: Obligation) -> str:
    return f"{o.summary} {o.parameters.get('action', '')} {o.trigger}".lower()


def basis(obs: list[Optional[Obligation]]) -> str:
    if any(o is None for o in obs):
        return "missing"
    return "approved" if all(o.review.status == "approved" and not o.blocked for o in obs) else "preview"


def notes_for(obs: list[Optional[Obligation]]) -> list[str]:
    out = []
    for o in obs:
        if o is None:
            continue
        if o.review.status != "approved":
            out.append(f"Preview: {o.obligation_id} is not approved yet ({o.review.status}).")
        if o.blocked:
            out.append(f"{o.obligation_id} cannot be approved yet: "
                       + ", ".join(f.code for f in o.flags if f.blocking) + ".")
        for e in o.field_evidence:
            if e.decision is not None and e.decision.action == "confirmed" and e.status == "unverified":
                out.append(f"{o.obligation_id}: '{e.field}' was {e.status} by the validator and "
                           f"{e.decision.action} by {e.decision.reviewer} ({e.decision.role}).")
    return out


def add_offset(d: date, value: float, unit: str) -> date:
    unit = unit.lower()
    v = int(value)
    if unit.startswith("month"):
        return d + relativedelta(months=v)
    if unit.startswith("day"):
        return d + relativedelta(days=v)
    if unit.startswith("week"):
        return d + relativedelta(weeks=v)
    if unit.startswith("year"):
        return d + relativedelta(years=v)
    raise ValueError(f"Unknown unit {unit}")


def missing(name: str, what: str) -> CalcResult:
    return CalcResult(name=name, basis_status="missing", display="—",
                      notes=[f"Cannot calculate: {what}"])


def blocked(name: str, obs: list[Optional[Obligation]]) -> Optional[CalcResult]:
    """No figure from an obligation that failed validation: not even a preview (Phase 5 fix B1)."""
    bad = [o for o in obs if o is not None and o.calc_blocking_flags]
    if not bad:
        return None
    return CalcResult(
        name=name, basis_status="blocked", display="—", source_clauses=ids(bad),
        notes=[f"Cannot calculate: {o.obligation_id} ({o.clause_id}) has evidence that failed validation ("
               + ", ".join(f.code for f in o.calc_blocking_flags) + "). Fix, confirm or reject it first."
               for o in bad])


def invalid(name: str, why: str) -> CalcResult:
    """Rejected user input (Phase 5 fix B3/B6): no figure is produced."""
    return CalcResult(name=name, basis_status="invalid_input", display="—", notes=[f"Invalid input: {why}"])


def cr(x: float) -> str:
    return f"₹{x:,.2f} Cr"


def ids(obs) -> list[str]:
    return [o.clause_id for o in obs if o is not None]
