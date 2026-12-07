"""Transparent risk rule library [Calc] (D21). Each risk names its rule, clauses, severity reason and owner.

Severity bands: critical = loss of contractual rights or exposure not bounded within the clause;
high = >= 5% CP, a deadline <= 30 days, or a changed financial term; medium = timing/cash-flow or
needs an assumption; low = informational.

The rules also attach routing flags to obligations (e.g. R02 -> requires Legal to approve).
"""
from __future__ import annotations

import re

import math

from .models import ContractRegister, Flag, Obligation, Risk

FINANCIAL = {"ld", "payment", "advance", "retention", "guarantee", "price", "liability", "recovery", "material"}


def _flag(o: Obligation, code: str, severity: str, message: str, role=None) -> None:
    if not any(f.code == code for f in o.flags):
        o.flags.append(Flag(code=code, severity=severity, message=message, requires_role=role))


def evaluate(reg: ContractRegister) -> list[Risk]:
    risks: list[Risk] = []
    obs = [o for o in reg.obligations if o.review.status != "rejected"]

    def _num(v) -> bool:
        """Only real positive numbers feed risk arithmetic; anything else is caught by validation (fix B2)."""
        return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0

    def add(code, title, sev, why, rationale, clauses, role="contracts_manager", route=()):
        risks.append(Risk(risk_id=f"RSK-{len(risks) + 1:03d}", rule_code=code, title=title, severity=sev,
                          why_severity=why, rationale=rationale, clauses=list(dict.fromkeys(clauses)),
                          requires_role=role, route_to=list(route)))

    # R01 amended financial term
    for a in reg.amendments:
        if a.status != "applied":
            continue
        hit = [o for o in obs if o.clause_id == a.target_clause_id and o.category in FINANCIAL]
        if not hit:
            continue
        extra = ""
        for o in hit:
            if o.category == "ld" and _num(o.parameters.get("cap_pct")) and _num(o.parameters.get("rate_pct")):
                extra = (f" At the amended rate the {o.parameters['cap_pct']:g}% cap is reached after "
                         f"{math.ceil(float(o.parameters['cap_pct']) / float(o.parameters['rate_pct']))} weeks.")
            _flag(o, "R01", "high", f"Amended by {a.source_label}: \"{a.old_text}\" → \"{a.new_text}\".")
        add("R01", f"{a.target_clause_id} financial term amended by {a.source_label}", "high",
            "Changed financial term.",
            f"{a.source_label} replaced \"{a.old_text}\" with \"{a.new_text}\" in {a.target_clause_id}.{extra} "
            f"Anyone working from the tender-stage text will under-state the exposure.",
            [a.target_clause_id, a.source_label], route=["contracts manager", "planning", "billing"])

    # R02 cap interaction (disapplied cap + aggregate liability cap present) -> Legal
    caps = [o for o in obs if o.category == "liability" and o.parameters.get("cap_pct") is not None]
    for o in obs:
        for r in o.relationships:
            if r.type == "disapplies" and ("cap" in r.scope.lower() or "ceiling" in r.scope.lower()) and caps:
                cap_ids = [c.clause_id for c in caps]
                _flag(o, "R02", "critical",
                      f"{o.clause_id} disapplies the {r.target} {r.scope}; interaction with the aggregate "
                      f"liability cap ({', '.join(cap_ids)}) needs legal review. No interpretation asserted.",
                      role="legal")
                add("R02", f"{o.clause_id} sits outside the {r.target} {r.scope}", "critical",
                    "Exposure is not bounded within the clause.",
                    f"{o.clause_id} says the {r.target} {r.scope} does not apply; {', '.join(cap_ids)} sets an "
                    f"aggregate liability cap. Whether that cap bounds {o.clause_id} is a legal question. "
                    f"The tool does not decide it.",
                    [o.clause_id, r.target, *cap_ids], role="legal", route=["legal"])

    # R03 time bar
    for o in obs:
        if o.category == "notice" and any(w in str(o.parameters.get("consequence", "")).lower()
                                          for w in ("waive", "bar", "forfeit")):
            _flag(o, "R03", "critical", "Notice obligation with a waiver consequence in the clause text.")
            add("R03", f"{o.parameters.get('days')}-day claim notice ({o.clause_id})", "critical",
                "Possible loss of contractual rights.",
                f"Claims must be notified in writing within {o.parameters.get('days')} days to the "
                f"{o.parameters.get('recipient')}. The clause says un-notified claims are "
                f"'{o.parameters.get('consequence')}'. Whether that applies to a given claim depends on facts "
                f"and law. Site teams must know the clock starts at the event.",
                [o.clause_id], route=["site", "planning", "contracts manager"])

    # R04 missing reference
    for o in obs:
        for m in o.validation.missing_refs:
            add("R04", f"{m} referenced by {o.clause_id} is missing", "high",
                "Cannot check or calculate a financial term.",
                f"{o.clause_id} relies on {m}, which is not in the document set. Obtain it before relying "
                f"on this clause.", [o.clause_id, m], route=["contracts manager"])

    # R05 scoped exception
    for o in obs:
        for r in o.relationships:
            if r.type == "overrides":
                add("R05", f"{o.clause_id} is an exception to {r.target}", "medium",
                    "Scoped exception; mis-applying it affects price claims.",
                    f"{o.clause_id} applies 'notwithstanding' {r.target}, for: {r.scope}. Conditions: "
                    f"{'; '.join(o.conditions) or 'see clause'}. Both clauses must be read together.",
                    [o.clause_id, r.target], route=["contracts manager", "procurement"])

    # R06 assumption / interpretation required
    for o in obs:
        for k, v in o.parameters.items():
            if v == "not_stated":
                route = ["finance"] if o.category == "advance" else ["contracts manager", "legal"]
                role = "finance" if o.category == "advance" else "contracts_manager"
                add("R06", f"{o.clause_id}: '{k}' not stated", "medium",
                    "Calculation depends on an assumption or reviewer choice.",
                    f"The clause is silent on '{k}'. "
                    + ("The tool uses a labelled assumption (A3) and shows it on every output."
                       if o.category == "advance" else
                       "The tool shows both readings until a reviewer records a choice (D25)."),
                    [o.clause_id], role=role, route=route)
        if o.category == "advance":
            add("R06", f"{o.clause_id}: interest basis not stated", "medium",
                "Calculation depends on an assumption.",
                "The clause gives the interest rate but not the base. The tool assumes the outstanding "
                "balance (A10) and shows the full-advance reading alongside.",
                [o.clause_id], role="finance", route=["finance"])

    # R07 dependent dates
    dlp = [o for o in obs if o.category == "dlp" and o.parameters.get("combine") == "later_of"]
    deps = [o for o in obs if any(r.target in {d.clause_id for d in dlp} for r in o.relationships)]
    if dlp:
        add("R07", "Guarantee validity and retention release depend on future actual dates", "medium",
            "Timing / cash-flow.",
            f"{dlp[0].clause_id} ends at the later of two events not yet known. "
            f"{', '.join(sorted({d.clause_id for d in deps})) or 'Other clauses'} key off it. Dates shown "
            f"are planned until actual MC/FA dates are entered.",
            [dlp[0].clause_id, *[d.clause_id for d in deps]], role="finance", route=["treasury", "billing"])

    # R08 commercial cluster
    var = [o for o in obs if o.category == "variation" and o.parameters.get("eot_allowed") is False]
    firm = [o for o in obs if o.category == "price" and o.parameters.get("price_basis") == "firm"]
    lds = [o for o in obs if o.category == "ld"]
    if var and firm and lds:
        add("R08", "Variations without extra time, on a firm price, with LD", "high",
            "Combined exposure ≥ 5% CP is plausible.",
            f"{var[0].clause_id} allows scope changes up to {var[0].parameters.get('band_pct')}% of CP with no "
            f"extension of time; {firm[0].clause_id} fixes the price; LD applies under "
            f"{', '.join(o.clause_id for o in lds)}. Added scope can push the project into LD.",
            [var[0].clause_id, firm[0].clause_id, *[o.clause_id for o in lds]],
            route=["contracts manager", "planning"])

    # R09 cross-contract recovery
    for o in obs:
        if o.category == "recovery" and "other" in str(o.parameters.get("scope", "")).lower():
            add("R09", "Owner may set off across other contracts", "high",
                "Cash exposure outside this contract.",
                f"{o.clause_id}: sums due may be recovered from amounts payable under {o.parameters['scope']}. "
                f"Finance should track cross-contract deductions.", [o.clause_id], role="finance",
                route=["finance", "billing"])

    # R10 short deadline from LOA
    for o in obs:
        p = o.parameters
        if o.obligation_type == "deadline" and str(p.get("from_event", "")).upper() == "LOA" \
                and str(p.get("offset_unit", "")).startswith("day") and _num(p.get("offset_value")) \
                and p["offset_value"] <= 30:
            add("R10", f"{p['offset_value']:g}-day deadline from LOA ({o.clause_id})", "high",
                "Deadline ≤ 30 days.", f"{o.summary} Must be planned before award.",
                [o.clause_id], role="finance", route=["treasury"])

    # R11 downstream restriction
    for o in obs:
        if o.category == "material":
            add("R11", f"Owner-supplied material rules ({o.clause_id})", "medium",
                "Procurement / site process impact.",
                f"{o.summary} Procurement must not buy these items; site must reconcile issues and wastage.",
                [o.clause_id], route=["procurement", "site", "billing"])

    # R12 validation failure
    for o in reg.obligations:
        if o.calc_blocking_flags:
            add("R12", f"{o.obligation_id} failed validation", "high", "Cannot be approved or used in a "
                "calculation as extracted.", "; ".join(f.message for f in o.calc_blocking_flags),
                [o.clause_id], route=["reviewer"])
    # R17 (Phase 6A) possible omission: a sentence with duty wording that no obligation quotes
    for cid, sent in coverage_gaps(reg):
        add("R17", f"{cid}: wording not covered by any extracted obligation", "medium",
            "Medium: a duty may have been missed by extraction; an omission cannot fail any other check.",
            f"This sentence contains duty wording but no obligation in the register quotes it: \"{sent}\". "
            f"Check whether an obligation is missing.", [cid], route=["reviewer"])
    # R16 (Phase 6A) the text does not name the responsible party: a person must confirm it
    unnamed = [o for o in reg.obligations if any(f.code == "PARTY_UNVERIFIED" for f in o.flags)]
    if unnamed:
        add("R16", f"Responsible party not named in the text for {len(unnamed)} obligation(s)", "medium",
            "Medium: the extracted party may be right, but the clause wording does not prove it; nothing "
            "can be approved until a reviewer confirms it.",
            "The tool does not guess who is responsible. Affected: "
            + ", ".join(o.obligation_id for o in unnamed) + ".",
            sorted({o.clause_id for o in unnamed}), route=["reviewer"])
    for x in reg.extraction:
        if x.status in ("failed", "not_available_in_demo"):
            add("R12", f"{x.clause_id} not extracted", "high", "Clause has no obligations in the register.",
                x.message, [x.clause_id], route=["reviewer"])

    # R13 missing prior corrigendum (gap in numbering)
    nums = sorted(c.number for c in reg.corrigenda)
    if nums:
        gaps = [n for n in range(1, nums[-1]) if n not in nums]
        if gaps:
            add("R13", "Possible missing corrigendum: " + ", ".join(f"No. {g}" for g in gaps)
                + " not found in the documents provided", "high",
                "If it exists, it may change a financial term; the numbering alone cannot tell.",
                f"The documents include Corrigendum No. {nums[-1]}, and the numbering suggests earlier "
                f"corrigenda may exist. This is an inference from numbering only, not proof that a document "
                f"is missing: the numbering may be per-package, or No. "
                + ", ".join(map(str, gaps)) + " may have been withdrawn or never issued. Confirm with the "
                f"tender file before relying on the register.",
                [f"Corrigendum No. {n}" for n in nums], route=["contracts manager"])

    # R15 same clause number in more than one document (Phase 5, B11)
    cids = [c.clause_id for c in reg.clauses if c.kind == "clause"]
    for cid in sorted({i for i in cids if cids.count(i) > 1}):
        docs = [c.doc_id for c in reg.clauses if c.clause_id == cid]
        add("R15", f"{cid} appears in {len(docs)} documents", "critical",
            "The register cannot tell which text is the contract.",
            f"{cid} is in {', '.join(docs)}. Its obligations are blocked and no amendment to it is applied "
            f"until a person removes the superseded document or confirms which is current.",
            [cid], route=["contracts manager"])

    # R14 amendment not applied
    for a in reg.amendments:
        if a.status not in ("applied", "rejected"):
            add("R14", f"{a.source_label} → {a.target_clause_id}: {a.status.replace('_', ' ')}", "critical",
                "The clause in the register may not reflect the contract as amended.",
                a.note + f" Corrigendum text: \"{a.sentence}\"", [a.target_clause_id, a.source_label],
                route=["contracts manager"])

    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    risks.sort(key=lambda r: (order[r.severity], r.rule_code))
    for i, r in enumerate(risks, 1):
        r.risk_id = f"RSK-{i:03d}"
    return risks


DUTY_WORDS = re.compile(r"\b(?:shall|will|must|may|is required to|agrees to)\b", re.I)


def coverage_gaps(reg) -> list[tuple[str, str]]:
    """(clause, sentence) pairs where a sentence with duty wording is not quoted by any obligation.
    Clauses whose extraction failed are already reported by R12 and are skipped here."""
    from .grounding import sentences
    from .models import norm_text
    done = {x.clause_id for x in reg.extraction if x.status in ("ok", "no_obligations")}
    out = []
    for c in reg.clauses:
        if c.kind != "clause" or c.clause_id not in done:
            continue
        text = norm_text(c.current.text)
        quotes = [norm_text(o.evidence.quote) for o in reg.obligations if o.clause_id == c.clause_id
                  and o.review.status != "rejected"]
        for a, b in sentences(text):
            sent = text[a:b].strip()
            if DUTY_WORDS.search(sent) and not any(sent in q or (q and q in sent) for q in quotes):
                out.append((c.clause_id, sent))
    return out
