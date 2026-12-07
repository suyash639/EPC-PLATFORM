"""Machine checks on the gold set (Phase 5): every anchor and every gold number must occur verbatim in the
clause text; optionally, every clause body must also occur verbatim in the ORIGINAL assignment PDF.

    python scripts/verify_gold.py                                  # gold vs data/sample/appendix_b_source.json
    python scripts/verify_gold.py --original "/path/to/assignment.pdf"

The original PDF is not in the repo (D29); pass its path to run the second check.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from epc_engine.evaluate import load_gold  # noqa: E402
from epc_engine.validate import numbers_in_text  # noqa: E402


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    for a, b in {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"}.items():
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def check(original: str | None = None) -> list[str]:
    src = json.loads((ROOT / "data/sample/appendix_b_source.json").read_text(encoding="utf-8"))
    body = {c["id"]: c["body"] for c in src["contract"]["clauses"]}
    titles = {c["id"]: (c["title"], c["page"]) for c in src["contract"]["clauses"]}
    amended = dict(body)
    gold = load_gold()
    for a in gold["amendments"]:
        amended[a["target"]] = amended[a["target"]].replace(a["old_text"], a["new_text"])
    problems = []
    for c in gold["clauses"]:
        if titles.get(c["clause_id"]) != (c["title"], c["page"]):
            problems.append(f"clause {c['clause_id']}: title/page differ from source")
    for a in gold["amendments"]:
        if body[a["target"]].count(a["old_text"]) != 1:
            problems.append(f"amendment old_text not exactly once in {a['target']}")
        if norm(a["old_text"]) not in norm(src["corrigendum"]["body"]) or norm(a["new_text"]) not in norm(src["corrigendum"]["body"]):
            problems.append("amendment words not verbatim in the corrigendum")
    for g in gold["obligations"]:
        text = amended[g["clause_id"]]
        if g["anchor"] not in text:
            problems.append(f"{g['gid']}: anchor not verbatim in {g['clause_id']}")
        have = numbers_in_text(text)
        vals = list(g.get("numbers", {}).values()) + [n for v in g.get("numbers_in_list", {}).values() for n in v]
        for v in vals:
            if float(v) not in have:
                problems.append(f"{g['gid']}: number {v} not in {g['clause_id']}")
    if original:
        import pymupdf
        t = norm("\n".join(p.get_text() for p in pymupdf.open(original)))
        for cid, b in body.items():
            if norm(f"{cid} {titles[cid][0]}. {b}") not in t:
                problems.append(f"{cid}: heading + body not verbatim in the original PDF")
        c = src["corrigendum"]
        if norm(f"{c['heading']} ({c['meta']}). {c['body']}") not in t:
            problems.append("Corrigendum No. 2 not verbatim in the original PDF")
    return problems


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", help="path to the original assignment PDF (not in the repo)")
    a = ap.parse_args()
    probs = check(a.original)
    gold = load_gold()
    n_num = sum(len(g.get("numbers", {})) + sum(len(v) for v in g.get("numbers_in_list", {}).values())
                for g in gold["obligations"])
    print(f"Gold set: {len(gold['clauses'])} clauses, {len(gold['obligations'])} obligations, {n_num} numbers, "
          f"{len(gold['amendments'])} amendment(s), {len(gold['expected_issues'])} expected issues.")
    print("Original PDF check:", "run" if a.original else "skipped (no --original given)")
    print("\n".join(probs) if probs else "All checks passed.")
    sys.exit(1 if probs else 0)
