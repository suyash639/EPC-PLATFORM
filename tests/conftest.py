import json
from pathlib import Path

import pytest

from epc_engine.ingest import document_from_pages, load_pdf
from epc_engine.llm.demo import DemoProvider
from epc_engine.pipeline import SAMPLE_FILES, build_register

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
