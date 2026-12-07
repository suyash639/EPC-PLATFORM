"""Human review: state machine, role gating, audit trail [Human].

draft -> approved | rejected | needs_legal ;  needs_legal -> approved (Legal only) | rejected
An edit creates a new draft revision (the diff is kept) and re-runs validation.
"""
from __future__ import annotations

import copy
from typing import Any

from . import risks as risk_rules
from .models import (ROLE_LABELS, AuditEvent, ContractRegister, FieldDecision, Interpretation, ReviewEdit, Role,
                     now_iso)
from .rules.money import ROUNDING_CHOICES
from .validate import validate_obligation

APPROVER_ROLES: set[str] = {"contracts_manager", "legal"}
EDITABLE = {"summary", "parameters", "evidence.quote", "conditions", "consequence", "consumers", "obligated_party",
            "beneficiary"}


class ReviewError(PermissionError):
    pass


def _audit(reg, actor, role, action, target, before=None, after=None, comment=""):
    reg.audit.append(AuditEvent(actor=actor, role=role, action=action, target_id=target,
                                before=before, after=after, comment=comment))


def _need_name(reviewer: str) -> None:
    if not (reviewer or "").strip():
        raise ReviewError("Reviewer name is required.")


def _need_role(role: Role, allowed: set[str], what: str) -> None:
    if role not in allowed:
        names = " or ".join(sorted(ROLE_LABELS[r] for r in allowed))
        raise ReviewError(f"Role '{role}' cannot {what} ({names} only).")


def _ob(reg, oid):
    o = reg.obligation(oid)
    if o is None:
        raise ReviewError(f"Unknown obligation {oid}")
    return o


def can_approve(reg: ContractRegister, oid: str, role: Role) -> tuple[bool, str]:
    o = _ob(reg, oid)
    if o.review.status == "approved":
        return False, "Already approved."
    why = []
    if o.blocked:
        why.append("Blocked by validation: " + "; ".join(f.message for f in o.flags if f.blocking))
    if role not in APPROVER_ROLES:
        why.append(f"Role '{role}' cannot approve obligations (Contracts Manager or Legal only).")
    elif o.requires_legal and role != "legal":
        why.append("This item is flagged for legal review. Only a Legal reviewer can approve it.")
    return (not why), " ".join(why)


def approve(reg: ContractRegister, oid: str, reviewer: str, role: Role, comment: str = "") -> None:
    if not reviewer.strip():
        raise ReviewError("Reviewer name is required.")
    ok, why = can_approve(reg, oid, role)
    if not ok:
        raise ReviewError(why)
    o = _ob(reg, oid)
    before = o.review.status
    o.review.status, o.review.reviewer, o.review.role, o.review.at, o.review.comment = \
        "approved", reviewer, role, now_iso(), comment
    _audit(reg, reviewer, role, "approve", oid, before, "approved", comment)


def reject(reg: ContractRegister, oid: str, reviewer: str, role: Role, comment: str) -> None:
    _need_name(reviewer)
    if not comment.strip():
        raise ReviewError("A reason is required to reject.")
    o = _ob(reg, oid)
    _need_role(role, APPROVER_ROLES, "reject obligations")
    if (o.requires_legal or o.review.status == "needs_legal") and role != "legal":
        raise ReviewError("This item is flagged for legal review. Only a Legal reviewer can reject it; "
                          "a Contracts Manager can send it to Legal.")
    before = o.review.status
    o.review.status, o.review.reviewer, o.review.role, o.review.at, o.review.comment = \
        "rejected", reviewer, role, now_iso(), comment
    _audit(reg, reviewer, role, "reject", oid, before, "rejected", comment)


def send_to_legal(reg: ContractRegister, oid: str, reviewer: str, role: Role, comment: str = "") -> None:
    _need_name(reviewer)
    o = _ob(reg, oid)
    if o.review.status == "approved":
        raise ReviewError("Already approved.")
    before = o.review.status
    o.review.status = "needs_legal"
    _audit(reg, reviewer, role, "send_to_legal", oid, before, "needs_legal", comment)
    for r in reg.risks:
        if o.clause_id in r.clauses and r.requires_role == "legal":
            r.status = "sent_to_legal"


def edit(reg: ContractRegister, oid: str, reviewer: str, role: Role, changes: dict[str, Any],
         comment: str = "") -> None:
    """Edit fields; status returns to draft; validation re-runs; the diff is recorded."""
    _need_name(reviewer)
    _need_role(role, APPROVER_ROLES, "edit obligations")
    o = _ob(reg, oid)
    bad = set(changes) - EDITABLE
    if bad:
        raise ReviewError(f"Fields not editable: {sorted(bad)}")
    if "parameters" in changes and not isinstance(changes["parameters"], dict):
        raise ReviewError("parameters must be an object of name → value.")
    for field, after in changes.items():
        if field == "evidence.quote":
            before = o.evidence.quote
            o.evidence.quote = after
        else:
            before = copy.deepcopy(getattr(o, field))
            setattr(o, field, after)
        o.review.edits.append(ReviewEdit(field=field, before=before, after=after))
        _audit(reg, reviewer, role, "edit", oid, before, after, comment)
    o.provenance.origin = "human_edit"
    o.review.status = "draft"
    _revalidate(reg, o)
    refresh_risks(reg)


def _revalidate(reg: ContractRegister, o) -> None:
    clause = reg.clause(o.clause_id)
    version_text = next(v.text for v in clause.versions if v.version == o.clause_version)
    validate_obligation(o, version_text, [c.clause_id for c in reg.clauses], clause)


def decide_field(reg: ContractRegister, oid: str, field: str, reviewer: str, role: Role, comment: str,
                 override: bool = False) -> None:
    """Record a reviewer's decision on one field the validator could not accept (Phase 6A).

    unverified   -> 'confirmed': the reviewer read the clause and accepts the value.
    contradicted -> refused unless override=True: the text says otherwise, so the normal path is to edit
                    the value or reject. An override needs a reason and is shown as an override everywhere.
    The decision is tied to the value: editing the field later voids it and validation runs again."""
    _need_name(reviewer)
    _need_role(role, APPROVER_ROLES, "confirm or override field evidence")
    if not (comment or "").strip():
        raise ReviewError("A comment is required: say what you checked in the clause.")
    o = _ob(reg, oid)
    if o.review.status == "approved":
        raise ReviewError("Already approved.")
    if o.requires_legal and role != "legal":
        raise ReviewError("This item is flagged for legal review. Only a Legal reviewer can decide its evidence.")
    e = o.evidence_for(field)
    if e is None:
        raise ReviewError(f"No field evidence for '{field}' on {oid}.")
    if e.status not in ("unverified", "contradicted") or e.decision is not None:
        raise ReviewError(f"'{field}' is {e.status}"
                          + (" and already decided" if e.decision else "") + "; there is nothing to confirm.")
    if e.status == "contradicted" and not override:
        raise ReviewError(f"The clause contradicts '{field}' ({e.reason}). Edit the value or reject the "
                          f"obligation. Overriding the validator needs override=True and a reason.")
    action = "overridden" if e.status == "contradicted" else "confirmed"
    before = {"field": field, "value": e.value, "status": e.status, "reason": e.reason,
              "source_text": e.source_text}
    e.decision = FieldDecision(action=action, value=e.value, reviewer=reviewer, role=role, comment=comment)
    _audit(reg, reviewer, role, "override_field" if action == "overridden" else "confirm_field",
           f"{oid}.{field}", before, {"decision": action, "value": e.value}, comment)
    _revalidate(reg, o)
    refresh_risks(reg)


def set_interpretation(reg: ContractRegister, oid: str, field: str, value: str, reviewer: str, role: Role,
                       comment: str = "") -> None:
    """Record a reviewer's choice where the clause is silent (e.g. SCC 12.3 part-week rounding, D25)."""
    o = _ob(reg, oid)
    if field != "part_period_rounding" or o.parameters.get(field) != "not_stated":
        raise ReviewError("Only parameters the clause leaves unstated can be set by interpretation.")
    if value not in ROUNDING_CHOICES:
        raise ReviewError(f"Choose one of {sorted(ROUNDING_CHOICES)}")
    if role not in APPROVER_ROLES:
        raise ReviewError("Only a Contracts Manager or Legal reviewer can record an interpretation.")
    if not reviewer.strip():
        raise ReviewError("Reviewer name is required.")
    prev = reg.interpretation(oid, field)
    reg.interpretations.append(Interpretation(obligation_id=oid, field=field, value=value, reviewer=reviewer,
                                              role=role, comment=comment))
    _audit(reg, reviewer, role, "set_interpretation", f"{oid}.{field}", prev.value if prev else None, value,
           comment)


def clear_interpretation(reg: ContractRegister, oid: str, field: str, reviewer: str, role: Role) -> None:
    _need_name(reviewer)
    _need_role(role, APPROVER_ROLES, "clear an interpretation")
    prev = reg.interpretation(oid, field)
    reg.interpretations = [i for i in reg.interpretations if not (i.obligation_id == oid and i.field == field)]
    _audit(reg, reviewer, role, "clear_interpretation", f"{oid}.{field}", prev.value if prev else None, None)


def acknowledge_risk(reg: ContractRegister, risk_id: str, reviewer: str, role: Role, comment: str = "") -> None:
    r = next((r for r in reg.risks if r.risk_id == risk_id), None)
    if r is None:
        raise ReviewError(f"Unknown risk {risk_id}")
    _need_name(reviewer)
    if r.requires_role == "legal":
        _need_role(role, {"legal"}, f"acknowledge a risk that requires Legal ({r.rule_code})")
    else:
        _need_role(role, APPROVER_ROLES | {r.requires_role}, f"acknowledge risk {r.rule_code}")
    before = r.status
    r.status = "acknowledged"
    _audit(reg, reviewer, role, "acknowledge_risk", risk_id, before, "acknowledged", comment)


def refresh_risks(reg: ContractRegister) -> None:
    status = {(r.rule_code, r.title): r.status for r in reg.risks}
    reg.risks = risk_rules.evaluate(reg)
    for r in reg.risks:
        r.status = status.get((r.rule_code, r.title), r.status)
