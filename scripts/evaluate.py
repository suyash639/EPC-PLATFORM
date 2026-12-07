"""Run the gold-set evaluation (Phase 5) and write docs/eval/<mode>.{json,md}.

    python scripts/evaluate.py --provider demo          # pipeline validation (NOT model accuracy)
    python scripts/evaluate.py --provider seeded        # evaluator self-check: 5 known injected errors
    python scripts/evaluate.py --provider groq          # live model accuracy; needs GROQ_API_KEY + GROQ_MODEL
    python scripts/evaluate.py --provider gemini        # live model accuracy; needs GEMINI_API_KEY + GEMINI_MODEL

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
from epc_engine.evaluate import SeededErrorProvider, evaluate, load_gold, to_markdown  # noqa: E402
from epc_engine.llm.base import ConfigError  # noqa: E402
from epc_engine.llm.demo import DemoProvider  # noqa: E402
from epc_engine.llm.factory import get_provider  # noqa: E402
from epc_engine.pipeline import build_register, load_sample_documents  # noqa: E402

CAVEATS = {
    "demo": ("PIPELINE VALIDATION, NOT MODEL ACCURACY. The demo fixture and the gold set were written by the "
             "same author from the same text, so this score is expected to be high. It shows that the "
             "deterministic pipeline (segmentation, amendment, grounding, matching) carries correct data end to "
             "end, and it records where the fixture itself disagrees with the gold set."),
    "seeded": ("EVALUATOR SELF-CHECK. Demo output with five known injected errors. Each one must show up as a "
               "drop in the matching metric; otherwise the evaluator is not trustworthy for live runs."),
    "live": ("LIVE MODEL ACCURACY on 14 fictional clauses. One run, temperature 0. A small sample: treat as "
             "indicative only, not a production accuracy claim."),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="demo", choices=["demo", "seeded", "groq", "gemini"])
    ap.add_argument("--out", default=str(ROOT / "docs" / "eval"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    src = json.loads((ROOT / "data/sample/appendix_b_source.json").read_text(encoding="utf-8"))
    source_text = {c["id"]: c["body"] for c in src["contract"]["clauses"]}

    if a.provider in ("groq", "gemini"):
        try:
            provider = get_provider(a.provider, os.environ)
        except ConfigError as exc:
            msg = (f"# Live evaluation: {a.provider}\n\n**NOT RUN** ({stamp}). {exc}\n\n"
                   f"No credentials were available, so live model accuracy is **unverified**. No numbers are "
                   f"reported and no demo data was substituted.\n")
            (out / f"{a.provider}.md").write_text(msg, encoding="utf-8")
            (out / f"{a.provider}.json").write_text(json.dumps({"provider": a.provider, "status": "not_run",
                                                                "reason": str(exc), "at": stamp}, indent=1))
            print(msg)
            return 2
        caveat = CAVEATS["live"]
    elif a.provider == "seeded":
        provider, caveat = SeededErrorProvider(DemoProvider()), CAVEATS["seeded"]
    else:
        provider, caveat = DemoProvider(), CAVEATS["demo"]

    reg = build_register(load_sample_documents(), provider)
    res = evaluate(reg, load_gold(), source_text)
    res["at"], res["caveat"] = stamp, caveat
    if a.provider == "seeded":
        res["injected_errors"] = SeededErrorProvider.ERRORS
    md = to_markdown(res, f"Gold-set evaluation: {a.provider} ({stamp})", caveat)
    if a.provider == "seeded":
        md += "\nInjected errors:\n" + "\n".join(f"- {k}: {v}" for k, v in SeededErrorProvider.ERRORS.items()) + "\n"
    (out / f"{a.provider}.md").write_text(md, encoding="utf-8")
    (out / f"{a.provider}.json").write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False))
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
