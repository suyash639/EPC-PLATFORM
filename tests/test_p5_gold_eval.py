"""Phase 5 §5: gold-set evaluation. Demo-mode scoring is PIPELINE validation (fixture and gold share an
author); the seeded-error run proves the evaluator detects mistakes; live accuracy needs real credentials."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from epc_engine.evaluate import SeededErrorProvider, evaluate, load_gold
from epc_engine.pipeline import build_register
from tests.conftest import CLAUSE_TEXT

ROOT = Path(__file__).resolve().parents[1]


def test_demo_pipeline_validation_scores(sample_docs, demo):
    res = evaluate(build_register([d.model_copy(deep=True) for d in sample_docs], demo), load_gold(), CLAUSE_TEXT)
    assert res["clause_extraction"]["rate"] == 1.0 and not res["clause_extraction"]["extra_clauses"]
    assert res["obligation_recall"]["rate"] == 1.0
    assert res["field_accuracy"]["rate"] == 1.0 and res["numeric_accuracy"]["total"] == 22
    assert res["unsupported_rate"]["count"] == 0
    assert res["amendment_recall"]["rate"] == 1.0 and res["amendment_precision"]["rate"] == 1.0
    assert res["false_amendments"] == [] and res["clauses_with_new_versions"] == ["SCC 12.1"]
    assert res["issue_detection"]["rate"] == 1.0
    assert res["mode"].startswith("DEMO")


def test_evaluator_detects_each_seeded_error(sample_docs, demo):
    res = evaluate(build_register([d.model_copy(deep=True) for d in sample_docs], SeededErrorProvider(demo)),
                   load_gold(), CLAUSE_TEXT)
    errs = {(e["gid"], e["field"]) for e in res["field_errors"]}
    assert ("G08", "rate_pct") in errs                     # stale pre-corrigendum rate
    assert ("G10", "no cap_pct") in errs                   # invented cap
    assert res["matches"]["G15"] is None                   # omitted claim notice
    assert ("G06", "obligated_party") in errs              # wrong party
    assert ("G03", "obligated_party") in errs              # wrong party where the text names one (6A)
    assert ("G13", "wastage_allowance_pct") in errs        # swapped numbers (6A)
    unsupported = set(res["unsupported_rate"]["ids"])
    assert {"OBL-SCC12.1-01", "OBL-SCC12.3-02", "OBL-SCC26.1-01", "OBL-SCC4.1-01", "OBL-SCC16.2-01"} <= unsupported
    assert "OBL-SCC9.1-01" not in unsupported              # text names no payer: held for review, not "wrong"
    assert res["numeric_accuracy"]["correct"] == 18 and res["obligation_recall"]["correct"] == 18
    assert not next(r for r in res["issue_detection"]["rows"] if r["id"] == "I7")["detected"]


def test_app_handles_every_seeded_error_without_the_gold_set(sample_docs, demo):
    """Phase 6A: each injected error is blocked, held for a person, or flagged as a possible omission."""
    from epc_engine.evaluate import seeded_detection
    rows = seeded_detection(build_register([d.model_copy(deep=True) for d in sample_docs], SeededErrorProvider(demo)))
    assert len(rows) == 7 and not [r for r in rows if r["app_outcome"].startswith("NOT")]
    by = {r["clause"]: r["app_outcome"] for r in rows}
    assert by["SCC 18.1"].startswith("flagged as possible omission")
    assert by["SCC 9.1"].startswith("held")                # forced review only (text names nobody)


def test_wrong_amendment_is_scored(sample_docs, demo):
    """Amendment metrics: a corrigendum applied to the wrong clause is a false amendment and a miss."""
    from epc_engine.ingest import document_from_pages
    wrong = document_from_pages("c2", "c2.txt", ['Corrigendum No. 2 (issued 10 days before the bid due date). In SCC 12.3, '
                                                 'the words "0.5% of the Contract Price per week" are replaced by '
                                                 '"1% of the Contract Price per week".'])
    reg = build_register([sample_docs[0].model_copy(deep=True), wrong], demo)
    res = evaluate(reg, load_gold(), CLAUSE_TEXT)
    assert res["amendment_recall"]["correct"] == 0 and res["false_amendments"] == ["SCC 12.3"]


def test_live_evaluation_without_credentials_reports_not_run(tmp_path):
    env = {k: v for k, v in __import__("os").environ.items()
           if not k.startswith(("GROQ_", "GEMINI_", "LLM_PROVIDER"))}
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate.py"), "--provider", "groq",
                        "--out", str(tmp_path)], capture_output=True, text=True, env=env, cwd=ROOT)
    assert p.returncode == 2
    rep = json.loads((tmp_path / "groq.json").read_text())
    assert rep["status"] == "not_run" and "field_accuracy" not in rep
    assert "unverified" in (tmp_path / "groq.md").read_text()


def test_provider_failures_mark_the_run_incomplete_not_accuracy(reg):
    """Phase 6A defect: a live run where every call hit a rate limit reported 0% with no warning."""
    from epc_engine.evaluate import evaluate, load_gold, to_markdown
    from epc_engine.models import ExtractionStatus
    reg.extraction = [ExtractionStatus(clause_id="SCC 7.2", clause_version=1, status="failed",
                                       message="Extraction failed (no data shown for this clause; no demo fallback): "
                                               "Provider call failed after 6 attempt(s): 429 Client Error"),
                      ExtractionStatus(clause_id="SCC 1.4", clause_version=1, status="failed",
                                       message="Extraction failed: Output did not match the schema: 'summary'")]
    res = evaluate(reg, load_gold())
    causes = {f["clause_id"]: f["cause"] for f in res["extraction_failures"]}
    assert causes == {"SCC 7.2": "infrastructure", "SCC 1.4": "model_output"}
    md = to_markdown(res, "t", "c")
    assert "INCOMPLETE RUN: 1 of 2" in md and "NOT a measurement of model accuracy" in md
    reg.extraction = []
    assert "INCOMPLETE" not in to_markdown(evaluate(reg, load_gold()), "t", "c")
