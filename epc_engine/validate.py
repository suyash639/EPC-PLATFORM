"""Deterministic checks on every extracted obligation (runs identically in live and demo mode).

Blocking flags (approval impossible until edited and re-validated):
  UNGROUNDED_QUOTE, UNGROUNDED_NUMBER, MISSING_PARAMETER, UNKNOWN_PARAMETER
Non-blocking flags: MISSING_REFERENCE, NOT_STATED (clause silent -> human interpretation needed)
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from .llm.prompts import PARAM_REGISTRY, registry_key
from .models import Flag, Obligation, Validation, norm_text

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


def validate_obligation(ob: Obligation, clause_text: str, corpus_ids: Iterable[str]) -> Obligation:
    corpus = set(corpus_ids)
    text = norm_text(clause_text)
    v = Validation(schema_ok=True)
    flags = [f for f in ob.flags if not f.code.startswith(("UNGROUNDED", "MISSING_", "UNKNOWN_", "NOT_STATED"))]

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
    ob.validation, ob.flags = v, flags
    return ob
