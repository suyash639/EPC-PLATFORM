"""Run the gold-set evaluation (Phase 5) and write docs/eval/<mode>.{json,md}.

    python scripts/evaluate.py --provider demo          # pipeline validation (NOT model accuracy)
    python scripts/evaluate.py --provider seeded        # evaluator self-check: 7 known injected errors
    python scripts/evaluate.py --provider groq          # live model accuracy; needs GROQ_API_KEY + GROQ_MODEL
    python scripts/evaluate.py --provider gemini        # live model accuracy; needs GEMINI_API_KEY + GEMINI_MODEL
    python scripts/evaluate.py --provider live          # groq and gemini, each run independently

Keys are read from the environment or the git-ignored local file .env (see .env.example and
scripts/check_llm_config.py). Key values are never printed or written to a report.

A live run without credentials writes a "NOT RUN" report and exits 2. It never substitutes demo data.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from epc_engine.evaluate import SeededErrorProvider, evaluate, load_gold, seeded_detection, to_markdown  # noqa: E402
from epc_engine.llm.localconfig import load_local_env  # noqa: E402
from epc_engine.llm.base import ConfigError  # noqa: E402
from epc_engine.llm.demo import DemoProvider  # noqa: E402
from epc_engine.llm.factory import get_provider  # noqa: E402
from epc_engine.pipeline import build_register, load_sample_documents  # noqa: E402

CAVEATS = {
    "demo": ("PIPELINE VALIDATION, NOT MODEL ACCURACY. The demo fixture and the gold set were written by the "
             "same author from the same text, so this score is expected to be high. It shows that the "
             "deterministic pipeline (segmentation, amendment, grounding, matching) carries correct data end to "
             "end, and it records where the fixture itself disagrees with the gold set."),
    "seeded": ("EVALUATOR SELF-CHECK. Demo output with seven known injected errors. Each one must show up as a "
               "drop in the matching metric; otherwise the evaluator is not trustworthy for live runs. The table "
               "at the end shows what the APP does about each error, independently of the gold set."),
    "live": ("LIVE MODEL ACCURACY on 14 fictional clauses and 19 gold obligations. One run, temperature 0, "
             "against a gold set whose human sign-off is PENDING. Far too small to establish production-grade "
             "accuracy: indicative only."),
}


def run_one(name: str, out: Path, stamp: str, source_text: dict) -> int:
    if name in ("groq", "gemini"):
        try:
            provider = get_provider(name, os.environ)
        except ConfigError as exc:
            msg = (f"# Live evaluation: {name}\n\n**NOT RUN** ({stamp}). {exc}\n\n"
                   f"No credentials were available, so live model accuracy is **unverified**. No numbers are "
                   f"reported and no demo data was substituted. To run it, put the key and model in the "
                   f"git-ignored `.env` (see `.env.example`), check with `python scripts/check_llm_config.py`, "
                   f"then re-run this script.\n")
            (out / f"{name}.md").write_text(msg, encoding="utf-8")
            (out / f"{name}.json").write_text(json.dumps({"provider": name, "status": "not_run",
                                                          "reason": str(exc), "at": stamp}, indent=1))
            print(msg)
            return 2
        caveat = CAVEATS["live"]
    elif name == "seeded":
        provider, caveat = SeededErrorProvider(DemoProvider()), CAVEATS["seeded"]
    else:
        provider, caveat = DemoProvider(), CAVEATS["demo"]

    reg = build_register(load_sample_documents(), provider)
    res = evaluate(reg, load_gold(), source_text)
    res["at"], res["caveat"] = stamp, caveat
    md = to_markdown(res, f"Gold-set evaluation: {name} ({stamp})", caveat)
    if name == "seeded":
        det = seeded_detection(reg)
        res["injected_errors"], res["app_detection"] = SeededErrorProvider.ERRORS, det
        md += ("\n### What the app itself does about each injected error (no gold set involved)\n\n"
               "| Clause | Injected error | App outcome | Blocking codes |\n|---|---|---|---|\n"
               + "\n".join(f"| {r['clause']} | {r['error']} | {r['app_outcome']} | {', '.join(r['blocking_codes']) or '—'} |"
                           for r in det) + "\n\nNote: on SCC 9.1 the text names no payer, so the app holds the "
               "payment obligation for a person to confirm the party whether or not it is right. That is a forced "
               "review, not proof that the app recognised this particular error.\n")
    (out / f"{name}.md").write_text(md, encoding="utf-8")
    (out / f"{name}.json").write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False))
    print(md)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="demo", choices=["demo", "seeded", "groq", "gemini", "live"])
    ap.add_argument("--out", default=str(ROOT / "docs" / "eval"))
    a = ap.parse_args()
    load_local_env()                       # git-ignored local file; values are never printed
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    src = json.loads((ROOT / "data/sample/appendix_b_source.json").read_text(encoding="utf-8"))
    source_text = {c["id"]: c["body"] for c in src["contract"]["clauses"]}
    names = ["groq", "gemini"] if a.provider == "live" else [a.provider]
    codes = [run_one(n, out, stamp, source_text) for n in names]   # each provider independently
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
