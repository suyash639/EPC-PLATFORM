# Phase 5: Testing, validation and failure analysis

**Status (2026-12-07):** complete, awaiting your review. Phase 6 has not started.

> **Update (Phase 6A, 2026-12-07):** limitations L1 (swapped numbers) and L2 (wrong party) below were fixed in Phase 6A; L3 (omissions) is partly addressed by risk rule R17. See `phase6a_trustworthiness_hardening.md`. This report is otherwise kept as the Phase 5 record.

**What this is:** a tested **assignment MVP**. It is not production software (see §12).

## 0. Summary

| | Result |
|---|---|
| Automated tests | **356 test cases from 152 test functions, all passing, 0 skipped** (3.3 s, no network). 81 of the functions are new in Phase 5. The case count is inflated by parametrisation (e.g. 120 day-values in one sweep, 20 random seeds), so the function count is the better measure of breadth. |
| Did the new tests find anything? | Yes. Run against the **pre-Phase-5 code**, 37 of the new test cases fail. 34 of those trace to real bugs; 3 failed only because a formula's wording changed. |
| Bugs found and fixed | **11 engine/UI bugs (B1–B11), 1 UX issue (U1), 1 documentation gap.** Two are serious: **B11** (a duplicated clause number made the LD calculation silently use the superseded 0.5% rate) and **B1** (a hallucinated rate still produced a ₹ "preview" figure). |
| Appendix B | All 14 clauses and Corrigendum No. 2 match the original assignment PDF **word for word** (machine-checked). All 11 clauses you named pass gold-set and behaviour checks. |
| Financial calculations | 27 hand-worked checks pass: LD, both SCC 12.3 readings, advance recovery and interest, retention, wastage, DLP and PBG dates. Each expected value was worked by hand and typed in as a literal. |
| AI accuracy | **Live model accuracy is unverified: no Groq or Gemini credentials were available.** No live numbers are reported. Demo-mode scores (100%) are **pipeline validation only**. A seeded-error run shows the evaluator detects all 5 injected errors, and that grounding alone catches only 3 of them. |
| Known limitations that remain | Most important: grounding checks that a number appears in the clause, not that it plays the right role. Swapping SCC 12.1's rate and cap passes every check and understates LD by ₹5 Cr (L1). Human review is the control. |

## 1. How the validation was done

Passing tests on their own prove little, so four independence measures were used:

1. **Hand-worked literals.** In `tests/test_p5_hand_calcs.py`, every expected ₹ and date value is worked out in a comment and typed in as a number. None is computed with engine code, so a shared bug cannot make both sides agree.
2. **Pre-fix check.** The new tests were run against the code as it stood before the Phase 5 fixes (`git stash` of the engine changes). **37 failed** on that code. Every failure traces to a bug listed in §8, except 3 that failed only because the SCC 12.3 formula text now shows both readings.
3. **Gold set written from the text.** `data/gold/appendix_b_gold.json` was written from the clause text, not from the demo fixture. It includes an item the fixture could have missed (the SCC 16.2 "shall account for all such material" duty). `scripts/verify_gold.py` checks every anchor and number against the clause text and against the **original assignment PDF**.
4. **Seeded errors.** A wrapper injects five known errors into the demo output. The evaluator is trusted for live runs only because it detects all five (§6).

Test files added in Phase 5:

| File | Covers |
|---|---|
| `tests/test_p5_workflow.py` | §1 workflow, stage by stage, from uploaded PDF bytes |
| `tests/test_p5_appendix_b.py` | §2 clause-by-clause against gold set, source and original PDF |
| `tests/test_p5_adversarial.py` | §3 all 13 failure scenarios + pinned known limitations |
| `tests/test_p5_hand_calcs.py` | §4 hand-worked financial checks |
| `tests/test_p5_gold_eval.py` | §5 evaluator: demo, seeded errors, live "not run" |
| `tests/test_p5_review_safety.py` | §6 review and safety; D33–D35 safeguards; UI rounding control |

The full test-by-test matrix is generated from pytest's JUnit output: **[`docs/phase5_test_results.md`](phase5_test_results.md)** (`python scripts/test_matrix.py`).

## 2. End-to-end workflow (brief §1)

`test_p5_workflow.py` drives the whole chain from PDF **bytes** (as the app's uploader passes them). Each stage has its own assertions, so a failure names the stage that broke.

| Stage | Verified |
|---|---|
| PDF upload → text extraction | 3 + 1 pages read; every page has a text layer; running header and footer stripped |
| Clause segmentation | 14 clause ids in order; each body ends with the verbatim source text; no warnings |
| Amendment application | One amendment, to SCC 12.1 only; v1 kept; SCC 12.3 untouched; "possible missing corrigendum" warning raised |
| Obligation extraction | 14/14 clauses `ok`; 18 obligations, all drafts tagged [AI] |
| Validation | All quotes found, numbers grounded, pages located by code; none blocked |
| Risk identification | R01, R02, R03, R04, R13 present |
| Before approval | LD is `preview`; **export is empty** |
| Human approval | 17 approved by a Contracts Manager; the Legal-flagged item is sent to Legal and approved by Legal |
| Calculations | LD = ₹6.00 Cr, now `approved`; all key dates `approved` |
| Export | 18 rows in JSON and CSV, with amendment source, approver and role; 18 audit events |

The same flow also runs through the real Streamlit UI (AppTest) and was checked by hand in a browser (§10).

## 3. Appendix B validation (brief §2)

**Against the original.** `scripts/verify_gold.py --original <assignment PDF>` confirms that every clause heading and body, and the full Corrigendum No. 2 sentence, appear verbatim in the original assignment PDF. Result: **15/15 match**. The test `test_sample_text_is_verbatim_from_original_assignment` re-runs this whenever the PDF is on the machine. It ran (not skipped) here; on a clean checkout without the PDF it skips, because the original is not in the repo (D29).

**Clause by clause.** Each clause is matched to its gold item(s), and every scored field must be correct. The quote must be verbatim and the page right. Only SCC 12.1 may have a second version.

| Clause | Gold checks (fields) | Behaviour verified | Result |
|---|---|---|---|
| SCC 4.1 | 21 days from LOA; 10% CP; 90 days after DLP end | PBG due 22 Jan 2027; validity 30 Nov 2029 (planned) | Pass |
| SCC 7.2 | max 10%, 10% simple p.a., band 10–80%, BG security; **recovery method `not_stated`** | NOT_STATED flag; A3 and A10 shown on the schedule | Pass |
| SCC 9.1 | 30 days from certification (Owner); 5% retention released after DLP | Payment due across 29 Feb 2028; retention 5% | Pass |
| SCC 12.1 | **1%** (amended), cap 10%, part week counts | v2 cites Corrigendum No. 2; 7 days gives ₹1.00 Cr | Pass |
| SCC 12.3 | 14-month MC; 0.5%/week; rounding `not_stated`; **no cap invented**; in addition to + disapplies 12.1 | Reviewer choice required; Legal-flagged | Pass |
| SCC 14.1 / 14.2 | firm price; PV for plates via Annexure P-3, overrides 14.1 | MISSING_REFERENCE; R04 and R05 | Pass |
| SCC 16.2 | 8", 2.5%, 1.5× issue rate; "account for all such material" quoted | ₹45,000 on the worked example | Pass |
| SCC 18.1 | 14 days, in writing, to the EIC, "deemed waived" | Deadline 8 Jan 2028; requirement and consequence shown separately | Pass |
| SCC 22.1 | 12 m from FA / 18 m from MC, later of | DLP end 1 Sep 2029 (planned) | Pass |
| SCC 26.1 | 100% cap; fraud and wilful misconduct excluded; no consequential loss | **Not applied to milestone LD**; R02 routed to Legal | Pass |

## 4. Adversarial and failure testing (brief §3)

Standard asserted throughout: **fail visibly, change nothing silently, never invent data.**

| # | Scenario | Input | Observed behaviour | Bug found |
|---|---|---|---|---|
| 1 | Scanned / image-only PDF | Variant with page 2 as an image; a fully scanned PDF; a corrupt file | "Page 2 has no text layer… not read". Clauses on that page are absent; Corrigendum No. 2 fails "not found" with a critical R14; LD "cannot calculate". A fully scanned PDF gives 0 clauses, an empty export and all dates missing. A corrupt file is rejected with a clear message. | — |
| 2 | Missing Corrigendum No. 1 | Sample (only No. 2) | R13 "**Possible** missing corrigendum… not proof"; no R13 when numbering starts at 1 | Wording fixed (D36) |
| 3 | Conflicting amendments | Two same-date corrigenda changing overlapping words in 12.1; undated No. 3 on 12.1 | Neither applied (`conflict` / `order_unresolved`); 12.1 stays v1; R14 raised | — |
| 4 | Ambiguous clause numbering | "Clause 12(a)"; **the same "SCC 12.1" in two documents** | 12(a): warning, text kept. Duplicate: **was a silent wrong answer (B11)**; now the amendment fails as ambiguous, the obligations are blocked with unique ids, LD is `blocked`, and critical R15 is raised | **B11** |
| 5 | Missing Annexure P-3 | Sample | MISSING_REFERENCE on 14.2 (reviewable, not blocked); R04 | — |
| 6 | Unclear triggering dates | Completion trigger changed to "site handover"; a DLP option with an undatable event | **Was silently dated from LOA (B10)** and **DLP was "later of" one option (B9)**; both now "cannot calculate" with the reason. Planned dates are labelled A16. | **B9, B10** |
| 7 | Invalid financial parameters | rate "1%", "one percent", None, True, −1, 150; inverted recovery band; hallucinated 5%; negative or inconsistent user inputs; CP ≤ 0 | **Non-numeric rate crashed the risk engine (B2); invalid evidence still produced a ₹10 Cr preview (B1); negative inputs gave negative ₹ (B3, B6); CP ≤ 0 accepted (B4).** Now: INVALID_PARAMETER blocks approval; the calculation is `blocked` (no figure); bad inputs give `invalid_input`; CP must be > 0 | **B1–B4, B6** |
| 8 | Unreadable clauses | Garbled text in demo mode; live model answers prose twice | Demo: "not available in demo mode", nothing invented. Live: `failed` after one repair retry, "no demo fallback" | — |
| 9 | Unsupported amendment wording | Reworded No. 3; No. 3 aimed at wrong words | `unparsed` / `failed_not_found`; clause unchanged; R14. A manual record keeps full provenance (D38) | **B8** (manual record could cite a non-existent corrigendum) |
| 10 | Missing API credentials | Groq without key; Gemini without model; blank key; app started in Groq mode | `ConfigError` "will NOT fall back"; the app shows the error and builds nothing | — |
| 11 | Live provider timeout / invalid response | Timeout ×3; malformed Groq and Gemini shapes; safety block; schema violation; one clause timing out in a full run | 3 attempts, then `failed`. Only the failing clause is affected; 13/14 others ok; its calculation shows "missing", **no demo data** | — |
| 12 | Reviewer permission violations | 14 violation cases (+ amendment decisions) | All refused, with **nothing changed and nothing logged**. **8 of them were allowed before Phase 5 (B5)** | **B5** |
| 13 | Export of unapproved obligations | Approved, edited-after-approval, rejected, needs-legal; a clause changed after approval | Only the still-approved item is exported; a stale approval on a changed clause is not | — |

**Not exercised (no credentials):** a real Groq or Gemini timeout, rate limit or malformed response. These are covered with mocked HTTP only.

## 5. Financial calculation verification (brief §4)

All values below are illustrative exposure on CP ₹100 Cr, LOA 1 Jan 2027. They are **not amounts payable**. Each is checked by a test against a hand-worked literal.

**SCC 12.1, as amended: 1% per week or part, cap 10%**

| Days late | Weeks (part counts) | Hand result | Engine |
|---|---|---|---|
| 1 / 7 / 8 | 1 / 1 / 2 | ₹1.00 / 1.00 / 2.00 Cr | ✓ |
| 42 | 6 | ₹6.00 Cr (₹3.00 Cr under superseded 0.5%) | ✓ |
| 63 / 64 / 70 / 71 / 365 | 9 / 10 / 10 / 11 / 53 | ₹9.00 / 10.00 / 10.00 / 10.00 (capped) / 10.00 Cr | ✓ |
| Cap reached | | 10 weeks (was 20) | ✓ |
| CP ₹250 Cr, 10 days | 2 | ₹5.00 Cr | ✓ |

**SCC 12.3: 0.5% per week; rounding not stated; no cap applied**

| Days | Reading A: completed weeks | Reading B: part week counts | Engine |
|---|---|---|---|
| 6 | ₹0.00 Cr | ₹0.50 Cr | Reviewer must choose ✓ |
| 52 | ₹3.50 Cr | ₹4.00 Cr | Reviewer must choose ✓ |
| 60 | ₹4.00 Cr | ₹4.50 Cr | Reviewer must choose ✓ |
| 0 / 56 / 210 | ₹0.00 / 4.00 / 15.00 Cr | same | One figure (both equal) ✓; 210 days is above 12.1's 10% and **not capped** (Legal) |

The D37 safeguard is checked exhaustively for 0–119 days: a single figure appears **if and only if** the two computed amounts are equal. A test-only 2% cap shows the "both readings reach the cap" case.

**SCC 7.2: mobilisation advance.** ₹10 Cr; band ₹10–80 Cr billed; recovery 10/70 of in-band billing; 10% simple; actual/365; interest on the outstanding balance (A10).

| Bill | Date | Gross | In band | Recovery | Days | Interest (outstanding) |
|---|---|---|---|---|---|---|
| 1 | 1 Jul 2027 | 10 | 0 | 0 | 181 | 0.495890 |
| 2 | 1 Jan 2028 | 20 | 20 | 2.857143 | 184 | 0.504110 |
| 3 | 1 Jul 2028 | 50 | 50 | 7.142857 | 182 | 0.356164 |
| Total | | | | **10.000000** | | **1.356164** (full-advance reading: 1.498630) |

Also checked:
- A 5% advance recovered in full in a single 100 Cr bill.
- A request for 15% is capped at the clause's "up to 10%".

**Other calculations**

| Item | Hand result | Engine |
|---|---|---|
| Retention, 5% of bills 10 / 20 / 50 | 0.5 / 1.0 / 2.5; cumulative 4.0 | ✓ |
| Wastage 1000 issued, 960 accounted, ₹2000/m | (40 − 25) × 1.5 × 2000 = **₹45,000** | ✓ |
| Wastage at the allowance (975) / none wasted | ₹0 / ₹0 | ✓ |
| Wastage 2000 issued, 1900 accounted, ₹1000/m | 50 × 1.5 × 1000 = ₹75,000 | ✓ |
| DLP (planned) | later of 1 Jul 2029, 1 Sep 2029 = **1 Sep 2029** | ✓ |
| PBG validity (planned) | 1 Sep 2029 + 90 d = **30 Nov 2029** | ✓ |
| DLP (actual MC 15 May 2028, FA 20 Dec 2028) | later of 15 Nov 2029, 20 Dec 2029 = **20 Dec 2029** | ✓ |
| PBG validity (actual) | + 90 d = **20 Mar 2030** | ✓ |
| Claim notice (event 25 Dec 2027) | 8 Jan 2028 | ✓ |
| Payment due (certified 20 Feb 2028) | 21 Mar 2028 (leap year) | ✓ |

## 6. AI accuracy evaluation (brief §5)

**Gold set** (`data/gold/appendix_b_gold.json`):
- 14 clauses, 19 obligations, 76 scored fields (22 numeric), 1 amendment, 8 expected review issues.
- Machine-verified against the clause text and the original PDF.
- **Human sign-off is pending.** It was written by Claude from the clause text. You (or a contracts reviewer) should confirm it before any number from it is quoted as accuracy.

Results from `python scripts/evaluate.py --provider <mode>`; reports are in `docs/eval/`:

| Metric | Demo: pipeline validation | Seeded errors: evaluator self-check | **Live: Groq / Gemini** |
|---|---|---|---|
| Clause extraction (id + page + verbatim) | 14/14 | 14/14 | **NOT RUN** |
| Obligation recall | 19/19 | 18/19 | **NOT RUN** |
| Obligation precision | 18/18 | 17/17 | **NOT RUN** |
| Field accuracy | 76/76 | 67/76 | **NOT RUN** |
| Numerical accuracy | 22/22 | 20/22 | **NOT RUN** |
| Unsupported statement rate | 0/18 | 3/17 (17.6%) | **NOT RUN** |
| Amendment identification (recall / precision) | 1/1 · 1/1 | 1/1 · 1/1 | **NOT RUN** |
| Review issues detected | 8/8 | 7/8 | **NOT RUN** |

**How to read this**
- **Demo = 100% is expected and is not an accuracy claim.** The fixture and the gold set share an author and a source text. What it shows: segmentation, amendment, grounding and matching carry correct data end to end, and the fixture does not contradict the gold set.
- **Clause extraction and amendment identification are deterministic** (regex and exact-match code). Their scores would be the same in live mode, because no model is involved in those steps.
- **Seeded errors.** All five injected errors are detected by the evaluator:
  - **stale rate:** 0.5 for 1;
  - **invented cap:** a cap added to 12.3;
  - **omission:** 18.1 dropped;
  - **paraphrased quote:** 26.1 quote reworded;
  - **wrong party:** 9.1 payer swapped.

  The in-app validators catch only **3 of the 5**: the stale rate, the invented cap and the paraphrase, via grounding. The **wrong party** and the **omission** pass validation; only a human reviewer or the gold set catches them. This is the strongest argument in the project for keeping review mandatory.
- **Live:** `scripts/evaluate.py --provider groq|gemini` exits with code 2 and writes "NOT RUN… live model accuracy is **unverified**. No numbers are reported and no demo data was substituted." To run it: set `GROQ_API_KEY` + `GROQ_MODEL` (or the Gemini pair) and re-run. A single run on 14 fictional clauses would still be indicative only.

## 7. Human review and safety (brief §6)

| Guarantee | How verified | Result |
|---|---|---|
| Unapproved obligations never enter the export | 20 random mixes of approve / reject / legal / edit: the exported set equals the approved set every time; plus explicit tests for every non-approved state and for stale approvals after a clause changes | Pass |
| Legal-sensitive items need the Legal role | Contracts Manager and Finance cannot approve; the Contracts Manager **cannot reject** (fixed, B5) and can only send to Legal; the R02 risk can only be acknowledged by Legal (fixed, B5) | Pass |
| Every change creates an audit event | approve, edit (one event per field, before/after, comment), reject, send_to_legal, set/clear interpretation, acknowledge_risk, all amendment decisions; the audit survives save/load | Pass |
| Invalid evidence blocks approval | Each blocking flag (UNGROUNDED_QUOTE, UNGROUNDED_NUMBER, MISSING_PARAMETER, UNKNOWN_PARAMETER, INVALID_PARAMETER, DUPLICATE_CLAUSE_ID) blocks both roles; fixing it re-validates and unblocks | Pass |
| Calculations on drafts remain previews | 9 calculations: `preview` until **every** source obligation is approved; partial approval stays `preview`; an edit returns it to `preview`. **Blocked sources now give no figure at all** (fixed, B1) | Pass |
| D36: missing corrigendum is a possibility | Title, rationale and warning say "possible" / "may" / "not proof" | Pass |
| D37: single figure only when genuinely equal | Exhaustive 0–119 days; cap case | Pass |
| D38: manual amendment provenance | Document id and page, before/after, sentence, reviewer, role, timestamp, audit event with before/after/source/comment; survives save/load and rebuild; shown in UI and export; must cite a real corrigendum | Pass |

## 8. Bugs found and fixed

| Id | Severity | What was wrong (pre-fix behaviour, reproduced) | Fix | Test |
|---|---|---|---|---|
| **B11** | **Critical** | Same "SCC 12.1" in two documents: Corrigendum No. 2 was applied to one copy, while **LD was computed from the other, unamended copy at 0.5%**. Both copies' obligations had the same id, `OBL-SCC12.1-01`. Only a warning was shown. | Amendment → `failed_ambiguous`; obligations blocked (DUPLICATE_CLAUSE_ID) with unique ids; new critical risk R15 (D40) | `test_duplicate_clause_number_blocks_and_never_guesses` |
| **B1** | High | An obligation with an ungrounded (hallucinated) 5% rate was blocked from approval, but the calculator still showed **₹10.00 Cr "preview"** | New `blocked` state: no figure from failed evidence (D41) | `test_hallucinated_number_gives_no_preview_figure` |
| **B2** | High | A non-numeric parameter ("1%") **crashed the risk engine** (ValueError) during an edit, which would crash the app. Negative or >100% values passed validation. | INVALID_PARAMETER blocking flag; risk arithmetic accepts only real positive numbers | `test_invalid_ld_rate_blocks_and_never_crashes[...]` |
| **B5** | High | Eight review actions allowed: Finance or a blank name could reject and edit; Finance could clear an interpretation or acknowledge a risk; a blank name could send to Legal; **a Contracts Manager could reject the Legal-only item and acknowledge the Legal-only risk**. This contradicts the approved design. | Name required everywhere; role checks per the design (D42) | `test_permission_violation_refused_and_not_audited[...]` |
| B9 | Medium | DLP "whichever ends later" was computed from **one** option when the other's event could not be dated, which can understate the DLP and the PBG validity | Not computed unless every option is dated (D43) | `test_dlp_option_with_undatable_event_is_not_half_computed` |
| B10 | Medium | A deadline whose trigger was not the LOA (e.g. "site handover") was **silently dated from the LOA** | Trigger must name the LOA or certification (D43, A19) | `test_trigger_event_other_than_loa_is_not_dated_from_loa` |
| B3 | Medium | Negative days late gave **negative LD** (₹−1.00 Cr) | `invalid_input` | `test_invalid_user_inputs_give_no_figure[0]` |
| B6 | Medium | Negative bills or issue rate gave negative retention or wastage; "accounted for" exceeding "issued" silently gave ₹0 | `invalid_input` with the reason | `test_invalid_user_inputs_give_no_figure[1–4]` |
| B8 | Medium | A manual amendment could cite a label that is not a corrigendum, losing its document reference (doc "", page 0); the reviewer and time were only in free text | Must cite a real corrigendum; structured `recorded_by/role/at`; audit before/after; in UI and export (D38) | `test_d35_*` |
| B4 | Low | The engine accepted Contract Price ≤ 0 (the UI already enforced ≥ 1) | `Inputs.contract_price_cr > 0` | `test_contract_price_must_be_positive` |
| B7 | Low | The UI "Send to Legal" and "Acknowledge" buttons had no error handling, so a refused action would crash the page | Wrapped; the error is shown | Manual browser check (screenshot 08) |
| U1 | Medium (UX) | The SCC 12.3 rounding radio **pre-selected** "count any part week". Nothing was applied without a click, but it nudged the reviewer, against D25 | No pre-selection; the button is disabled until a choice is made | `test_ui_rounding_choice_has_no_preselected_answer` |
| Doc | Low | Assumption A18 (wastage base) was used in code but missing from ASSUMPTIONS.md | Added; A19 and A20 added | — |

After the fixes, the full suite was re-run: **356 passed, 0 failed.**

## 9. Test-results matrix

Generated, not typed: [`docs/phase5_test_results.md`](phase5_test_results.md).

| Area | Cases | Passed |
|---|---|---|
| §1 End-to-end workflow | 4 | 4 |
| §2 Appendix B clause validation | 23 | 23 |
| §3 Adversarial and failure cases (+ 2 pinned limitations) | 61 | 61 |
| §4 Financial calculations (hand-worked) | 27 | 27 |
| §5 Gold-set evaluation | 4 | 4 |
| §6 Human review and safety, D33–D35 safeguards, UI rounding | 163 | 163 |
| Phase 4 suites (ingest, amend, validate, rules, review, providers, risks, e2e, UI) | 74 | 74 |
| **Total** | **356** | **356** |

## 10. Screenshots (real, from the running app, 2026-12-07)

Taken in Chrome against `streamlit run app/streamlit_app.py` (demo mode, after all fixes). The server log showed no errors.

| File | Shows |
|---|---|
| ![](screenshots/01_documents.png) `01_documents.png` | Sample loaded: 2 documents, 14/14 clauses, 18 obligations; "**Possible** missing corrigendum… not proof" warning |
| ![](screenshots/02_clauses_amendments.png) `02_clauses_amendments.png` | Corrigendum order table; AMD-C2-01 applied to SCC 12.1 only, v1 kept |
| ![](screenshots/03_register_legal_gate.png) `03_register_legal_gate.png` | OBL-SCC12.3-02: highlighted verbatim quote, checks, parameters, NOT_STATED flag, R02 requires Legal |
| ![](screenshots/04_register_approve_disabled.png) `04_register_approve_disabled.png` | Rounding choice with **nothing pre-selected** (U1 fix); Approve disabled for a Contracts Manager |
| ![](screenshots/05_dates_and_ld.png) `05_dates_and_ld.png` | Key dates (PREVIEW); LD ₹6.00 Cr; SCC 12.3 "Reviewer must choose: ₹3.50 Cr – ₹4.00 Cr" |
| ![](screenshots/06_advance_interest.png) `06_advance_interest.png` | Advance schedule; A3 assumption shown as a warning |
| ![](screenshots/08_permission_refused.png) `08_permission_refused.png` | Contracts Manager tries to acknowledge R02: refused, "Legal only" (B5 fix) |
| ![](screenshots/09_audit_export.png) `09_audit_export.png` | "What this run could not do"; export "0 of 18 approved" before review |
| ![](screenshots/10_failure_image_only_page.png) `10_failure_image_only_page.png` | Image-only page 2: "no text layer… NOT read"; 10/10 readable clauses only |
| ![](screenshots/11_failure_amendment_not_applied.png) `11_failure_amendment_not_applied.png` | Corrigendum No. 2 `failed_not_found` because SCC 12.1 was on the unreadable page; "Nothing was changed" |

## 11. Known limitations (open)

| Id | Limitation | Consequence | Mitigation today |
|---|---|---|---|
| **L1** | Grounding checks that a number **appears** in the clause, not that it plays the **right role**. Swapping 12.1's rate (1) and cap (10) passes and gives ₹1.00 Cr instead of ₹6.00 Cr. | Understated exposure if the reviewer misses it | Human review; gold set in live evaluation; pinned test |
| **L2** | Obligated party and obligation type are not validated against the text | A wrong party passes (seeded error G06) | Human review; the reviewer checklist |
| L3 | An omitted obligation is invisible to validation (nothing to validate) | Missed duty | Gold-set recall in evaluation; the reviewer reads the clause beside the quote |
| L4 | **Live model accuracy unmeasured**; providers tested with mocked HTTP only | No accuracy claim possible | Reported as "NOT RUN" |
| L5 | Gold set is small (14 clauses), fictional, and shares an author with the demo fixture; human sign-off pending | Live scores on it would be indicative only | Labelled in every report |
| L6 | No OCR; image pages are reported, not read | Scanned tenders unsupported | Visible warning; cascading "missing" |
| L7 | Headings: `SCC/GCC n.n Title.` and `Corrigendum No. n` only. Corrigendum wording: "the words … are replaced by …" and "… is deleted" only | Other formats need a human or a live AI draft | Warnings; unparsed is never applied; manual record |
| L8 | Key dates and calculations find obligations by category and keywords; trigger keywords (A19) | A differently phrased live extraction shows "cannot calculate" (not wrong) | Visible "missing" |
| L9 | No authentication: identity and role are self-declared (A14); single-user session; JSON files | Not an audit trail anyone could rely on legally | Stated in UI and README |
| L10 | Calendar days only; no business days or holidays; no tax, GST or withholding; interest actual/365 | Real payment and interest dates can differ | Assumptions shown on every result |
| L11 | Rule library R01–R15 was built around Appendix B patterns | Other contracts will need new rules | Rules are data-driven and individually tested |
| L12 | Tested on a 3-page sample; no load or performance testing | Behaviour on 300-page tenders unknown | — |

## 12. Assignment MVP vs production software

This is a **tested assignment MVP**. What that means:

- **True:** the document-to-obligation workflow works on the fictional sample. Failures are visible and change nothing silently. Calculations match hand-worked values. Review is role-gated and audited. 356 automated tests pass.
- **Not true (not claimed):**
  - It has not been validated on real tenders.
  - It has no measured model accuracy.
  - It has no authentication, persistence or concurrency suitable for real use.
  - It has no OCR, and no security review, load testing or legal sign-off on its outputs.
  - ₹ figures are illustrative exposure, not amounts payable.

Before any production pilot, P0 in §13 is required.

## 13. Prioritised improvement backlog

| Priority | Item | Why | Effort (rough, unvalidated) |
|---|---|---|---|
| **P0** | Run live Groq/Gemini evaluation on the gold set after a human signs it off; repeat 3 runs; report variance | Only way to make any accuracy statement (L4, L5) | Small, once keys exist |
| **P0** | **Role-binding checks** for key numbers: e.g. `rate_pct` must sit next to "per week" / "for each week", and `cap_pct` next to "maximum" / "ceiling"; party checked against the sentence subject | Closes L1 and L2, the most dangerous silent errors found | Medium |
| **P0** | Real identity (SSO), a persistent append-only audit store, multi-user locking | Makes approvals meaningful (L9) | Medium–large |
| P1 | Expand the gold set to ≥ 3 anonymised real-format contracts (with GCC, annexures, 5+ corrigenda), built by a contracts professional | Representative accuracy; catches L7 and L11 gaps | Medium |
| P1 | OCR path (e.g. Tesseract) with confidence scores; low-confidence text never auto-extracted | Scanned tenders are common (L6) | Medium |
| P1 | More corrigendum patterns ("shall be read as", tables of changes, clause substitutions); measure the live AI-draft path | L7 | Medium |
| P2 | Business-day and holiday calendars; tax and withholding treatment, configured per contract | L10 | Small–medium |
| P2 | Coverage measurement (pytest-cov) and property-based tests on the date and money rules | Broader assurance | Small |
| P3 | UI: show only the first 6 rows in long tables; keyboard flow for reviewers; a downloadable evidence pack per obligation | Review speed | Small |

## 14. Recommendations for the final submission (Phase 6)

1. **Lead with the honest result:**
   - It works on the sample; it fails visibly on the 13 failure scenarios.
   - Phase 5 testing found 11 bugs, including a critical one (B11), and fixed them.
   - Live accuracy is not yet measured.

   Evaluators reward this more than a clean "all tests pass".
2. **Use B11 and L1 as the two concrete stories.**
   - B11 shows why amendment handling must be deterministic and block on doubt.
   - L1 and the seeded-error result (validators catch 3 of 5 errors) show why human review stays in the loop.
3. **Quote only verified numbers:**
   - ₹6.00 Cr vs ₹3.00 Cr (LD at 42 days);
   - cap reached at week 10 vs week 20;
   - ₹3.50 Cr vs ₹4.00 Cr (SCC 12.3, 52 days);
   - advance interest ₹1.36 Cr vs ₹1.50 Cr on the 3-bill example.

   Each must say "illustrative exposure on CP ₹100 Cr".
4. **State plainly:** demo mode is not model output; the live providers are untested against real APIs; the gold set awaits human sign-off.
5. If you can provide a Groq or Gemini key before Phase 6, run `scripts/evaluate.py` once so the submission can report a real (labelled, small-sample) live result. Otherwise, keep "unverified".
6. Keep the 4-page limit. Put this report, the matrix and the screenshots in the repo, linked from the submission.

## 15. Needs your decision

- **D40–D44** (pending in DECISIONS.md):
  - D40: risk rule R15 for duplicate clause numbers.
  - D41: INVALID_PARAMETER and the `blocked` / `invalid_input` calculation states.
  - D42: tightened review permissions.
  - D43: trigger-event and DLP rules.
  - D44: the gold-set approach.
- **Gold-set sign-off:** please confirm, or have someone confirm, `data/gold/appendix_b_gold.json` before its numbers are cited.
- **Live evaluation:** provide API credentials if you want a live result in the submission.
- **Phase 5 approval** before Phase 6 starts.
