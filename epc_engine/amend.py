"""Corrigenda -> Amendment operations -> new ClauseVersions. Deterministic; no AI.

Approved rules:
  * A corrigendum amends ONLY the clause it names, and only the exact words it quotes (D8, A9).
  * Words must occur exactly once in the target clause; otherwise the amendment fails loudly (E8).
  * Two amendments whose quoted words overlap in the same clause -> 'conflict'; neither applied (E9).
  * Order of corrigenda (D26): explicit references between corrigenda -> effective/issue dates ->
    numbering. If amendments to the SAME clause can only be ordered by numbering, none of them is
    applied until a human confirms the order.
  * Non-standard wording is never applied automatically: it is 'unparsed' (or, in live mode,
    'pending_review' after an AI parse) until a human approves it (E7).
  * Precedence rules carry their basis: contract clause or assumption (D27).
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from functools import cmp_to_key
from typing import Optional

from dateutil.parser import parse as parse_date

from .models import (Amendment, Clause, ClauseVersion, CorrigendumInfo, HumanDecisions,
                     PrecedenceRule, norm_text, sha256_text)

CLAUSE_REF = r"(?:SCC|GCC)\s+\d+(?:\.\d+)*"
REPLACE = re.compile(
    rf'In\s+(?P<target>{CLAUSE_REF}),?\s+the\s+words?\s+"(?P<old>[^"]+)"\s+(?:are|is|shall\s+be)\s+'
    rf'replaced\s+(?:by|with)\s+"(?P<new>[^"]+)"', re.I)
DELETE = re.compile(rf"(?P<target>{CLAUSE_REF})\s+(?:is|shall\s+be)\s+deleted(?:\s+in\s+(?:its\s+)?entirety)?",
                    re.I)
BOILERPLATE = re.compile(r"^(all\s+other\s+terms(\s+and\s+conditions)?\s+(remain|shall\s+remain)\s+unchanged)\.?$",
                         re.I)
DATE = (r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4}|"
        r"[A-Za-z]+\s+\d{1,2},?\s+\d{4})")
CHANGE_WORDS = re.compile(r"\b(replace|revis|amend|modif|substitut|delet|insert|add)\w*", re.I)


def _sentences(text: str) -> list[str]:
    # split on ". " that is not inside quotes
    out, buf, inq = [], [], False
    for i, ch in enumerate(text):
        buf.append(ch)
        if ch == '"':
            inq = not inq
        if ch == "." and not inq and (i + 1 == len(text) or text[i + 1] == " "):
            nxt = text[i + 1:i + 3]
            prev = "".join(buf[-6:])
            if re.search(r"\d\.$", prev) and nxt[:1].isdigit():
                continue
            out.append("".join(buf).strip())
            buf = []
    if "".join(buf).strip():
        out.append("".join(buf).strip())
    return out


def _try_date(s: str) -> Optional[date]:
    try:
        return parse_date(s, dayfirst=True, fuzzy=False).date()
    except (ValueError, OverflowError):
        return None


def parse_corrigendum_info(c: Clause) -> CorrigendumInfo:
    num = int(re.search(r"\d+", c.clause_id).group())
    info = CorrigendumInfo(clause_id=c.clause_id, number=num, doc_id=c.doc_id, page=c.page_start)
    meta = f"{c.heading_meta} {c.current.text}"
    m = re.search(r"(\d+)\s+days?\s+(before|after)\s+the\s+([a-z ]+?date)", meta, re.I)
    if m:
        info.relative_days = int(m[1]) * (-1 if m[2].lower() == "before" else 1)
        info.relative_anchor = m[3].strip().lower()
    m = re.search(rf"issued\s+on\s+{DATE}", meta, re.I)
    if m:
        info.issue_date = _try_date(m[1])
    m = re.search(rf"effective\s+(?:from|on)\s+{DATE}", meta, re.I)
    if m:
        info.effective_date = _try_date(m[1])
    for m in re.finditer(r"(?:supersed\w*|in\s+supersession\s+of|amend\w*|modif\w*)\s+Corrigendum\s+No\.\s*(\d+)",
                         meta, re.I):
        info.supersedes.append(int(m[1]))
    return info


def parse_amendments(c: Clause, start_index: int = 1) -> list[Amendment]:
    """Deterministic parse of standard corrigendum wording. Anything else -> 'unparsed'."""
    out: list[Amendment] = []
    n = start_index
    label = c.clause_id
    tag = re.sub(r"\D", "", c.clause_id)
    for sent in _sentences(c.current.text):
        s = norm_text(sent)
        if not s or BOILERPLATE.match(s):
            continue
        m = REPLACE.search(s)
        if m:
            out.append(Amendment(
                amend_id=f"AMD-C{tag}-{n:02d}", source_label=label, source_doc_id=c.doc_id,
                source_page=c.page_start, target_clause_id=re.sub(r"\s+", " ", m["target"]),
                op="replace_words", old_text=m["old"], new_text=m["new"], sentence=s,
                parsed_by="deterministic", status="pending_review"))
            n += 1
            continue
        m = DELETE.search(s)
        if m:
            out.append(Amendment(
                amend_id=f"AMD-C{tag}-{n:02d}", source_label=label, source_doc_id=c.doc_id,
                source_page=c.page_start, target_clause_id=re.sub(r"\s+", " ", m["target"]),
                op="delete_clause", sentence=s, parsed_by="deterministic", status="pending_review"))
            n += 1
            continue
        refs = re.findall(CLAUSE_REF, s)
        if refs or CHANGE_WORDS.search(s):
            out.append(Amendment(
                amend_id=f"AMD-C{tag}-{n:02d}", source_label=label, source_doc_id=c.doc_id,
                source_page=c.page_start,
                target_clause_id=re.sub(r"\s+", " ", refs[0]) if refs else "(not stated)",
                op="unknown", sentence=s, parsed_by="none", status="unparsed",
                note="Wording is not in a standard form the deterministic parser accepts. Not applied. "
                     "A human must read the corrigendum and record the change (or, in live mode, approve "
                     "an AI-parsed draft)."))
            n += 1
    return out


# ------------------------------------------------------------------ ordering (D26)
def _comparable_dates(a: CorrigendumInfo, b: CorrigendumInfo, bid_due: Optional[date]):
    """Return (da, db, label) if the two corrigenda can be compared by date, else None."""
    for attr, label in (("effective_date", "effective dates"), ("issue_date", "issue dates")):
        da, db = getattr(a, attr), getattr(b, attr)
        if da and db and da != db:
            return da, db, label

    def resolve(x: CorrigendumInfo):
        if x.effective_date or x.issue_date:
            return x.effective_date or x.issue_date
        if x.relative_days is not None and bid_due and x.relative_anchor == "bid due date":
            return bid_due + timedelta(days=x.relative_days)
        return None

    ra, rb = resolve(a), resolve(b)
    if ra and rb and ra != rb:
        return ra, rb, "issue dates (relative dates resolved with the entered bid due date)"
    if (a.relative_days is not None and b.relative_days is not None and a.relative_anchor == b.relative_anchor
            and a.relative_days != b.relative_days):
        return a.relative_days, b.relative_days, f"issue dates relative to the {a.relative_anchor}"
    return None


def pair_order(a: CorrigendumInfo, b: CorrigendumInfo, bid_due: Optional[date]) -> tuple[int, str]:
    """-1 if a comes before b. Returns (order, basis) with basis in explicit|dates|numbering."""
    if b.number in a.supersedes:
        return 1, "explicit reference"
    if a.number in b.supersedes:
        return -1, "explicit reference"
    d = _comparable_dates(a, b, bid_due)
    if d:
        return (-1 if d[0] < d[1] else 1), f"dates ({d[2]})"
    return (-1 if a.number < b.number else 1), "numbering (assumption A12)"


def order_corrigenda(infos: list[CorrigendumInfo], decisions: HumanDecisions,
                     bid_due: Optional[date]) -> list[CorrigendumInfo]:
    if decisions.amendment_order and set(decisions.amendment_order) >= {i.clause_id for i in infos}:
        ranked = sorted(infos, key=lambda i: decisions.amendment_order.index(i.clause_id))
        for r, i in enumerate(ranked, 1):
            i.order_rank, i.order_basis = r, "confirmed by a human reviewer"
        return ranked
    ranked = sorted(infos, key=cmp_to_key(lambda a, b: pair_order(a, b, bid_due)[0]))
    for r, i in enumerate(ranked, 1):
        i.order_rank = r
        if len(infos) == 1:
            i.order_basis = "only one corrigendum: order not needed"
        else:
            bases = sorted({pair_order(i, j, bid_due)[1] for j in infos if j is not i})
            i.order_basis = "; ".join(bases)
    return ranked


# ------------------------------------------------------------------ application
def _spans(text: str, needle: str) -> list[tuple[int, int]]:
    out, i = [], text.find(needle)
    while i >= 0:
        out.append((i, i + len(needle)))
        i = text.find(needle, i + 1)
    return out


def apply_amendments(clauses: list[Clause], corr_clauses: list[Clause], decisions: HumanDecisions,
                     bid_due: Optional[date], extra: Optional[list[Amendment]] = None
                     ) -> tuple[list[CorrigendumInfo], list[Amendment], list[str]]:
    """Mutates `clauses` (appends ClauseVersions). Returns corrigendum infos, amendments, warnings."""
    warnings: list[str] = []
    infos = [parse_corrigendum_info(c) for c in corr_clauses]
    ordered = order_corrigenda(infos, decisions, bid_due)
    rank = {i.clause_id: i.order_rank for i in ordered}
    by_id = {c.clause_id: c for c in clauses}
    _ids = [c.clause_id for c in clauses if c.kind == "clause"]
    dup_docs = {i: [c.doc_id for c in clauses if c.clause_id == i] for i in _ids if _ids.count(i) > 1}

    amendments: list[Amendment] = []
    for cc in sorted(corr_clauses, key=lambda c: rank[c.clause_id]):
        amendments.extend(parse_amendments(cc))
    extra = list(extra or []) + list(decisions.manual_amendments)
    covered = {a.sentence for a in extra}
    amendments = [a for a in amendments if not (a.status == "unparsed" and a.sentence in covered)]
    for a in extra:                              # AI-parsed drafts (live mode) and human-recorded ops
        amendments.append(a.model_copy(deep=True))

    # ---- gaps in corrigendum numbering (e.g. only No. 2 present)
    nums = sorted(i.number for i in infos)
    if nums:
        missing = [n for n in range(1, nums[-1]) if n not in nums]
        if missing:
            warnings.append("Possible missing corrigendum: No. " + ", ".join(map(str, missing)) +
                            " was not found in the documents provided. The numbering suggests it may exist; "
                            "this is not proof. Confirm with the tender file.")

    # ---- statuses that do not depend on text
    for a in amendments:
        if a.amend_id in decisions.rejected_amendments:
            a.status, a.note = "rejected", "Rejected by a human reviewer."
        elif a.parsed_by == "ai" and a.amend_id not in decisions.approved_ai_amendments:
            a.status = "pending_review"
            a.note = a.note or "AI-parsed draft: not applied until a human approves it."
        elif a.target_clause_id in dup_docs:
            # Phase 5 fix B11: never guess which copy of a duplicated clause a corrigendum amends.
            a.status = "failed_ambiguous"
            a.note = (f"{a.target_clause_id} appears in more than one document ({', '.join(dup_docs[a.target_clause_id])}). "
                      f"The tool cannot tell which copy this corrigendum amends, so nothing was changed. "
                      f"Remove the superseded document or confirm which is current.")
        elif a.target_clause_id not in by_id and a.op != "unknown":
            a.status = "failed_not_found"
            a.note = (f"Target clause {a.target_clause_id} is not in the document set (missing page, "
                      f"unreadable page, or wrong reference). Nothing was changed.")

    candidates = [a for a in amendments if a.status == "pending_review" and
                  (a.parsed_by in ("deterministic", "human") or a.amend_id in decisions.approved_ai_amendments)]

    # ---- order safety: same clause touched by >1 corrigendum, ordered only by numbering
    info_by = {i.clause_id: i for i in infos}
    by_target: dict[str, list[Amendment]] = {}
    for a in candidates:
        by_target.setdefault(a.target_clause_id, []).append(a)
    human_confirmed = bool(decisions.amendment_order)
    for target, group in by_target.items():
        sources = sorted({a.source_label for a in group})
        if len(sources) < 2 or human_confirmed:
            continue
        weak = any(pair_order(info_by[x], info_by[y], bid_due)[1].startswith("numbering")
                   for i, x in enumerate(sources) for y in sources[i + 1:])
        if weak:
            for a in group:
                a.status = "order_unresolved"
                a.note = (f"{target} is amended by {', '.join(sources)}, and their order can only be "
                          f"inferred from numbering. Not applied until a reviewer confirms the order.")

    # ---- overlap conflicts in the original text
    for target, group in by_target.items():
        live = [a for a in group if a.status == "pending_review" and a.op == "replace_words"]
        base = by_id[target].versions[0].text if target in by_id else ""
        for i, a in enumerate(live):
            for b in live[i + 1:]:
                if any(s1 < e2 and s2 < e1 for s1, e1 in _spans(base, a.old_text)
                       for s2, e2 in _spans(base, b.old_text)):
                    for x, y in ((a, b), (b, a)):
                        x.status = "conflict"
                        x.note = f"Changes the same words as {y.amend_id} ({y.source_label}). A human must choose."

    # ---- apply in corrigendum order
    for a in sorted(candidates, key=lambda a: (rank.get(a.source_label, 999), a.amend_id)):
        if a.status != "pending_review":
            continue
        clause = by_id[a.target_clause_id]
        text = clause.current.text
        if a.op == "replace_words":
            hits = _spans(text, a.old_text)
            if len(hits) == 0:
                a.status = "failed_not_found"
                a.note = (f'The words "{a.old_text}" do not occur in {clause.clause_id} '
                          f"(v{clause.current.version}). Nothing was changed.")
                continue
            if len(hits) > 1:
                a.status = "failed_ambiguous"
                a.note = f'The words occur {len(hits)} times in {clause.clause_id}; cannot tell which. Not applied.'
                continue
            new_text = text.replace(a.old_text, a.new_text, 1)
        elif a.op == "delete_clause":
            new_text = "[Clause deleted by " + a.source_label + "]"
        else:
            continue
        v = clause.current.version + 1
        clause.versions.append(ClauseVersion(version=v, text=new_text, sha256=sha256_text(new_text),
                                             created_by_amendment=a.amend_id))
        a.status, a.resulting_version = "applied", v
        a.note = (f"Applied deterministically to {clause.clause_id} only (exact words found once). "
                  f"Version {v} created; version 1 kept.")
    return ordered, amendments, warnings


def precedence_rules(clauses: list[Clause]) -> list[PrecedenceRule]:
    """Show precedence rules with their basis (D27). Never parse a precedence clause automatically."""
    rules: list[PrecedenceRule] = []
    contract_hits = [c for c in clauses if c.kind == "clause" and
                     re.search(r"precedence|order of priority|prevail", f"{c.title} {c.current.text}", re.I)]
    for c in contract_hits:
        rules.append(PrecedenceRule(rule=f"{c.clause_id} addresses precedence: a reviewer must read it and "
                                         f"confirm how it applies (not interpreted by the tool).",
                                    basis="contract", source=c.clause_id))
    rules += [
        PrecedenceRule(rule="A corrigendum amends only the clauses it names, and only the words it quotes.",
                       basis="assumption", source="A9"),
        PrecedenceRule(rule="Where corrigenda conflict, the later one prevails. 'Later' = explicit reference, "
                            "then dates; numbering only as a labelled fallback (D26).",
                       basis="assumption", source="A9 / A12"),
        PrecedenceRule(rule="SCC prevail over GCC (GCC are not parsed in this MVP).",
                       basis="assumption", source="A9"),
        PrecedenceRule(rule="Clause-level words such as 'notwithstanding', 'shall not apply' and 'in addition "
                            "to' are recorded as relationships and flagged; their legal effect is not decided.",
                       basis="contract", source="wording in the clauses themselves"),
    ]
    return rules
