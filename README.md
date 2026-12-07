# EPC Contract Intelligence Engine

A local-first Python and Streamlit application that turns EPC contract PDFs and corrigenda into a cited, amendment-aware obligation register with deterministic date and financial calculations, rule-based risk flags, and a role-gated human review workflow.

## Main Capabilities

- **PDF Ingestion & Clause Segmentation:** Extracts text page by page with PyMuPDF (`epc_engine/ingest.py`), detects pages without a text layer, and segments numbered clauses and corrigenda (`epc_engine/segment.py`).
- **Deterministic Corrigenda & Versioning:** Applies `replace_words` amendments only to named clauses and exact quoted text, keeps prior clause versions, and orders corrigenda by explicit references, dates, or human-confirmed sequence (`epc_engine/amend.py`). Ambiguous, conflicting, duplicate-clause, or unparsed amendments fail visibly without silent edits.
- **Obligation Extraction (Demo & Live LLM Modes):**
  - **Demo mode** (`LLM_PROVIDER=demo`, default): Uses hash-keyed reference extractions (`data/sample/demo_extractions.json`) for the bundled sample contract without API credentials. Unrecognised clauses return `"not available in demo mode"` rather than fabricating output.
  - **Live LLM mode** (`LLM_PROVIDER=groq` or `gemini`): Produces JSON-mode AI drafts (`epc_engine/llm/groq.py`, `epc_engine/llm/gemini.py`) with no silent fallback to demo data on errors or missing credentials.
- **Source Grounding & Validation:** Checks verbatim quotes, numeric values, unit/role proximity (`epc_engine/grounding.py`), responsible-party evidence, cross-references, and parameter bounds (`epc_engine/validate.py`). Contradicted values block approval and calculations until edited with supporting source evidence or rejected; unverified fields require explicit reviewer confirmation.
- **Deterministic Date & Financial Calculators:** Computes key project dates, liquidated damages scenarios, mobilisation advance recovery/interest schedules, retention, claim notice deadlines, wastage recovery, and variation checks from register parameters (`epc_engine/rules/`). Outputs are labelled `PREVIEW` until source obligations are approved.
- **Rule-Based Risk Engine:** Evaluates rules `R01`–`R17` (`epc_engine/risks.py`) with explicit severity bands, rationale, affected clauses, and owner routing (e.g., Legal review for cap-interaction risks).
- **Human Review, Audit Trail & Export:** Supports role-gated actions (`Contracts Manager`, `Legal`, `Finance`), reviewer-configured open interpretations (such as milestone LD part-week rounding), full audit logging (`epc_engine/review.py`), JSON register persistence with re-validation on load, and approved-only JSON/CSV export (`epc_engine/store.py`).

## Architecture & Workflow

```text
PDFs
  └─▶ ingest (PyMuPDF)
        └─▶ segment (clauses, preambles, corrigenda)
              └─▶ amend (deterministic word replacements + versioning)
                    └─▶ extract (Demo fixture OR Groq/Gemini -> draft obligations)
                          └─▶ validate & ground (quotes, numeric roles, party checks)
                                └─▶ risks (R01–R17) + rules (dates & ₹ exposure)
                                      └─▶ human review (approve / edit / reject + audit)
                                            └─▶ export (approved obligations only: JSON / CSV)
```

- Every extracted obligation starts as a draft and carries field-level provenance (`[AI]`, `[Calc]`, `[Human]`).
- Approval is blocked if any blocking validation flag is active or if a required `Legal` review is pending.
- All financial outputs represent illustrative exposure derived from stated inputs and extracted parameters, not binding payable amounts.

## Technology Stack

- **Language:** Python 3.10+
- **UI:** Streamlit (`streamlit>=1.35`)
- **PDF Processing:** PyMuPDF (`pymupdf>=1.24`), ReportLab (`reportlab>=4.0` for sample PDF generation)
- **Data & Schemas:** Pydantic v2 (`pydantic>=2.6,<3`), pandas (`pandas>=2.0`), `python-dateutil>=2.8`
- **LLM HTTP Clients:** `requests>=2.31` (Groq and Gemini REST APIs)
- **Testing:** `pytest>=8.0`

## Project Structure

```text
.
├── app/
│   └── streamlit_app.py          # Six-tab Streamlit web interface
├── data/
│   ├── gold/
│   │   └── appendix_b_gold.json  # Gold reference set for pipeline/extraction evaluation
│   └── sample/
│       ├── appendix_b_scc.pdf    # Sample Special Conditions of Contract PDF
│       ├── appendix_b_source.json
│       ├── corrigendum_2.pdf     # Sample Corrigendum No. 2 PDF
│       ├── demo_extractions.json # Hash-keyed demo reference extractions
│       └── variants/             # Failure-case PDF variants (scanned page, bad numbering, etc.)
├── epc_engine/
│   ├── llm/                      # Provider abstraction, prompts, demo, Groq, Gemini, env loader
│   ├── rules/                    # Deterministic date and financial calculation engines
│   ├── amend.py                  # Corrigendum parsing, ordering, and clause versioning
│   ├── evaluate.py               # Gold-set scoring and seeded-error self-check
│   ├── extract.py                # Clause extraction and parameter/schema checks
│   ├── grounding.py              # Semantic numeric role and responsible-party grounding
│   ├── ingest.py                 # PDF text-layer extraction and document classification
│   ├── models.py                 # Pydantic schema for registers, obligations, flags, and audit events
│   ├── pipeline.py               # End-to-end register orchestration
│   ├── review.py                 # Role-gated review state machine and audit log
│   ├── risks.py                  # Transparent risk rule library (R01–R17)
│   ├── segment.py                # Clause/corrigendum segmentation
│   ├── store.py                  # Register JSON persistence and approved-only JSON/CSV export
│   └── validate.py               # Obligation validation and blocking flags
├── scripts/
│   ├── check_llm_config.py       # Prints configured env var names and set/not-set status
│   ├── evaluate.py               # Runs gold-set evaluation (writes to workspace/eval/)
│   ├── make_sample_pdfs.py       # Regenerates sample and variant PDFs in data/sample/
│   └── verify_gold.py            # Verifies gold set consistency against sample source text
├── tests/                        # Unit, integration, adversarial, grounding, and UI smoke tests
├── .env.example                  # Template for local LLM configuration
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.10 or newer (tested on Python 3.11)
- `pip` and `venv`

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Environment Variable Setup

No API keys are required to run in demo mode or to run the test suite.

To enable a live LLM provider (`groq` or `gemini`), copy `.env.example` to `.env` (which is git-ignored) and fill in your credentials:

```bash
cp .env.example .env
```

Variables read from the environment or `.env`:

| Variable | Values / Purpose |
|---|---|
| `LLM_PROVIDER` | `demo` (default), `groq`, or `gemini` |
| `GROQ_API_KEY` | API key for Groq |
| `GROQ_MODEL` | Groq model identifier |
| `GEMINI_API_KEY` | API key for Google Gemini |
| `GEMINI_MODEL` | Gemini model identifier |

Verify configuration status (prints variable names and `set`/`not set` only, never values):

```bash
python scripts/check_llm_config.py
```

## Running the Application

Start the Streamlit UI:

```bash
streamlit run app/streamlit_app.py
```

In the UI, click **Load sample and run** on Tab 1 (**Documents**) to run the full pipeline in demo mode on the bundled sample contract and corrigendum, or upload your own contract and corrigendum PDFs. You can also select failure-case variants from the dropdown to inspect how the engine handles unparsed amendments, missing text layers, and numbering anomalies.

### CLI Utilities

```bash
# Run gold-set evaluation against the sample contract (outputs to workspace/eval/)
python scripts/evaluate.py --provider demo
python scripts/evaluate.py --provider seeded

# Live provider evaluation (requires corresponding API key and model in env or .env)
python scripts/evaluate.py --provider groq
python scripts/evaluate.py --provider gemini

# Verify gold-set anchors and numbers against data/sample/appendix_b_source.json
python scripts/verify_gold.py

# Optional: regenerate the sample and variant PDFs in data/sample/
python scripts/make_sample_pdfs.py
```

## Running Tests

Run the full test suite (runs offline with mocked HTTP for live provider tests; local `.env` is ignored automatically via `tests/conftest.py`):

```bash
pytest
```

## Current Limitations

- **Simulated reviewer identity:** Reviewer name and role (`Contracts Manager`, `Legal`, `Finance`) are selected in the Streamlit sidebar with no authentication or access-control backend.
- **No OCR for scanned PDFs:** Pages without an embedded PDF text layer are detected and flagged as warnings, but their text is not extracted.
- **Deterministic amendment parser scope:** Only standard `replace_words` corrigendum phrasing (`In <Clause>, the words "..." are replaced by "..."`) is applied automatically. Reworded corrigenda stay `unparsed` (requiring manual entry in demo mode or human approval of an AI draft in live mode).
- **Heuristic grounding and segmentation:** Clause segmentation relies on heading regexes (`SCC`/`GCC`/`Corrigendum`), and numeric/party grounding uses English contract-wording cue tables (`epc_engine/grounding.py`). Non-standard drafting styles may be flagged as `unverified` and require manual confirmation.
- **Sample and gold-set scope:** The bundled demo extractions and gold set cover a small 14-clause fictional sample (`Appendix B`) and are intended for pipeline validation and smoke testing rather than production accuracy benchmarking.
- **Live provider coverage in tests:** Automated tests exercise Groq and Gemini clients using mocked HTTP responses only; live API accuracy and latency depend on the configured external model.
