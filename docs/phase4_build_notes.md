# Phase 4 — Build notes: what was built, how it maps to the design, what is verified

> **Updated by Phase 5:** testing found and fixed 11 bugs (B1–B11). R13 is now worded as a *possibility* (D36), SCC 12.3 shows one figure only when both computed readings are equal (D37), and manual amendments keep full provenance (D38). R15 and the `blocked` / `invalid_input` calculation states were added (pending D40–D41). See `phase5_testing_and_failure_analysis.md`. The figures below are as of Phase 4.

Status as of 2026-12-07:
- The MVP is implemented and runs locally.
- 74 automated tests pass: `pytest`, 1.6 s, no network.
- The Streamlit UI was opened in a browser on the sample, and its tabs rendered without errors.
- The live LLM providers are tested only against mocked HTTP. **They have not been run against real Groq or Gemini APIs.**

## 1. Built vs. design (MoSCoW)

| Priority | Capability | Status |
|---|---|---|
| Must | PDF ingest + deterministic segmentation with pages | Built and tested. Recognises 14 SCC clauses with the correct pages and verbatim text, plus Corrigendum No. 2 |
| Must | Demo provider (hash-keyed, no fabrication) | Built and tested |
| Must | Schema validation + grounding checks | Built and tested. Covers quote, numbers, references, and missing or unknown parameters |
| Must | Corrigendum application (Corr. 2 → SCC 12.1 only) | Built and tested. Includes the ordering rules (D26), conflict and not-found handling, and human order confirmation |
| Must | Dates, LD, retention, advance (+ interest) calculations | Built and tested |
| Must | Review / approve / reject / legal routing / edit + audit | Built and tested |
| Must | Streamlit UI (6 screens) | Built. Smoke-tested with Streamlit AppTest (load, legal gate, approval) and inspected in a browser |
| Must | pytest suite on Appendix B | 74 tests |
| Should | Risk rule library + prioritisation | Built: R01–R12 as designed, plus R13 and R14 (D33, pending) |
| Should | Export of approved register (JSON/CSV) | Built and tested |
| Should | Wastage calculator, variation band | Built and tested |
| Should | Live Groq + Gemini providers | Built **after** the Musts (D30). Tested with mocked HTTP only: request shape, parsing, retry on 429/5xx, no retry on 401, one repair retry, no demo fallback |
| Could | Gold-set evaluation script for live mode | **Not built.** No accuracy claims are made |
| Could | Clause v1/v2 diff view | Built (word-level diff in tab 2) |

## 2. How the approved safeguards are implemented

| Safeguard | Implementation | Test |
|---|---|---|
| D25: SCC 12.3 rounding is reviewer-configurable, with no automatic interpretation | `part_period_rounding: "not_stated"`. `money.ld()` returns `needs_reviewer_choice` with both readings and no single figure. `review.set_interpretation()` records the choice; only a Contracts Manager or Legal may set it, and it is audited. A clause that states its rounding (12.1) cannot be overridden this way | `test_milestone_ld_needs_reviewer_choice…`, `test_interpretation_only_for_unstated_params…` |
| D26: ordering uses references, then dates, then numbering | `amend.pair_order()` applies three tiers: explicit "supersedes Corrigendum No. n", then effective or issue dates (relative dates compare when they share an anchor, or are resolved with an entered bid due date), then numbering labelled A12. If amendments to the same clause can be ordered only by numbering, they get `order_unresolved` and are not applied until a human confirms the order | `test_order_uses_dates_not_numbering`, `…explicit_reference_first`, `…relative_dates…`, `…same_clause_ordered_only_by_numbering…`, e2e undated variant |
| D27: precedence rules labelled as assumptions unless the contract supports them | `amend.precedence_rules()` gives each rule a basis of `contract` or `assumption`. A clause mentioning precedence is shown as contract-based, for a human to read; it is not interpreted | `test_precedence_rules_labelled_as_assumptions`, `…contract_basis` |
| D28: advance interest shows the outstanding-balance assumption | The schedule shows the outstanding balance before and after each bill, days in period, interest on the outstanding balance (A10), and interest on the full advance (the alternative reading). A3, A10 and A15 appear as warnings | `test_advance_recovery_pro_rata_and_interest_basis_exposed`, `test_advance_interest_on_outstanding_balance_by_hand` |
| D29: two fictional sample PDFs; original not published | `scripts/make_sample_pdfs.py` builds them from `appendix_b_source.json`, with a "FICTIONAL SAMPLE" banner. Five failure variants are also built | `test_fourteen_scc_clauses_with_pages_and_verbatim_text` |
| D30: Musts before live integrations | Build order followed | — |
| D31: no silent fallback | `factory.get_provider()` raises `ConfigError` when a live provider is requested but not configured. A live error gives `status="failed"` with "no demo fallback". The demo provider is never called from live code | `test_factory_defaults_to_demo_and_never_falls_back`, `test_live_failure_marks_clause_failed_not_demo` |

## 3. Additions made during the build (logged as pending: D33–D35)
- **R13:** gap in corrigendum numbering. Appendix B has only "Corrigendum No. 2", so No. 1 may exist.
- **R14:** amendment not applied (failed, unparsed, conflict or order unresolved). Critical.
- **A15–A18:** advance disbursement date and amount; planned dates when actual dates are missing; Contract Price meaning original CP; wastage measured against quantity issued. See `ASSUMPTIONS.md`.
- **D34:** whole-week delays under SCC 12.3 show a single figure, because both readings agree.
- **D35:** a human can record an amendment manually, so a reworded corrigendum can be handled in demo mode.

## 4. Verified results on the sample (from code, not hand-typed)
These are illustrative, on CP ₹100 Cr and LOA 1 Jan 2027.
- **Amendments:** 1, `AMD-C2-01`, applied to SCC 12.1. SCC 12.1 now has v1 and v2; all other clauses have v1 only.
- **Obligations:** 18 drafts. All have their quote found and numbers grounded, and none is blocked. Two flags fire: MISSING_REFERENCE (Annexure P-3) and NOT_STATED (7.2 recovery method; 12.3 rounding).
- **Risks:** 14.
  - Critical: R02, R03.
  - High: R01, R04, R08, R09, R10, R13.
  - Medium: R05, R06 ×3, R07, R11.
- **Key dates:**

  | Date | Value |
  |---|---|
  | PBG due | 2027-01-22 |
  | MC due | 2028-03-01 |
  | Completion | 2028-07-01 |
  | DLP end (planned) | 2029-09-01 |
  | PBG validity (planned) | 2029-11-30 |

- **LD, completion:**
  - 42 days late gives ₹6.00 Cr, against ₹3.00 Cr under the superseded wording.
  - The cap is reached after 10 weeks (it was 20).
  - 84 days late gives ₹10.00 Cr (capped).
- **LD, milestone:**
  - 52 days late: reviewer must choose between ₹3.50 Cr and ₹4.00 Cr.
  - 56 days late: ₹4.00 Cr.
  - 210 days late: ₹15.00 Cr, with no cap applied and the case routed to Legal.
- **Advance**, with 18 equal monthly bills:
  - Recovery totals ₹10.00 Cr, at 14.3% of each rupee billed inside the 10–80% band.
  - Interest totals ₹0.715 Cr on the outstanding balance (A10), against ₹1.249 Cr on the full advance.

## 5. Known limitations (to be demonstrated in Phase 5)
- OCR is out of scope: image-only pages are reported, not read.
- Heading detection covers only the `SCC/GCC n.n Title.` and `Corrigendum No. n` formats.
- The corrigendum parser handles "In SCC x, the words "A" are replaced by "B"" and "SCC x is deleted" only.
- Key-date and LD lookups find obligations by category and wording (e.g. "mechanical completion"). A live model that phrases things differently could leave a calculation "missing". It would show as missing, not as wrong.
- Reviewer identity is not authenticated (A14). State is held in the session, with JSON save and load.
- Live-mode accuracy has not been measured. The gold-set evaluation is not built.
