# Contract Intelligence Engine (EPC take-home prototype)

This prototype turns a contract PDF and its corrigenda into a cited, amendment-correct obligation register. The register computes key dates and money, flags risks, and gives a human review queue. Nothing becomes contractual until a named reviewer approves it.

It is Part 3 of a PM take-home assignment. All sample data is **fictional**: it is taken from the assignment's Appendix B and regenerated as our own PDFs. The original assignment PDF is not included.

## Run it (about 2 minutes, no API key needed)

```bash
python3.11 -m venv .venv && source .venv/bin/activate      # Python 3.10+
pip install -r requirements.txt
python scripts/make_sample_pdfs.py                           # optional: PDFs are already in data/sample/
streamlit run app/streamlit_app.py                           # then click "Load sample and run"
pytest                                                       # 412 test cases / 190 functions, no network
python scripts/test_matrix.py                                # regenerate docs/phase6a_test_results.md
python scripts/check_llm_config.py                           # which live keys are set (names only, never values)
python scripts/evaluate.py --provider demo|seeded|groq|gemini # gold-set evaluation (live needs keys)
```

## Modes: always visible, never mixed (D3, D22, D31)

| Mode | How | What you see |
|---|---|---|
| **Demo** (default) | No env vars, or `LLM_PROVIDER=demo` | Hand-authored reference extractions for the exact Appendix B sample text. These are not model output. Any other text gives "not available in demo mode", and nothing is invented. |
| **Live: Groq** | `LLM_PROVIDER=groq`, `GROQ_API_KEY`, `GROQ_MODEL` | AI drafts (temperature 0, JSON mode) that go through the same validation and review |
| **Live: Gemini** | `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, `GEMINI_MODEL` | As above |

A live-mode error marks that clause "extraction failed". **It never falls back to demo data.** See `.env.example`.

**Honesty notes**
- The automated tests cover the live providers only against mocked HTTP. Groq was measured live once (openai/gpt-oss-120b, one run, temperature 0, 19 gold obligations; indicative only): obligations found 12/19, extracted items matching gold 11/21, fields 45/76, numbers 16/22, responsible party 7/11; see [`docs/eval/groq.md`](docs/eval/groq.md) and [`docs/eval/groq_failure_examples.md`](docs/eval/groq_failure_examples.md). Two earlier runs were invalid (rate limits, then a prompt defect) and are not counted. Gemini is **not measured** (no credentials). Without keys, `scripts/evaluate.py --provider groq` reports "NOT RUN".
- Demo mode demonstrates the pipeline, not model accuracy.

## What it does

```
PDFs → [ingest] → [segment] → [amend] → [extract] → [validate] → [risks] → [human review] → [rules] → export
        PyMuPDF   regex ids   determin.  [AI]/demo   grounding     R01–R17     role-gated       [Calc]    approved
                  + pages     corrigenda             checks                     + audit          dates/₹   only
```

| Step | Done by | Guarantee |
|---|---|---|
| Clause boundaries, ids, pages | Python | Text before the first heading is kept. Unrecognised numbering raises a warning. Pages with no text layer are reported. |
| Corrigenda | Python | Exact words, exactly once, in the named clause only. Old versions are kept. Not-found, ambiguous, conflicting or unparsed amendments fail loudly. **Order** comes from explicit references, then dates; amendments to the same clause that can only be ordered by numbering wait for a human (D26). |
| Reading a clause into obligations | LLM or demo fixture **[AI]** | Always a draft |
| Checking the reading | Python | The quote must be verbatim, every number must appear in the clause, references must resolve, and parameters must match the registry. Any failure blocks approval. |
| Dates and money | Python **[Calc]** | Parameters come from obligations, not constants, so the Corrigendum No. 2 rate flows through. Results are labelled "preview" until the inputs are approved. Formula, source and assumptions are shown on each result. |
| Risks | Rule library R01–R17 | Each risk names its rule, clauses, the reason for its severity, and its owner. There is no AI score. |
| Decisions | Human **[Human]** | Legal-flagged items (R02) need the Legal role. Rejections need a reason. Edits re-validate. Everything is audited. |

## What the Appendix B sample shows
- **Corrigendum No. 2** changes SCC 12.1 from 0.5% to 1% per week. **SCC 12.3 is left unchanged** (there is a test for this).
  - LD for 6 weeks: ₹6.00 Cr, compared with ₹3.00 Cr under the superseded wording.
  - The cap is now reached at week 10 instead of week 20.
  - These are illustrative figures on CP ₹100 Cr. They are not amounts payable.
- **SCC 12.3 × 26.1** is routed to Legal. The tool applies no cap to milestone LD and does not assert one.
- **SCC 12.3 part weeks:** the clause lacks "or part thereof". **No default is applied.** Both readings are shown until a reviewer records a choice (D25).
- **Annexure P-3** is missing, so the SCC 14.2 price variation cannot be calculated.
- **Corrigendum No. 1** was not found in the documents provided. The numbering suggests it may exist (not proof, D36); it is flagged for confirmation.
- **SCC 7.2:** the recovery method (A3, pro-rata) and the interest base are not stated in the clause. The interest base defaults to the outstanding balance (A10), with the full-advance reading shown alongside. Both are labelled on every output.
- **Key dates** (LOA 1 Jan 2027, planned):

  | Date | Value |
  |---|---|
  | PBG due | 22 Jan 2027 |
  | MC due | 1 Mar 2028 |
  | Completion | 1 Jul 2028 |
  | DLP end | 1 Sep 2029 |
  | PBG validity | 30 Nov 2029 |

## Phase 5 validation
See [`docs/phase5_testing_and_failure_analysis.md`](docs/phase5_testing_and_failure_analysis.md). In short:
- 356 test cases pass; 37 of the new ones failed on the pre-Phase-5 code.
- 11 bugs were found and fixed, including B11: a duplicated clause number made LD use the superseded rate.
- Calculations match hand-worked values.
- Live accuracy is unverified.
- Known limitation L1 at the end of Phase 5: grounding did not check a number's *role*, so a swapped rate and cap passed. Fixed in Phase 6A (below).

## Phase 6A: trustworthiness hardening
See [`docs/phase6a_trustworthiness_hardening.md`](docs/phase6a_trustworthiness_hardening.md).
- **Numbers (L1):** every financially significant number must sit next to its role's wording, with the right unit. On SCC 12.1 the amended 1% rate and the 10% cap are supported, and the rate cites Corrigendum No. 2. A swapped rate and cap is *contradicted*: approval is blocked and LD shows no figure.
- **Responsible party (L2):** the party must be named by the text ("the Contractor shall", "supplied by the Owner", "recovered from the Contractor"). A wrong named party is contradicted. Where the text names nobody, which is true for 13 of the 18 sample obligations, a reviewer must confirm the party with a reason before approval. The tool never guesses.
- **No override of a failed source check (D53, user decision).** A contradicted value is fixed only by editing it with supporting source evidence (clause, page, wording); validation then re-runs, and the item is approved normally only if it passes. Otherwise it stays blocked or is rejected and routed for further review. A reason never clears a contradicted value. Fields the validator could not decide (*unverified*, e.g. passive wording naming no party) are confirmed by a Contracts Manager or Legal reviewer with a reason. Every confirmation and edit is audited, tied to the value, and shown in the export.
- Live model accuracy: Groq measured once (openai/gpt-oss-120b, one run, temperature 0, 19 gold obligations; indicative only): obligations found 12/19, extracted items matching gold 11/21, fields 45/76, numbers 16/22, responsible party 7/11 ([`docs/eval/groq.md`](docs/eval/groq.md)). In that run the model misread SCC 12.1 (LD tagged as a DLP clause, party Owner); the party check blocked it, so LD showed no figure. Gemini: **not measured** (no credentials). Keys go in a git-ignored `.env` (see `.env.example`); the test suite never reads it. Rate-limited (HTTP 429) Groq calls wait for the reset, and a run where any clause failed for provider reasons is reported as **INCOMPLETE**, not as accuracy (D54).
- The gold set awaits independent review: [`docs/gold_set_human_review.md`](docs/gold_set_human_review.md).

## Where it fails (and how it shows it)
In the app, open tab 1 and pick failure-case variants. Tab 6 lists "what this run could not do". The variants:
- A reworded corrigendum is left unparsed and not applied. A human can record the change. In live mode an AI draft is produced, but it is not applied until approved.
- A corrigendum aimed at the wrong clause gives "words not found". The original clause is kept and a critical R14 risk is raised.
- An undated corrigendum touching the same clause waits until a human confirms the order.
- An image-only page is reported. Its clauses are missing and the calculations say they cannot be calculated.
- Unrecognised numbering ("Clause 12(a)") raises a warning. The text is kept inside the previous clause.
- In demo mode, changed text gives "not available in demo mode".

## Repository
```
epc_engine/   models, ingest, segment, amend, extract, validate, risks, review, pipeline, store,
              llm/{base,prompts,demo,groq,gemini,factory}, rules/{common,dates,money}
app/          streamlit_app.py (6 screens)
data/sample/  appendix_b_source.json (verbatim text), generated PDFs, demo_extractions.json, variants/
scripts/      make_sample_pdfs.py, verify_gold.py, evaluate.py, test_matrix.py, gold_review_doc.py, check_llm_config.py
tests/        412 test cases / 190 functions (Phase 4 suites; test_p5_*: workflow, Appendix B, adversarial,
              hand-worked calculations, gold-set evaluation, review safety; test_p6a_grounding: L1/L2)
docs/         phase 1–5 and 6A documents, phase5/phase6a_test_results.md (generated), gold_set_human_review.md,
              eval/ reports, screenshots/
data/gold/    appendix_b_gold.json (gold set; human sign-off pending)
DECISIONS.md  decision log · ASSUMPTIONS.md  assumption register
deliverables/ supplementary decision rationale report (not the 4-page submission)
```

## Tools used
Built with Claude Code (Anthropic) as a coding and drafting assistant. The libraries are all free and open-source: PyMuPDF, pydantic, python-dateutil, pandas, requests, Streamlit, pytest and reportlab. There is no vector database and no agent framework.
