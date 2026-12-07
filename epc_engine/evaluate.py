"""Score a built register against the Appendix B gold set (Phase 5).

Two uses, which must never be confused:
  * demo mode  -> PIPELINE VALIDATION. The demo fixture was hand-authored by the same author as the gold
                  set, so a high score shows the pipeline carries correct data end to end. It is NOT a
                  measure of model accuracy.
  * live mode  -> MODEL ACCURACY (Groq / Gemini), only when real credentials are configured. If they are
                  not, the report says "not run" and gives no numbers.

Everything here is deterministic. Metrics:
  clause_extraction      gold clauses found with the right page and verbatim text; extra clauses counted
  obligation_recall      gold obligations matched by some extracted obligation
  obligation_precision   extracted obligations that match a gold obligation (extras are not "wrong",
                         but are reported so a reviewer can look at them)
  field_accuracy         over every scored field of every gold obligation (unmatched gold => all wrong)
  numeric_accuracy       the numeric subset of the fields
  unsupported_rate       extracted obligations whose quote is not verbatim or whose numbers are not in
                         the clause (UNGROUNDED_*), or with INVALID_PARAMETER, / all extracted
  amendment_*            applied amendments vs gold (target, old words, new words); false amendments
  issue_detection        expected review issues raised by flags or risk rules
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import ContractRegister, Obligation, norm_text

GOLD_PATH = Path(__file__).resolve().parents[1] / "data" / "gold" / "appendix_b_gold.json"
UNSUPPORTED = ("UNGROUNDED_QUOTE", "UNGROUNDED_NUMBER", "INVALID_PARAMETER")


def load_gold(path: Path = GOLD_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _flat(v: Any) -> str:
    if isinstance(v, (list, tuple)):
        return " ".join(_flat(x) for x in v)
    if isinstance(v, dict):
        return " ".join(_flat(x) for x in v.values())
    return str(v)


def _num_eq(a: Any, b: Any) -> bool:
    try:
        return not isinstance(a, bool) and abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


def field_checks(g: dict, o: Obligation | None) -> list[dict]:
    """Every scored field of one gold obligation against one extracted obligation (or None)."""
    out = []
    p = o.parameters if o else {}

    def add(field, kind, expected, got, ok):
        out.append({"gid": g["gid"], "field": field, "kind": kind, "expected": expected,
                    "got": got, "ok": bool(o is not None and ok)})

    if "party" in g:
        got = o.obligated_party if o else None
        add("obligated_party", "text", g["party"], got, str(got).strip().lower() == g["party"].lower())
    for k, v in g.get("numbers", {}).items():
        add(k, "number", v, p.get(k), _num_eq(p.get(k), v))
    for k, v in g.get("numbers_in_list", {}).items():
        nums = []
        for item in p.get(k, []) if isinstance(p.get(k), list) else []:
            nums += [x for x in (item.values() if isinstance(item, dict) else [item])
                     if isinstance(x, (int, float)) and not isinstance(x, bool)]
        for n in v:
            add(f"{k}[{n}]", "number", n, nums, any(_num_eq(x, n) for x in nums))
    for k, v in g.get("contains", {}).items():
        add(k, "text", v, p.get(k), k in p and v.lower() in _flat(p.get(k)).lower())
    for k, v in g.get("equals", {}).items():
        add(k, "text", v, p.get(k), k in p and p.get(k) == v)
    for k in g.get("absent", []):
        add(f"no {k}", "text", "absent", p.get(k), k not in p)
    rels = {(r.type, r.target) for r in o.relationships} if o else set()
    for t, target in g.get("relationships", []):
        add(f"rel {t} {target}", "text", True, sorted(rels), (t, target) in rels)
    if "quote_contains" in g:
        got = o.evidence.quote if o else None
        add("quote", "text", g["quote_contains"], got, g["quote_contains"].lower() in str(got).lower())
    return out


def _candidates(g: dict, obs: list[Obligation]) -> list[Obligation]:
    out = []
    for o in obs:
        if o.clause_id != g["clause_id"] or o.category not in g["category"]:
            continue
        if g.get("match_by_quote"):
            if g["quote_contains"].lower() in o.evidence.quote.lower():
                out.append(o)
            continue
        if "obligation_type" in g and o.obligation_type not in g["obligation_type"]:
            continue
        if any(not (_num_eq(o.parameters.get(k), v) if isinstance(v, (int, float)) and not isinstance(v, bool)
                    else o.parameters.get(k) == v) for k, v in g.get("key", {}).items()):
            continue
        out.append(o)
    return out


def match(gold: dict, obs: list[Obligation]) -> dict[str, Obligation | None]:
    """Greedy one-to-one match, best field score first. Quote-matched items may share an obligation
    (an implied duty is captured if it is quoted inside a broader obligation)."""
    pairs = []
    for g in gold["obligations"]:
        for o in _candidates(g, obs):
            score = sum(c["ok"] for c in field_checks(g, o))
            pairs.append((score, g["gid"], o.obligation_id, o))
    pairs.sort(key=lambda x: (-x[0], x[1], x[2]))
    by_gid: dict[str, Obligation | None] = {g["gid"]: None for g in gold["obligations"]}
    shared_ok = {g["gid"] for g in gold["obligations"] if g.get("match_by_quote")}
    used: set[str] = set()
    for _, gid, oid, o in pairs:
        if by_gid[gid] is not None:
            continue
        if gid in shared_ok:
            by_gid[gid] = o
        elif oid not in used:
            by_gid[gid] = o
            used.add(oid)
    return by_gid


def _ratio(n: int, d: int) -> dict:
    return {"correct": n, "total": d, "rate": round(n / d, 4) if d else None}


def evaluate(reg: ContractRegister, gold: dict | None = None, source_text: dict | None = None) -> dict:
    gold = gold or load_gold()
    obs = list(reg.obligations)

    # ---- clause extraction (segmentation): id, page, verbatim text
    seg_rows, seg_ok = [], 0
    for gc in gold["clauses"]:
        c = reg.clause(gc["clause_id"])
        page_ok = c is not None and c.page_start == gc["page"]
        text_ok = True
        if source_text is not None:
            text_ok = c is not None and norm_text(c.versions[0].text) == norm_text(source_text[gc["clause_id"]])
        ok = c is not None and page_ok and text_ok
        seg_ok += ok
        seg_rows.append({"clause_id": gc["clause_id"], "found": c is not None, "page_ok": page_ok,
                         "text_verbatim": text_ok})
    gold_ids = {c["clause_id"] for c in gold["clauses"]} | {c["clause_id"] for c in gold["corrigenda"]}
    extra = [c.clause_id for c in reg.clauses if c.clause_id not in gold_ids and not c.clause_id.startswith("PREAMBLE")]

    # ---- obligations
    m = match(gold, obs)
    checks = [c for g in gold["obligations"] for c in field_checks(g, m[g["gid"]])]
    nums = [c for c in checks if c["kind"] == "number"]
    matched_oids = {o.obligation_id for o in m.values() if o is not None}
    unmatched_extracted = [o.obligation_id for o in obs if o.obligation_id not in matched_oids]
    unsupported = [o.obligation_id for o in obs if any(f.code in UNSUPPORTED for f in o.flags)]

    # ---- amendments
    applied = [a for a in reg.amendments if a.status == "applied"]
    key = lambda t, o, n: (t, norm_text(o), norm_text(n))
    gold_am = {key(a["target"], a["old_text"], a["new_text"]) for a in gold["amendments"]}
    got_am = {key(a.target_clause_id, a.old_text, a.new_text) for a in applied}
    false_targets = sorted({a.target_clause_id for a in applied} & set(gold["must_not_amend"]))
    changed = sorted(c.clause_id for c in reg.clauses if len(c.versions) > 1)

    # ---- issues
    issue_rows = []
    for i in gold["expected_issues"]:
        by_risk = "risk_rule" in i and any(r.rule_code == i["risk_rule"] and i["clause"] in r.clauses
                                           for r in reg.risks)
        by_flag = "flag" in i and any(o.clause_id == i["clause"] and any(f.code == i["flag"] for f in o.flags)
                                      for o in obs)
        issue_rows.append({"id": i["id"], "what": i["what"], "detected": bool(by_risk or by_flag)})

    return {
        "mode": reg.provider_label,
        "clause_extraction": _ratio(seg_ok, len(gold["clauses"])) | {"extra_clauses": extra, "rows": seg_rows},
        "obligation_recall": _ratio(sum(o is not None for o in m.values()), len(gold["obligations"])),
        "obligation_precision": _ratio(len(obs) - len(unmatched_extracted), len(obs))
                                | {"unmatched_extracted": unmatched_extracted},
        "field_accuracy": _ratio(sum(c["ok"] for c in checks), len(checks)),
        "numeric_accuracy": _ratio(sum(c["ok"] for c in nums), len(nums)),
        "unsupported_rate": {"count": len(unsupported), "total": len(obs),
                             "rate": round(len(unsupported) / len(obs), 4) if obs else None,
                             "ids": unsupported},
        "amendment_recall": _ratio(len(gold_am & got_am), len(gold_am)),
        "amendment_precision": _ratio(len(gold_am & got_am), len(got_am)),
        "false_amendments": false_targets,
        "clauses_with_new_versions": changed,
        "issue_detection": _ratio(sum(r["detected"] for r in issue_rows), len(issue_rows)) | {"rows": issue_rows},
        "matches": {gid: (o.obligation_id if o else None) for gid, o in m.items()},
        "field_errors": [c for c in checks if not c["ok"]],
        "extraction_status": {x.clause_id: x.status for x in reg.extraction},
    }


def to_markdown(res: dict, title: str, caveat: str) -> str:
    def pct(r):
        return "n/a" if r.get("rate") is None else f"{r['rate'] * 100:.1f}%"
    rows = [("Clause extraction (id + page + verbatim text)", res["clause_extraction"]),
            ("Obligation recall (gold items found)", res["obligation_recall"]),
            ("Obligation precision (extracted items matching gold)", res["obligation_precision"]),
            ("Obligation field accuracy", res["field_accuracy"]),
            ("Numerical extraction accuracy", res["numeric_accuracy"]),
            ("Amendment identification: recall", res["amendment_recall"]),
            ("Amendment identification: precision", res["amendment_precision"]),
            ("Review issues detected", res["issue_detection"])]
    lines = [f"## {title}", "", f"> {caveat}", "", f"Mode: `{res['mode']}`", "",
             "| Metric | Result | Rate |", "|---|---|---|"]
    lines += [f"| {n} | {r['correct']} / {r['total']} | {pct(r)} |" for n, r in rows]
    u = res["unsupported_rate"]
    lines.append(f"| Unsupported statement rate (lower is better) | {u['count']} / {u['total']} | {pct(u)} |")
    lines += ["", f"- False amendments (clauses that must not change but did): {res['false_amendments'] or 'none'}",
              f"- Clauses with a new version: {res['clauses_with_new_versions']}",
              f"- Extra clauses not in gold: {res['clause_extraction']['extra_clauses'] or 'none'}",
              f"- Extracted obligations not matching a gold item: {res['obligation_precision']['unmatched_extracted'] or 'none'}"]
    if res["field_errors"]:
        lines += ["", "Field errors:", "", "| Gold | Field | Expected | Got |", "|---|---|---|---|"]
        lines += [f"| {e['gid']} | {e['field']} | {e['expected']} | {str(e['got'])[:60]} |" for e in res["field_errors"]]
    missed = [r for r in res["issue_detection"]["rows"] if not r["detected"]]
    if missed:
        lines += ["", "Issues not detected: " + "; ".join(f"{r['id']} {r['what']}" for r in missed)]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- evaluator self-check
class SeededErrorProvider:
    """Wraps the demo provider and injects five KNOWN errors of the kinds an LLM makes. Used only to
    prove the evaluator and the validators detect them; it is not a model and never runs in the app."""
    name, model, is_live = "seeded-errors", "demo+5-known-errors", False
    ERRORS = {
        "SCC 12.1": "stale pre-corrigendum rate: rate_pct 1 -> 0.5",
        "SCC 12.3": "invented cap: cap_pct 10 added to the milestone LD",
        "SCC 18.1": "omission: the claim-notice obligation is dropped",
        "SCC 26.1": "paraphrased quote (not verbatim)",
        "SCC 9.1": "wrong party: payment deadline assigned to the Contractor",
    }

    def __init__(self, inner):
        self.inner = inner

    def complete_json(self, system, user, schema, meta):
        import copy
        out = copy.deepcopy(self.inner.complete_json(system, user, schema, meta))
        cid, obs = meta["clause_id"], out["obligations"]
        if cid == "SCC 12.1":
            obs[0]["parameters"]["rate_pct"] = 0.5
        elif cid == "SCC 12.3":
            next(o for o in obs if o["category"] == "ld")["parameters"]["cap_pct"] = 10
        elif cid == "SCC 18.1":
            out["obligations"] = []
        elif cid == "SCC 26.1":
            obs[0]["quote"] = "The Contractor's liability is capped at the Contract Price."
        elif cid == "SCC 9.1":
            next(o for o in obs if o["category"] == "payment")["obligated_party"] = "Contractor"
        return out
