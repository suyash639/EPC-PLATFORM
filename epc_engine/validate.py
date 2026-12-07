"""Deterministic checks on every extracted obligation (runs identically in live and demo mode).

Blocking flags (approval impossible until edited and re-validated):
  UNGROUNDED_QUOTE, UNGROUNDED_NUMBER, MISSING_PARAMETER, UNKNOWN_PARAMETER, INVALID_PARAMETER
  FIELD_CONTRADICTED:<field>, PARTY_MISMATCH        the text says otherwise (Phase 6A, grounding.py):
                                                     edit (validation must then pass) or reject; no override (D53)
  FIELD_UNVERIFIED:<field>, PARTY_UNVERIFIED        the text does not settle it: a reviewer must confirm
Non-blocking flags: MISSING_REFERENCE, NOT_STATED (clause silent -> human interpretation needed),
  FIELD_CONFIRMED / PARTY_CONFIRMED (a reviewer confirmed an unverified field; never a contradicted one)
"""
from __future__ import annotations

import re
import json
from typing import Any, Iterable, Optional

from . import grounding
from .llm.prompts import PARAM_REGISTRY, registry_key
from .models import Clause, FieldEvidence, Flag, Obligation, Validation, norm_text

# Parameters that feed arithmetic must be real numbers in a sane range (Phase 5 fix B2).
NUMERIC = {"offset_value", "rate_pct", "cap_pct", "amount_pct", "validity_offset_value", "max_pct",
           "interest_pct_pa", "recovery_start_pct", "recovery_end_pct", "retention_pct", "threshold_value",
           "wastage_allowance_pct", "recovery_multiplier", "days", "band_pct"}
PERCENT_MAX_100 = {"rate_pct", "amount_pct", "max_pct", "interest_pct_pa", "recovery_start_pct",
                   "recovery_end_pct", "retention_pct", "wastage_allowance_pct", "band_pct"}
ENUMS = {"part_period_rounding": {"up", "completed_weeks", "not_stated"},
         "offset_unit": {"day", "days", "week", "weeks", "month", "months", "year", "years"},
         "validity_offset_unit": {"day", "days", "week", "weeks", "month", "months", "year", "years"}}


def param_problems(params: dict) -> list[str]:
    out = []
    for k, v in params.items():
        if k in NUMERIC:
            if v == "not_stated":
                out.append(f"{k} is 'not_stated': the clause gives no value, so nothing can be calculated from "
                           f"it (remove an optional parameter, or reject)")
            elif isinstance(v, bool) or not isinstance(v, (int, float)):
                out.append(f"{k} must be a number (got {v!r})")
            elif v < 0:
                out.append(f"{k} must not be negative (got {v:g})")
            elif k in PERCENT_MAX_100 and v > 100:
                out.append(f"{k} is a percentage above 100 (got {v:g})")
        elif k in ENUMS and str(v).lower() not in ENUMS[k]:
            out.append(f"{k} must be one of {sorted(ENUMS[k])} (got {v!r})")
    s, e = params.get("recovery_start_pct"), params.get("recovery_end_pct")
    if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (s, e)) and s >= e:
        out.append(f"recovery_start_pct ({s:g}) must be below recovery_end_pct ({e:g})")
    return out


REF = re.compile(r"\b(?:(?:SCC|GCC)\s+\d+(?:\.\d+)*|Annexure\s+[A-Z0-9]+(?:-[A-Z0-9]+)?|Corrigendum\s+No\.\s*\d+)")
NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def numbers_in_text(text: str) -> set[float]:
    return {float(x) for x in NUM.findall(text.replace(",", ""))}


def numbers_in_params(params: Any) -> list[float]:
    out: list[float] = []
    if isinstance(params, bool):
        return out
    if isinstance(params, (int, float)):
        return [float(params)]
    if isinstance(params, dict):
        for v in params.values():
            out += numbers_in_params(v)
    elif isinstance(params, (list, tuple)):
        for v in params:
            out += numbers_in_params(v)
    return out


def refs_in(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", r) for r in REF.findall(text)]


PARTY_FIELDS = {"obligated_party", "supplied_by", "recipient"}
OWN_PREFIXES = ("UNGROUNDED", "MISSING_", "UNKNOWN_", "NOT_STATED", "INVALID_", "FIELD_", "PARTY_")


def _decision_key(e: FieldEvidence) -> str:
    return json.dumps([e.field, e.value, e.status, e.source_text], default=str, sort_keys=True)


def _code(e: FieldEvidence, kind: str) -> str:
    """FIELD_CONTRADICTED:rate_pct, PARTY_MISMATCH (obligated party), PARTY_MISMATCH:supplied_by ..."""
    party = e.field in PARTY_FIELDS
    base = {"contradicted": "PARTY_MISMATCH" if party else "FIELD_CONTRADICTED",
            "unverified": "PARTY_UNVERIFIED" if party else "FIELD_UNVERIFIED",
            "confirmed": "PARTY_CONFIRMED" if party else "FIELD_CONFIRMED"}[kind]
    return base if e.field == "obligated_party" else f"{base}:{e.field}"


def field_flags(ob: Obligation) -> list[Flag]:
    out = []
    for e in ob.field_evidence:
        name = "Responsible party" if e.field == "obligated_party" else f"'{e.field}'"
        if e.status == "contradicted":
            legacy = (f" A recorded override by {e.decision.reviewer} is ignored: overrides were withdrawn (D53)."
                      if e.decision is not None else "")
            out.append(Flag(code=_code(e, "contradicted"), severity="critical", blocking=True,
                            message=f"{name}: {e.reason} Edit the value with the supporting clause text, or "
                                    f"reject.{legacy}"))
        elif e.decision is not None and e.status == "unverified" and e.decision.action == "confirmed":
            d = e.decision
            out.append(Flag(code=_code(e, "confirmed"), severity="info",
                            message=f"{name} was {e.status} by the validator ({e.reason}) and {d.action} by "
                                    f"{d.reviewer} ({d.role}) at {d.at}: {d.comment}"))
        elif e.status == "unverified":
            out.append(Flag(code=_code(e, "unverified"), severity="high", blocking=True,
                            message=f"{name}: {e.reason}" + ("" if "confirm" in e.reason else
                                                              " A reviewer must confirm it against the clause.")))
    return out


def validate_obligation(ob: Obligation, clause_text: str, corpus_ids: Iterable[str],
                        clause: Optional[Clause] = None) -> Obligation:
    corpus = set(corpus_ids)
    text = norm_text(clause_text)
    v = Validation(schema_ok=True)
    flags = [f for f in ob.flags if not f.code.startswith(OWN_PREFIXES)]

    # quote found verbatim
    v.quote_found = bool(ob.evidence.quote) and norm_text(ob.evidence.quote) in text
    if not v.quote_found:
        flags.append(Flag(code="UNGROUNDED_QUOTE", severity="high", blocking=True,
                          message="The quoted text does not appear in the clause. Edit the quote or reject."))

    # numbers grounded
    have = numbers_in_text(text)
    bad = [n for n in numbers_in_params(ob.parameters) if n not in have]
    v.numbers_grounded, v.ungrounded_numbers = not bad, bad
    if bad:
        flags.append(Flag(code="UNGROUNDED_NUMBER", severity="high", blocking=True,
                          message=f"Number(s) {', '.join(f'{b:g}' for b in bad)} in the parameters do not "
                                  f"appear in the clause text."))

    # parameter registry
    reg = PARAM_REGISTRY.get(registry_key(ob.category, ob.obligation_type))
    if reg is None:
        v.unknown_params = list(ob.parameters)
    else:
        v.missing_params = [k for k in reg["required"] if k not in ob.parameters]
        v.unknown_params = [k for k in ob.parameters if k not in reg["required"] + reg["optional"]]
    if v.missing_params:
        flags.append(Flag(code="MISSING_PARAMETER", severity="high", blocking=True,
                          message=f"Required parameter(s) missing: {', '.join(v.missing_params)}."))
    if v.unknown_params:
        flags.append(Flag(code="UNKNOWN_PARAMETER", severity="high", blocking=True,
                          message=f"Parameter(s) not in the registry: {', '.join(v.unknown_params)}."))

    # types and ranges of parameters that feed calculations
    problems = param_problems(ob.parameters if isinstance(ob.parameters, dict) else {})
    if problems:
        flags.append(Flag(code="INVALID_PARAMETER", severity="high", blocking=True,
                          message="Invalid parameter value(s): " + "; ".join(problems) + "."))

    # references resolve
    targets = [r.target for r in ob.relationships] + refs_in(ob.evidence.quote)
    missing = sorted({t for t in targets if t not in corpus})
    v.missing_refs, v.refs_resolved = missing, not missing
    for m in missing:
        flags.append(Flag(code="MISSING_REFERENCE", severity="high",
                          message=f"{m} is referred to but is not in the document set. Anything that depends "
                                  f"on it cannot be checked or calculated."))

    # clause silent on a needed parameter
    for k, val in ob.parameters.items():
        if val == "not_stated":
            flags.append(Flag(code=f"NOT_STATED:{k}", severity="medium",
                              message=f"The clause does not state '{k}'. A reviewer must decide; the tool "
                                      f"does not assume an answer."))
    # field-level evidence (Phase 6A): role of each significant number, and the responsible party
    decided = {_decision_key(e): e.decision for e in ob.field_evidence if e.decision is not None}
    key = registry_key(ob.category, ob.obligation_type)
    evidence = grounding.check_numbers(ob, key, text, clause) if isinstance(ob.parameters, dict) else []
    evidence += grounding.check_party_params(ob, text, clause)
    evidence.append(grounding.check_party(ob, text, clause))
    for e in evidence:
        e.decision = decided.get(_decision_key(e))
    ob.field_evidence = evidence
    flags += field_flags(ob)
    ob.validation, ob.flags = v, flags
    return ob
