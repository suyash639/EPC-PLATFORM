"""Field-level evidence (Phase 6A): semantic numeric grounding (L1) and responsible-party grounding (L2).

Phase 5 showed that "the number occurs somewhere in the clause" is not evidence that it is the *rate*
rather than the *cap*. This module decides, deterministically, which role each number in a clause plays,
and which party the text makes responsible, and compares that with what the extraction claims.

Numbers. A number supports a parameter only if
  1. it carries the parameter's unit right after it ("1%", "21 days", "8-inch", "1.5 times"), and
  2. the role wording nearest to it in the same sentence belongs to that parameter ("per week" -> rate,
     "maximum" -> cap, "starting when" -> recovery start ...). Commas, semicolons and brackets between a
     number and a cue count as distance, so a cue in another phrase loses to one in the same phrase.
The cue table below is generic contract vocabulary, keyed by parameter. It contains no values and no
clause ids: nothing in it is specific to Appendix B.

Parties. The responsible party is read from wording that names one: "the Contractor shall ...",
"... will be supplied by the Owner", "... recovered from the Contractor", "If the Contractor fails ...",
"The Contractor's ... liability". Wording that only names who holds a right ("the Owner may ...") or who
receives something ("handed over to the Contractor") makes the other party responsible by inference,
which is never treated as proof. Passive wording with no agent names nobody.

Outcomes (FieldEvidence.status) and what they do to approval are set in validate.py:
  supported    -> nothing to do
  unverified   -> blocking until a reviewer confirms (FIELD_UNVERIFIED / PARTY_UNVERIFIED)
  contradicted -> blocking until edited (validation must then pass) or rejected; no override (D53)
                  (FIELD_CONTRADICTED / PARTY_MISMATCH)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from .models import Clause, FieldEvidence, Obligation, norm_text

# ---------------------------------------------------------------------------------------------- units
UNIT_RX = {
    "%": r"\s*(?:%|per\s*cent\b|percent\b)",
    "times": r"\s*(?:times\b|x\b|×)",
    "inch": r"\s*-?\s*(?:inch(?:es)?\b|in\.|\"|”|″)",
    "mm": r"\s*-?\s*(?:mm\b|millimet)",
    "day": r"\s*(?:\([^)]{1,30}\)\s*)?(?:calendar\s+|working\s+|business\s+)?days?\b",
    "week": r"\s*(?:\([^)]{1,30}\)\s*)?weeks?\b",
    "month": r"\s*(?:\([^)]{1,30}\)\s*)?(?:calendar\s+)?months?\b",
    "year": r"\s*(?:\([^)]{1,30}\)\s*)?years?\b",
}
UNIT_WORDS = {"%": "a percentage", "times": "a multiple ('times')", "inch": "inches", "mm": "millimetres",
              "day": "days", "week": "weeks", "month": "months", "year": "years"}


def unit_key(u: Any) -> Optional[str]:
    """'days' -> 'day'; 'inch diameter and above' -> 'inch'; unknown -> None."""
    w = str(u or "").strip().lower()
    for k, alts in (("day", ("day",)), ("week", ("week",)), ("month", ("month",)), ("year", ("year",)),
                    ("inch", ("inch", '"', "in.")), ("mm", ("mm", "millimet"))):
        if any(w.startswith(a) for a in alts):
            return k
    return None


# ------------------------------------------------------------------------------- role cue table
PERIOD = r"(?:per|for\s+each|for\s+every|each|every|a)\s+(?P<period>day|week|fortnight|month)"


@dataclass(frozen=True)
class Spec:
    meaning: str
    unit: Optional[str] = None            # fixed unit key ...
    unit_param: Optional[str] = None      # ... or the sibling parameter that holds the unit
    cues: tuple[str, ...] = ()            # role wording (regex), matched in the same sentence
    event_param: Optional[str] = None     # parameter whose event words must follow the number
    period_param: Optional[str] = None    # parameter that must match the "per <period>" wording
    per_year: bool = False                # an annual rate: "per year/annum/p.a." must be in its phrase
    basis_param: Optional[str] = None     # e.g. rate_basis = contract_price -> "of the Contract Price"


SPECS: dict[str, dict[str, Spec]] = {
    "ld": {
        "rate_pct": Spec("LD rate per period (% of the basis)", unit="%", period_param="period",
                         cues=(PERIOD, r"\brate\b"), basis_param="rate_basis"),
        "cap_pct": Spec("LD cap (% of the basis)", unit="%", basis_param="cap_basis",
                        cues=(r"\bmaxim", r"\bceiling\b", r"\bcap(?:ped)?\b", r"\bnot\s+(?:to\s+)?exceed",
                              r"\blimited\s+to\b", r"\bupper\s+limit\b", r"\bin\s+aggregate\b")),
    },
    "liability": {
        "cap_pct": Spec("aggregate liability cap (% of the basis)", unit="%", basis_param="cap_basis",
                        cues=(r"\bnot\s+(?:to\s+)?exceed", r"\bmaxim", r"\blimited\s+to\b", r"\bcap(?:ped)?\b",
                              r"\bliabilit")),
    },
    "guarantee": {
        "amount_pct": Spec("guarantee amount (% of the basis)", unit="%", basis_param="amount_basis",
                           cues=(r"\bguarantee\b", r"\bsecurity\b", r"\bbond\b", r"\bPBG\b")),
        "validity_offset_value": Spec("guarantee validity beyond its reference event",
                                      unit_param="validity_offset_unit", event_param="validity_from_event",
                                      cues=(r"\bvalid(?:ity)?\b", r"\bbeyond\b", r"\bextended\b")),
    },
    "advance": {
        "max_pct": Spec("maximum advance (% of the basis)", unit="%", basis_param="amount_basis",
                        cues=(r"\badvance\b", r"\bup\s+to\b", r"\bnot\s+exceeding\b")),
        "interest_pct_pa": Spec("advance interest rate per year", unit="%", per_year=True,
                                cues=(r"\binterest\b",)),
        "recovery_start_pct": Spec("billing level at which advance recovery starts", unit="%",
                                   cues=(r"\bstart", r"\bcommenc", r"\bbegin")),
        "recovery_end_pct": Spec("billing level by which the advance is fully recovered", unit="%",
                                 cues=(r"\bend(?:ing|s)?\b", r"\buntil\b", r"\bcomplet")),
    },
    "retention": {
        "retention_pct": Spec("retention (% of each bill)", unit="%",
                              cues=(r"\bretain", r"\bretention\b", r"\bwithh(?:e|o)ld")),
    },
    "material": {
        "threshold_value": Spec("size threshold for owner-supplied material", unit_param="threshold_unit",
                                cues=(r"\bdiameter\b", r"\band\s+above\b", r"\bor\s+(?:above|more|larger)\b",
                                      r"\bexceeding\b")),
        "wastage_allowance_pct": Spec("permitted wastage (%)", unit="%",
                                      cues=(r"\bwastage\b", r"\ballowance\b", r"\bloss(?:es)?\b")),
        "recovery_multiplier": Spec("recovery multiple of the issue rate", unit="times",
                                    cues=(r"\brecover", r"\bissue\s+rate\b", r"\bcharged\b")),
    },
    "notice": {
        "days": Spec("notice period", unit="day", event_param="from_event",
                     cues=(r"\bnotif", r"\bnotice\b")),
    },
    "variation": {
        "band_pct": Spec("variation band (% of the basis)", unit="%", basis_param="band_basis",
                         cues=(r"\bincrease\b", r"\bdecrease\b", r"\bvar(?:y|iation)", r"\bscope\b")),
    },
    "deadline": {
        "offset_value": Spec("time allowed from the trigger event", unit_param="offset_unit",
                             event_param="from_event", cues=(r"\bwithin\b",)),
    },
}
BASIS_WORDS = {"contract_price": r"contract\s+price"}
STOP = {"the", "of", "date", "from", "with", "this", "that", "under", "after", "before", "date",
        "giving", "rise", "and", "for", "end", "any"}


def event_terms(ev: Any) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]+", str(ev or ""))
    out = []
    for w in words:
        if w.isupper() and len(w) >= 2:
            out.append(re.escape(w))
        elif len(w) >= 4 and w.lower() not in STOP:
            out.append(re.escape(w.lower()[:7]))
    return out


# ----------------------------------------------------------------------------- text geometry
NUM_RX = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\d])")
BOUNDARY = re.compile(r"[,;:()]")


def sentences(text: str) -> list[tuple[int, int]]:
    spans, start = [], 0
    for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z(\"'])", text):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(text)))
    return spans


def sentence_of(text: str, pos: int) -> tuple[int, int]:
    return next(((a, b) for a, b in sentences(text) if a <= pos <= b), (0, len(text)))


def distance(text: str, a: tuple[int, int], b: tuple[int, int]) -> int:
    """Characters between two spans, plus a penalty for every phrase boundary crossed."""
    if b[0] >= a[1]:
        gap = text[a[1]:b[0]]
    elif a[0] >= b[1]:
        gap = text[b[1]:a[0]]
    else:
        return 0
    return len(gap) + 60 * len(BOUNDARY.findall(gap))


@dataclass
class Occ:
    value: float
    span: tuple[int, int]
    unit_ok: bool
    role: Optional[str] = None            # parameter the nearest cue belongs to
    cue: str = ""
    tie: bool = False


def _event_follows(text: str, span: tuple[int, int], sent: tuple[int, int], event: Any) -> bool:
    """The event's words appear after the number and before the next number in the same sentence."""
    terms = event_terms(event)
    nxt = next((m.start() for m in NUM_RX.finditer(text, span[1], sent[1])), sent[1])
    tail = text[span[1]:nxt]
    return bool(terms) and any(re.search(t, tail, flags=re.I) for t in terms)


def _unit_rx(spec: Spec, params: dict) -> Optional[str]:
    if spec.unit:
        return UNIT_RX[spec.unit]
    u = unit_key(params.get(spec.unit_param)) if spec.unit_param else None
    return UNIT_RX.get(u) if u else None


def _cue_hits(text: str, sent: tuple[int, int], spec: Spec, params: dict) -> list[tuple[int, int, str]]:
    a, b = sent
    seg = text[a:b]
    pats = list(spec.cues)
    if spec.event_param:
        pats += event_terms(params.get(spec.event_param))
    hits = []
    for p in pats:
        for m in re.finditer(p, seg, flags=re.I):
            hits.append((a + m.start(), a + m.end(), m.group(0)))
    return hits


def occurrences(text: str, key: str, params: dict, unit_rx: str) -> list[Occ]:
    """Every number in the clause with the given unit, and the role its nearest cue gives it."""
    specs = SPECS.get(key, {})
    out = []
    for m in NUM_RX.finditer(text):
        span = (m.start(1), m.end(1))
        unit_ok = re.match(unit_rx, text[span[1]:], flags=re.I) is not None
        occ = Occ(float(m.group(1)), span, unit_ok)
        if unit_ok:
            sent = sentence_of(text, span[0])
            best: list[tuple[int, str, str]] = []
            for pname, spec in specs.items():
                srx = _unit_rx(spec, params)
                if srx is None or re.match(srx, text[span[1]:], flags=re.I) is None:
                    continue                       # this role needs a different unit
                if spec.event_param and not _event_follows(text, span, sent, params.get(spec.event_param)):
                    continue                       # a time from event X must be followed by X's words
                for h in _cue_hits(text, sent, spec, params):
                    best.append((distance(text, span, (h[0], h[1])), pname, h[2]))
            if best:
                best.sort()
                occ.role, occ.cue = best[0][1], best[0][2]
                occ.tie = len(best) > 1 and best[1][0] == best[0][0] and best[1][1] != best[0][1]
        out.append(occ)
    return out


def _snippet(text: str, span: tuple[int, int]) -> str:
    a, b = sentence_of(text, span[0])
    return text[a:b].strip()


# ------------------------------------------------------------------------------- numeric fields
def _page_and_source(ob: Obligation, clause: Optional[Clause], text: str, span: tuple[int, int]
                     ) -> tuple[Optional[int], str]:
    """Page and source of the supporting words. Words inserted by a corrigendum cite the corrigendum."""
    for a in ob.amendment_evidence:
        new = norm_text(a.new_text)
        at = text.find(new) if new else -1
        if at >= 0 and at <= span[0] < at + len(new):
            return a.page, f"{ob.clause_id} v{ob.clause_version}: words from {a.source} ({a.doc_id} p.{a.page})"
    page = clause.page_for_offset(span[0]) if clause else ob.evidence.page
    doc = clause.doc_id if clause else ob.evidence.doc_id
    return page, f"{ob.clause_id} v{ob.clause_version} ({doc} p.{page})"


def check_number(ob: Obligation, key: str, pname: str, spec: Spec, value: Any, text: str,
                 clause: Optional[Clause], label: Optional[str] = None) -> FieldEvidence:
    params = ob.parameters
    fe = FieldEvidence(field=label or pname, value=value, meaning=spec.meaning, clause_id=ob.clause_id,
                       clause_version=ob.clause_version)
    unit_rx = _unit_rx(spec, params)
    fe.unit = spec.unit or str(params.get(spec.unit_param, ""))
    if value == "not_stated" or value is None:
        return _omission(ob, key, pname, spec, text, clause, fe)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        fe.status, fe.reason = "unverified", f"{value!r} is not a number, so it cannot be checked."
        return fe
    if unit_rx is None:
        fe.status, fe.reason = "unverified", (f"Unit '{params.get(spec.unit_param)}' is not recognised, so the "
                                              f"number's role cannot be checked.")
        return fe
    occs = occurrences(text, key, params, unit_rx)
    same = [o for o in occs if abs(o.value - float(value)) < 1e-9]
    if not same:
        fe.status, fe.reason = "not_found", f"{value:g} does not occur in the clause."
        return fe
    with_unit = [o for o in same if o.unit_ok]
    if not with_unit:
        o = same[0]
        fe.status = "contradicted"
        fe.source_text = _snippet(text, o.span)
        fe.page, fe.source = _page_and_source(ob, clause, text, o.span)
        fe.reason = (f"{value:g} occurs only as \"{text[o.span[0]:o.span[1] + 12].strip()}…\", not as "
                     f"{UNIT_WORDS.get(spec.unit or unit_key(params.get(spec.unit_param)) or '', 'the expected unit')}.")
        return fe
    bound = [o for o in with_unit if o.role == pname and not o.tie]
    role_values = sorted({o.value for o in occs if o.unit_ok and o.role == pname and not o.tie})
    if bound:
        o = bound[0]
        fe.source_text = _snippet(text, o.span)
        fe.page, fe.source = _page_and_source(ob, clause, text, o.span)
        if len(role_values) > 1:
            fe.status = "unverified"
            fe.reason = (f"The clause gives more than one value in the role '{spec.meaning}': "
                         f"{', '.join(f'{v:g}' for v in role_values)}. One parameter cannot hold them all.")
            return fe
        problem = _qualifiers(spec, params, text, o)
        if problem:
            fe.status, fe.reason = problem
            return fe
        fe.status = "supported"
        fe.reason = f"{value:g} is next to \"{o.cue}\", which marks the {spec.meaning}."
        return fe
    o = with_unit[0]
    fe.source_text = _snippet(text, o.span)
    fe.page, fe.source = _page_and_source(ob, clause, text, o.span)
    if role_values:
        fe.status = "contradicted"
        fe.reason = (f"The clause gives {', '.join(f'{v:g}' for v in role_values)} as the {spec.meaning}; "
                     f"{value:g} is used for something else"
                     + (f" ({SPECS[key][o.role].meaning})." if o.role and o.role in SPECS[key] else "."))
        return fe
    taken = [x for x in with_unit if x.role and x.role != pname and not x.tie]
    if taken:
        fe.status = "contradicted"
        fe.reason = (f"{value:g} appears in the clause as the {SPECS[key][taken[0].role].meaning} "
                     f"(next to \"{taken[0].cue}\"), not as the {spec.meaning}.")
        return fe
    fe.status = "unverified"
    fe.reason = (f"{value:g} appears in the clause, but no wording next to it says it is the {spec.meaning}. "
                 f"A reviewer must confirm.")
    return fe


def _qualifiers(spec: Spec, params: dict, text: str, o: Occ) -> Optional[tuple[str, str]]:
    a, b = sentence_of(text, o.span[0])
    # the phrase holding the number: up to the nearest phrase boundary on each side
    left = max([a] + [m.end() for m in BOUNDARY.finditer(text, a, o.span[0])])
    right = min([b] + [m.start() for m in BOUNDARY.finditer(text, o.span[1], b)])
    phrase = text[left:right]
    if spec.period_param:
        want = str(params.get(spec.period_param, "")).lower().rstrip("s")
        m = re.search(PERIOD, phrase, flags=re.I)
        if m is None:
            return "unverified", f"No 'per day/week/month' wording next to the rate; the period cannot be checked."
        got = m.group("period").lower()
        if want and got != want:
            return "contradicted", f"The clause charges the rate per {got}; the parameter says per {want}."
    if spec.per_year:
        if not re.search(r"per\s+(?:year|annum)|p\.\s?a\.|\bannual|\byearly", phrase, flags=re.I):
            if re.search(r"per\s+(?:month|week|day|quarter)", phrase, flags=re.I):
                return "contradicted", "The rate is not stated per year in the clause."
            return "unverified", "The clause does not say this rate is per year."
    if spec.basis_param and params.get(spec.basis_param) in BASIS_WORDS:
        after = text[o.span[1]: right if right > o.span[1] else o.span[1] + 60]
        if not re.search(BASIS_WORDS[params[spec.basis_param]], after, flags=re.I):
            return "unverified", (f"The words after the number do not name the basis "
                                  f"'{params[spec.basis_param]}'.")
    if spec.event_param:
        terms = event_terms(params.get(spec.event_param))
        tail = text[o.span[1]: b]
        if terms and not any(re.search(t, tail, flags=re.I) for t in terms):
            return "unverified", (f"The event after the number does not match '{params.get(spec.event_param)}'.")
    return None


def _omission(ob, key, pname, spec, text, clause, fe) -> FieldEvidence:
    """The extraction says the clause is silent (or omits the field). Check the clause really is."""
    unit_rx = _unit_rx(spec, ob.parameters) or UNIT_RX.get(spec.unit or "", None)
    if unit_rx is None or spec.event_param:
        fe.status, fe.reason = "not_stated", "Extraction says the clause does not state this."
        return fe
    found = [o for o in occurrences(text, key, ob.parameters, unit_rx) if o.unit_ok and o.role == pname
             and not o.tie]
    if found:
        o = found[0]
        fe.status = "contradicted"
        fe.source_text = _snippet(text, o.span)
        fe.page, fe.source = _page_and_source(ob, clause, text, o.span)
        fe.reason = (f"The clause appears to state the {spec.meaning} as {o.value:g} (next to \"{o.cue}\"), "
                     f"but it was not extracted.")
        return fe
    fe.status, fe.reason = "not_stated", "Neither the extraction nor the validator found this in the clause."
    return fe


def check_dlp_options(ob: Obligation, text: str, clause: Optional[Clause]) -> list[FieldEvidence]:
    """'12 months from final acceptance, or 18 months from mechanical completion': each number must sit
    next to its own event, not the other option's."""
    opts = ob.parameters.get("options")
    out: list[FieldEvidence] = []
    if not isinstance(opts, list):
        return out
    for i, opt in enumerate(opts):
        if not isinstance(opt, dict):
            continue
        for unit in ("months", "days", "years", "weeks"):
            if unit in opt:
                break
        else:
            continue
        val, ev = opt.get(unit), opt.get("from_event")
        fe = FieldEvidence(field=f"options[{i}].{unit}", value=val, unit=unit,
                           meaning=f"period of option {i + 1} (from {ev})", clause_id=ob.clause_id,
                           clause_version=ob.clause_version)
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            fe.status, fe.reason = "unverified", f"{val!r} is not a number."
            out.append(fe)
            continue
        urx = UNIT_RX[unit_key(unit)]
        cands = [(m.start(1), m.end(1)) for m in NUM_RX.finditer(text)
                 if abs(float(m.group(1)) - float(val)) < 1e-9 and re.match(urx, text[m.end(1):], flags=re.I)]
        if not cands:
            fe.status, fe.reason = "not_found", f"{val:g} {unit} does not occur in the clause."
            out.append(fe)
            continue
        span = cands[0]
        fe.source_text = _snippet(text, span)
        fe.page, fe.source = _page_and_source(ob, clause, text, span)
        nearest = []
        for j, other in enumerate(opts):
            if not isinstance(other, dict):
                continue
            for t in event_terms(other.get("from_event")):
                for m in re.finditer(t, text, flags=re.I):
                    if m.start() >= span[1]:
                        nearest.append((distance(text, span, (m.start(), m.end())), j))
        nearest.sort()
        if not nearest:
            fe.status, fe.reason = "unverified", f"No event wording follows {val:g} {unit}."
        elif nearest[0][1] == i:
            fe.status, fe.reason = "supported", f"{val:g} {unit} is followed by '{ev}'."
        else:
            fe.status = "contradicted"
            fe.reason = (f"In the clause {val:g} {unit} runs from '{opts[nearest[0][1]].get('from_event')}', "
                         f"not from '{ev}'.")
        out.append(fe)
    return out


def check_numbers(ob: Obligation, key: str, text: str, clause: Optional[Clause]) -> list[FieldEvidence]:
    out = []
    params = ob.parameters if isinstance(ob.parameters, dict) else {}
    for pname, spec in SPECS.get(key, {}).items():
        if pname in params or spec.cues:
            if pname not in params and spec.event_param:
                continue
            out.append(check_number(ob, key, pname, spec, params.get(pname), text, clause))
    if key == "dlp":
        out += check_dlp_options(ob, text, clause)
    # omitted optional fields that the clause does state are reported; silent ones are dropped
    return [e for e in out if not (e.value is None and e.status == "not_stated")]


# ------------------------------------------------------------------------------------- parties
PARTY_NAMES = r"Owner|Contractor|Employer|Purchaser|Client|Bidder|Engineer-in-Charge|Engineer"
P = rf"(?:the\s+)?(?P<p>{PARTY_NAMES})"
CANON = {"owner": "Owner", "employer": "Owner", "purchaser": "Owner", "client": "Owner",
         "contractor": "Contractor", "bidder": "Contractor",
         "engineer-in-charge": "Engineer-in-Charge", "engineer": "Engineer-in-Charge"}
COUNTERPARTY = {"Owner": "Contractor", "Contractor": "Owner"}
MODAL = r"shall|will|must|is\s+required\s+to|are\s+required\s+to|agrees?\s+to|undertakes?\s+to"
PERMISSIVE = r"may|is\s+entitled\s+to|shall\s+be\s+entitled\s+to|reserves\s+the\s+right\s+to"
RIGHT_VERBS = re.compile(r"^(recover|deduct|retain|withh|levy|levie|encash|set|forfeit|terminat|increas|decreas|"
                         r"vary|reject|adjust)", re.I)
PATTERNS = [
    # "the Contractor shall furnish ...", "The Owner may increase ..."
    ("active", rf"\b{P}\s+(?P<modal>{PERMISSIVE}|{MODAL})\s+(?:not\s+)?(?P<verb>[a-z]+)(?P<obj>[^.;,]*)"),
    # "... will be supplied by the Owner"
    ("passive_by", rf"\b(?:shall|will|must)\s+(?:not\s+)?be\s+(?P<verb>[a-z]+(?:ed|en|t))\s+(?:[\w-]+\s+){{0,2}}?by\s+{P}"),
    # "... recovered from the Contractor", "recover any sum due from the Contractor"
    ("from", rf"\b(?P<verb>recover(?:ed|able)?|deduct(?:ed|ible)?|withh(?:eld|old)|levied|charged|realised)\s+"
             rf"(?P<obj>[^.;]{{0,40}}?)\bfrom\s+{P}\b"),
    # "... handed over to the Contractor", "payable to the Contractor"
    ("to", rf"\b(?P<verb>handed\s+over|paid|payable|issued|delivered|released|notified|given|made\s+available|"
           rf"submitted|returned)\s+(?P<obj>[^.;]{{0,40}}?)\bto\s+{P}\b"),
    # "The Contractor's total liability ..."
    ("possessive", rf"\b{P}['’]s\s+(?P<obj>(?:[\w-]+\s+){{0,3}}?(?P<verb>liabilit\w*|obligations?|responsibilit\w*|"
                   rf"risk|cost|expense|account))\b"),
    # "If the Contractor fails to complete ..."
    ("default", rf"\bif\s+{P}\s+(?P<verb>fails?|neglects?|does\s+not|is\s+unable|delays?)\b(?P<obj>[^,.;]*)"),
]
BOTH = re.compile(r"\b(?:either|neither|each|both)\s+part(?:y|ies)\b|\bthe\s+parties\b|"
                  rf"\b(?:the\s+)?(?:{PARTY_NAMES})\s+(?:or|and/or)\s+(?:the\s+)?(?:{PARTY_NAMES})\b", re.I)


@dataclass
class Statement:
    party: str
    kind: str          # duty | bears | right | recipient | both
    verb: str
    obj: str
    span: tuple[int, int]
    method: str
    keywords: set[str] = field(default_factory=set)


def _kw(*texts: str) -> set[str]:
    out = set()
    for t in texts:
        for w in re.findall(r"[a-z]{4,}", (t or "").lower()):
            if w not in STOP and w not in {"shall", "will", "must", "such", "them", "their", "within"}:
                out.add(w[:5])
    return out


def statements(text: str) -> list[Statement]:
    out: list[Statement] = []
    for method, rx in PATTERNS:
        for m in re.finditer(rx, text, flags=re.I):
            party = CANON.get(m.group("p").lower(), m.group("p"))
            verb = (m.groupdict().get("verb") or "").strip()
            obj = (m.groupdict().get("obj") or "").strip()
            if method == "active":
                right = re.match(PERMISSIVE, m.group("modal"), flags=re.I) or RIGHT_VERBS.match(verb)
                kind = "right" if right else "duty"
                verb = f"{m.group('modal')} {verb}"
            elif method == "passive_by":
                kind = "right" if RIGHT_VERBS.match(verb) else "duty"
                obj = text[sentence_of(text, m.start())[0]: m.start()].strip()
            elif method in ("from", "possessive", "default"):
                kind = "bears"
            else:
                kind = "recipient"
            out.append(Statement(party, kind, verb, obj, (m.start(), m.end()), method, _kw(verb, obj)))
    both = [(m.start(), m.end(), m.group(0)) for m in BOTH.finditer(text)]
    for s in out:      # "The Owner or the Contractor shall ..." names neither party alone
        if any(a <= s.span[0] < b for a, b, _ in both):
            s.kind, s.party = "both", "Both"
    for a, b, g in both:
        out.append(Statement("Both", "both", g, "", (a, b), "both"))
    return out


def canon_party(p: Any) -> str:
    s = str(p or "").strip()
    return CANON.get(s.lower(), s)


def check_party(ob: Obligation, clause_text: str, clause: Optional[Clause]) -> FieldEvidence:
    claimed = canon_party(ob.obligated_party)
    fe = FieldEvidence(field="obligated_party", value=ob.obligated_party, meaning="responsible party",
                       clause_id=ob.clause_id, clause_version=ob.clause_version)
    quote = norm_text(ob.evidence.quote)
    if not quote or quote not in clause_text:
        fe.status, fe.reason = "not_found", "The quote is not in the clause, so the party cannot be checked."
        return fe
    base = clause_text.find(quote)
    st = statements(quote)
    action_kw = _kw(ob.summary, str(ob.parameters.get("action", "")) if isinstance(ob.parameters, dict) else "")

    def cite(s: Statement):
        fe.source_text = quote[sentence_of(quote, s.span[0])[0]: sentence_of(quote, s.span[0])[1]].strip()
        fe.action, fe.object = s.verb, s.obj[:120]
        span = (base + s.span[0], base + s.span[1])
        fe.page, fe.source = _page_and_source(ob, clause, clause_text, span)

    explicit = [s for s in st if s.kind in ("duty", "bears") and s.party in COUNTERPARTY]
    relevant = [s for s in explicit if s.keywords & action_kw] or explicit
    named = sorted({s.party for s in relevant})
    if named:
        cite(next(s for s in relevant if s.party == (claimed if claimed in named else named[0])))
        if len(named) == 1:
            if claimed == named[0]:
                fe.status = "supported"
                fe.reason = f"The text makes the {claimed} responsible: \"{_short(quote, relevant[0].span)}\"."
            else:
                fe.status = "contradicted"
                fe.reason = (f"The text makes the {named[0]} responsible (\"{_short(quote, relevant[0].span)}\"), "
                             f"not the {claimed or 'party given'}.")
            return fe
        if claimed in named:
            fe.status = "unverified"
            fe.reason = (f"The quote makes different parties responsible for different things ("
                         + "; ".join(f"{s.party}: \"{_short(quote, s.span)}\"" for s in relevant)
                         + "). Confirm which duty this obligation is about, or split it.")
        else:
            fe.status = "contradicted"
            fe.reason = f"The quote names {' and '.join(named)} as responsible, not the {claimed}."
        return fe
    # no party named as responsible: look for inference only (never proof)
    holders = [s for s in st if s.kind in ("right", "recipient") and s.party in COUNTERPARTY]
    if holders:
        cite(holders[0])
        not_responsible = {s.party for s in holders}
        inferred = {COUNTERPARTY[p] for p in not_responsible}
        what = "; ".join(f"\"{_short(quote, s.span)}\"" for s in holders)
        if claimed in not_responsible and claimed not in inferred:
            fe.status = "contradicted"
            fe.reason = (f"The text names the {claimed} as the party that holds the right or receives the "
                         f"benefit ({what}), so it is not the responsible party.")
        else:
            fe.status = "unverified"
            fe.reason = (f"The text does not name the responsible party. It names who holds the right or "
                         f"receives ({what}); the {' / '.join(sorted(inferred))} is responsible only by "
                         f"inference. A reviewer must confirm.")
        return fe
    if any(s.kind == "both" for s in st):
        s = next(s for s in st if s.kind == "both")
        cite(s)
        fe.status = "unverified"
        fe.reason = f"The text applies to more than one party (\"{s.verb}\"). A reviewer must confirm."
        return fe
    fe.source_text = quote[:200]
    fe.page, fe.source = _page_and_source(ob, clause, clause_text, (base, base + len(quote)))
    fe.status = "unverified"
    fe.reason = ("The text does not say who must do this (e.g. passive wording with no 'by the Owner' / "
                 "'by the Contractor'). A reviewer must confirm the responsible party.")
    return fe


def _short(text: str, span: tuple[int, int]) -> str:
    return text[span[0]:span[1]].strip()[:90]


PARTY_PARAMS = {"supplied_by": ("suppl", "furni", "provi", "issue"),
                "recipient": ("notif", "submi", "given", "issue", "deliv")}


def check_party_params(ob: Obligation, clause_text: str, clause: Optional[Clause]) -> list[FieldEvidence]:
    out = []
    params = ob.parameters if isinstance(ob.parameters, dict) else {}
    st = statements(clause_text)
    for pname, stems in PARTY_PARAMS.items():
        if pname not in params or params[pname] in (None, "", "not_stated"):
            continue
        claimed = canon_party(params[pname])
        fe = FieldEvidence(field=pname, value=params[pname], meaning=f"party: {pname.replace('_', ' ')}",
                           clause_id=ob.clause_id, clause_version=ob.clause_version)
        kinds = ("duty",) if pname == "supplied_by" else ("recipient",)
        rel = [s for s in st if s.kind in kinds and any(s.verb.lower().split()[-1].startswith(x) for x in stems)]
        if not rel:
            fe.status, fe.reason = "unverified", f"No wording in the clause says who this party is ({pname})."
        else:
            s = next((s for s in rel if s.party == claimed), rel[0])
            fe.source_text = _snippet(clause_text, s.span)
            fe.action, fe.object = s.verb, s.obj[:120]
            fe.page, fe.source = _page_and_source(ob, clause, clause_text, s.span)
            names = sorted({s.party for s in rel})
            if names == [claimed]:
                fe.status, fe.reason = "supported", f"\"{_short(clause_text, s.span)}\"."
            elif claimed in names:
                fe.status, fe.reason = "unverified", f"The clause names several parties here: {', '.join(names)}."
            else:
                fe.status = "contradicted"
                fe.reason = f"The clause names {' / '.join(names)} (\"{_short(clause_text, s.span)}\"), not {claimed}."
        out.append(fe)
    return out
