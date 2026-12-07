import json
import os
from pathlib import Path

import pytest

from epc_engine.ingest import document_from_pages, load_pdf
from epc_engine.llm.demo import DemoProvider
from epc_engine.pipeline import SAMPLE_FILES, build_register

# Tests must never read the developer's real .env (it may hold live keys): see llm/localconfig.py.
os.environ["EPC_IGNORE_LOCAL_ENV"] = "1"
for _k in ("LLM_PROVIDER", "GROQ_API_KEY", "GROQ_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL"):
    os.environ.pop(_k, None)

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
SOURCE = json.loads((SAMPLE / "appendix_b_source.json").read_text(encoding="utf-8"))
CLAUSE_TEXT = {c["id"]: c["body"] for c in SOURCE["contract"]["clauses"]}


@pytest.fixture(scope="session")
def sample_docs():
    return [load_pdf(p) for p in SAMPLE_FILES]


@pytest.fixture(scope="session")
def demo():
    return DemoProvider()


@pytest.fixture
def reg(sample_docs, demo):
    return build_register([d.model_copy(deep=True) for d in sample_docs], demo)


def text_doc(doc_id, *pages):
    return document_from_pages(doc_id, f"{doc_id}.txt", list(pages))


def corr_doc(doc_id, heading, body):
    return text_doc(doc_id, f"{heading} {body}")


def contract_doc(clause_ids=None):
    ids = clause_ids or list(CLAUSE_TEXT)
    return text_doc("contract", "\n".join(f"{c} {t}. {CLAUSE_TEXT[c]}" for c, t in
                                          [(c["id"], c["title"]) for c in SOURCE["contract"]["clauses"]] if c in ids))


# ---------------------------------------------------------------- Phase 6A review step
def confirm_open(reg, oid, reviewer="Test Reviewer", role=None):
    """Do what a reviewer now must do before approving: confirm each field the validator could not settle
    from the text (status 'unverified'). Contradicted fields are NOT touched: they need an edit that passes validation, or a rejection (D53)."""
    from epc_engine import review
    o = reg.obligation(oid)
    if role not in ("contracts_manager", "legal"):
        role = "legal" if o.requires_legal else "contracts_manager"
    for e in list(o.field_evidence):
        if e.status == "unverified" and e.decision is None:
            review.decide_field(reg, oid, e.field, reviewer, role, "checked against the clause text (test)")


def approve_checked(reg, oid, reviewer, role, comment=""):
    from epc_engine import review
    confirm_open(reg, oid, reviewer, role)
    review.approve(reg, oid, reviewer, role, comment)
