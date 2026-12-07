# Phase 6A: Trustworthiness hardening (L1 numeric roles, L2 responsible party)

**Status (2026-12-07):** implemented and tested. Awaiting your review. No new product capability has been started.

This is still a **tested assignment MVP, not production software**. Section 9 lists what remains open.

## 0. Summary

| Question | Answer, with evidence |
|---|---|
| Can a swapped SCC 12.1 rate and cap still produce a figure? | **No.** Both fields are `contradicted`, approval is blocked, and LD shows "—" (`blocked`). On the Phase 5 code the same edit passed every check and showed ₹1.00 Cr; this was re-run on commit 7bdb8a0 in a scratch checkout, and both known-limitation tests passed there. The browser check is in screenshots 14 and 15. |
| Does the correct amended rate still flow through? | **Yes.** In the real pipeline from the PDFs, 1% and 10% are `supported`. The rate's evidence cites "words from Corrigendum No. 2 (corrigendum_2 p.1)". LD for 42 days is ₹6.00 Cr as a preview, and ₹6.00 Cr with an approved basis after approval (`test_l1_1_…`). |
| Can a wrong responsible party be accepted? | **Not silently.** Where the text names the party, a wrong one is `contradicted` (PARTY_MISMATCH). Where it names nobody, approval waits for a person to confirm, with a reason (PARTY_UNVERIFIED). |
| How often does the sample text name the party? | **5 of 18 obligations.** The other 13 need a reviewer's confirmation. This is the honest cost of "never silently guess". |
| Tests | **405 test cases from 183 unique test functions, all passing** (generated: [`phase6a_test_results.md`](phase6a_test_results.md)). New in 6A: 28 functions / 46 cases in `tests/test_p6a_grounding.py`, plus updated UI, workflow, validation and evaluation tests. |
| Live model accuracy | **Not run: unverified.** No keys were configured on this machine (`scripts/check_llm_config.py`: all "not set"). No numbers are reported. |
| Gold set | Review pack written ([`gold_set_human_review.md`](gold_set_human_review.md)). Sign-off is **PENDING**. No expected value was changed. |

## 1. What was built

### 1.1 Field-level evidence (all parameters that matter)

Every obligation now carries `field_evidence` (in `epc_engine/models.py`). There is one record per financially significant parameter, one per party-valued parameter (`supplied_by`, `recipient`), and one for the responsible party. Each record holds:

| Kept | Example (SCC 12.1, as amended) |
|---|---|
| Value and unit | `1`, `%` |
| Meaning | "LD rate per period (% of the basis)" |
| Exact supporting text | the full SCC 12.1 sentence, current version |
| Clause, version, page, source | `SCC 12.1 v2: words from Corrigendum No. 2 (corrigendum_2 p.1)` |
| Status | `supported` / `not_stated` / `unverified` / `contradicted` / `not_found` |
| Reason | "1 is next to "for each week", which marks the LD rate per period" |
| Party evidence: action, object | "shall furnish", "a Performance Bank Guarantee for 10% …" |
| Reviewer decision | confirmed or overridden, by whom, role, time and reason |

These records are shown in the register screen, saved with the register, carried across rebuilds, and included in the JSON and CSV export.

### 1.2 L1: semantic numeric grounding (`epc_engine/grounding.py`)

A number supports a parameter only if **all** of the following hold:

1. **Unit:** the parameter's unit follows the number ("1%", "21 days", "18 (eighteen) months", "8-inch", "1.5 times"). "10 days" can never be a percentage cap.
2. **Role:** the role wording nearest to the number, in the same sentence, belongs to that parameter. Commas, semicolons and brackets count as extra distance, so a cue in another phrase loses to one in the same phrase. The cue table is generic contract vocabulary keyed by parameter. It contains no clause ids and no values; a test checks that every numeric parameter in the registry has an entry.
3. **One value per role:** if the clause gives two values in one role (a tiered rate, say), the field is `unverified`, because one parameter cannot hold both.
4. **Qualifiers:**
   - the period ("per week" vs "per day");
   - "per year" for an annual interest rate;
   - the basis ("of the Contract Price");
   - for a time period, the trigger event must follow the number.
5. **Pairing:** each DLP option's months must sit next to its own event.
6. **Omission:** if the clause states a value for a role (e.g. a cap) that the extraction left out or called `not_stated`, the field is `contradicted`. Dropping a cap would otherwise overstate LD without any warning.

### 1.3 L2: responsible-party grounding (`epc_engine/grounding.py`)

| Wording in the quote | What it proves |
|---|---|
| "the Contractor shall furnish …", "The Owner shall pay …" | that party is responsible (**duty**) |
| "… will be supplied **by the Owner**" | the agent is responsible (**duty**, passive) |
| "… recovered **from the Contractor**", "**If the Contractor fails** …", "**The Contractor's** total liability" | that party bears it (**bears**) |
| "the Owner **may** …", "the Owner shall **recover** …" | the Owner holds a right; the Contractor is responsible **by inference only** |
| "handed over **to the Contractor**" | the Contractor receives; the Owner is responsible **by inference only** |
| "Either party shall …", "The Owner or the Contractor shall …" | ambiguous |
| "Bills shall be paid within 30 days" | names nobody |

The check compares the claimed party with these statements:

- If several parties are named, the check keeps the statements whose verb matches the obligation's action.
- If the text names one party: the right party is `supported`, a different party is `contradicted`.
- If the claimed party is the one holding the right or receiving the benefit, it is `contradicted`.
- Inference, ambiguity, passive wording without an agent, and bundled duties of both parties are all `unverified`.

### 1.4 What each outcome does

| Status | Approval | Calculations | How it clears |
|---|---|---|---|
| supported | allowed | allowed | — |
| unverified (number) | blocked | **blocked (no figure)** | the reviewer confirms with a reason, or edits |
| unverified (party only) | blocked | **labelled preview only** (D49) | the reviewer confirms with a reason, or edits the party |
| contradicted | blocked | **blocked (no figure)** | edit or reject. An override is possible only with an explicit flag (an unticked box in the UI) and a reason; it shows as `…_OVERRIDDEN` in the register, the calculation notes and the export |

Further rules:

- A decision is tied to the value, so editing the field voids it.
- Decisions need a name and the Contracts Manager or Legal role. Legal-flagged items need Legal.
- Every decision is an audit event (`confirm_field` / `override_field`) recording before and after.

### 1.5 Supporting changes

- **Risk R16 (medium):** the responsible party is not named in the text for N obligations. R12 now fires only on real validation failures.
- **Risk R17 (medium):** a sentence with duty wording that no obligation quotes, i.e. a **possible omission**. This is the app's first check that can notice a missing obligation without the gold set. There are no false alarms on the sample.
- **Party correction:** `obligated_party` and `beneficiary` are now editable. Before this, a reviewer could not correct a wrong party at all.
- **Clearer messages:**
  - `can_approve` gives every reason at once (validation *and* the Legal gate).
  - LD says when no cap is stated.
  - A numeric `not_stated` gets a clear message.
- **Labels:** the label for an approved basis now reads "from approved obligations (illustrative exposure, not an approved liability)". The sidebar states: "Prototype simulation, not authentication."

## 2. Mandatory adversarial tests (L1)

All are in `tests/test_p6a_grounding.py`. Expected results were read off the wording by hand.

| # | Case | Input | Result | Calculation |
|---|---|---|---|---|
| 1 | Correct 1% rate, 10% cap | real sample from the PDFs, amended by Corrigendum No. 2 | both `supported`; the rate cites Corrigendum No. 2 and the cap cites the SCC page | ₹6.00 Cr (42 days) as preview, then approved |
| 2 | Swapped: 10% rate, 1% cap | edit on the sample, and a standalone clause | both `contradicted`: "The clause gives 1 as the LD rate …; 10 is used for something else (LD cap)" | **blocked, no figure**; "confirm" refused |
| 3 | Missing rate | clause with no rate; extraction says `not_stated`, or borrows 10 from the cap | INVALID_PARAMETER / `contradicted` | blocked |
| 4 | Missing cap | clause with no cap; extraction (a) omits it, (b) invents cap 1; and the reverse, where the clause has a cap but the extraction omits it | (a) rate `supported`, no cap applied, with a visible note (20 weeks = 20%); (b) `contradicted`; reverse: `contradicted`, "not extracted" | (a) figure with note; (b) and reverse: blocked |
| 5 | Repeated numbers | "10% … for each week …, maximum of 10%"; tiered "1% … first four weeks, 2% … thereafter" | both 10s `supported`, each in its own role; tiered rate `unverified` ("more than one value") | allowed / blocked |
| 6 | Different units or periods | rate "per day" vs period week; "10 days" as a cap; interest "per month"; "21 weeks" vs days | all `contradicted` | blocked |
| 7 | Number from an unrelated sentence | "An advance of 10% …" plus LD without a cap; extraction cap 10 | not supported | blocked |
| 8 | Amendment changes one parameter | corrigendum raising the cap to 15% on a 0.5% clause; stale cap 10; stale rate 0.5 after Corrigendum No. 2 | new cap and untouched rate `supported`; stale values `not_found` (blocked) | blocked for stale values |
| + | Other financial fields | threshold, wastage %, multiplier, advance max swapped; DLP option events swapped | `contradicted` | blocked |

## 3. Party tests (L2)

| Case | Result |
|---|---|
| **SCC 16.2, Owner supplies pipes 8" and above** (quote "…will be supplied by the Owner…") | Owner `supported`; reversed (Contractor) `contradicted` |
| **SCC 16.2, Contractor accounts for supplied material** | Contractor `supported`; Owner `contradicted` |
| **SCC 16.2, wastage beyond 2.5% recovered at 1.5× the issue rate** ("…recovered from the Contractor…") | Contractor `supported`; Owner `contradicted`. 8, 2.5, 1.5 and `supplied_by` = Owner `supported`; `supplied_by` = Contractor `contradicted` |
| SCC 16.2 as the demo fixture bundles it (all three duties in one quote) | `unverified`: "different parties responsible for different things", so a person decides |
| Owner duty and Contractor duty tested independently | each `supported` for the right party, `contradicted` for the other |
| Passive without an agent ("shall be recovered at 1.5 times", "shall be paid within 30 days") | `unverified` |
| Passive with an agent ("supplied by the Owner") | `supported` / reversed `contradicted` |
| Missing party in the extraction while the text names one | `contradicted` |
| Ambiguous ("Either party shall", "The Owner or the Contractor shall") | `unverified` (the second case found bug B12) |
| Right-holder or recipient given as the responsible party | `contradicted` |

## 4. Safety and auditability (brief §5)

| Requirement | Evidence |
|---|---|
| Failed or ungrounded evidence cannot feed calculations | `calc_blocking_flags` covers every blocking flag except an unconfirmed party; tests in §2; screenshot 15 |
| Ambiguous amendments cannot silently alter approved obligations | Unchanged from Phase 5 and re-run: duplicate-clause and conflicting amendments are not applied, and approvals reset when the clause text changes (`test_p5_adversarial`, `test_pipeline_e2e`) |
| Legal interpretations never pre-selected | SCC 12.3 rounding radio has `index=None` (Phase 5 U1, re-tested); the new override tick box starts unticked (`test_app_override_needs_explicit_tick_and_reason`) |
| Rejections and overrides audited | `reject` (Phase 5), and new `confirm_field` / `override_field` events with before/after and reason (`test_confirm_requires_…`, `test_override_is_explicit_…`) |
| Typed roles are a simulation, not authentication | sidebar warning (`test_app_role_is_labelled_as_simulation_not_authentication`; screenshots 12 and 13) |
| No calculation presented as an approved liability | label "illustrative exposure, not an approved liability"; every ₹ result carries assumption A1 (`test_approved_calculation_is_not_labelled_a_liability`, `test_l1_1_…`) |

## 5. Defect register

| Id | Original issue | Root cause | Fix | Regression test | Remaining limitation |
|---|---|---|---|---|---|
| **L1** | Swapped SCC 12.1 rate and cap passed validation. LD for 42 days showed ₹1.00 Cr instead of ₹6.00 Cr (confirmed on commit 7bdb8a0) | Grounding tested membership: "is 10 anywhere in the clause?" | Role binding by unit plus the nearest role wording; qualifier, pairing and omission checks; field evidence; calculation blocked | `test_l1_*` (17 functions), `test_l1_swapped_rate_and_cap_is_blocked_and_never_calculated` | Depends on the cue vocabulary (A22). Unusual drafting gives `unverified` (safe) or, rarely, a false `contradicted` that needs an override. A cue sitting nearer to the wrong number in a very unusual sentence could still mislead; not observed in tests |
| **L2** | A wrong party passed validation | The party was never compared with the text | Statement analysis (duty / bears / right / recipient / both / none); PARTY_MISMATCH and PARTY_UNVERIFIED; party editable | `test_l2_*` (6 functions, 18 cases), `test_l2_wrong_party_is_never_silently_accepted` | Contradiction is detectable only where the text names a party: 5 of 18 sample obligations. The other 13 rely on a reviewer's confirmation |
| L3 (partial) | An omitted obligation was invisible inside the app | Nothing to validate | R17: sentence with duty wording not quoted by any obligation | `test_app_handles_every_seeded_error_without_the_gold_set` | Heuristic: a sentence quoted by the wrong obligation still counts as covered; duties without modal verbs are not flagged |
| B12 | "The Owner or the Contractor shall …" was read as the Contractor | The active-voice pattern matched "the Contractor shall" inside an either/or phrase | Parties inside an either/or phrase become ambiguous | `test_l2_passive_missing_and_ambiguous_parties[…Owner or the Contractor…]` | Other coordinations ("jointly", "each of") are not in the list |
| B13 | SCC 4.1: "21 days" and "90 days" each bound to *both* time roles, giving a false "more than one value" | Event-based roles were bound by distance only | A time period binds to an event role only if that event's words follow it before the next number | `test_p5_workflow` (all sample values supported), `test_l1_6_…[weeks vs days]` | Event matching uses keywords (A19) |
| B14 | Unverified party evidence had an empty Source cell (seen in the browser) | Source was not set on the "names nobody" path | Source set to the clause, version and page | `test_export_carries_field_evidence_for_every_approved_item` | — |
| B15 | An extraction that omitted a cap the clause states gave **uncapped** LD with no flag | Optional parameters were never checked against the clause | Omission check: the clause states a value in this role, but it was not extracted, so `contradicted` | `test_l1_4_cap_omitted_although_clause_states_one_is_caught` | Only roles in the cue table are checked |
| B16 | A reviewer could not correct a wrong party | `obligated_party` was not in the editable fields | Added `obligated_party` and `beneficiary` | `test_l2_wrong_party_is_never_silently_accepted`, `test_editing_the_value_voids_the_confirmation` | — |
| B17 | `can_approve` showed only the first reason, so a Legal-flagged item that was also blocked hid the Legal requirement | Early return | All reasons listed | `test_legal_flag_blocks_contracts_manager` | — |
| B18 | Duplicated "A reviewer must confirm…" in flag messages; LD gave no note when no cap is stated; unclear message for numeric `not_stated` | Wording | Messages fixed | covered by tests above | — |
| Design | R12 would have fired once per unconfirmed party (13 alerts on the sample) | Unverified parties are not failures | R12 limited to real failures; aggregate R16 added | `test_l2_on_the_sample_the_text_names_the_party_for_5_of_18` | — |

**Test changes, stated openly:**

- Existing tests that approve sample items now perform the confirmation step first, through the helper `tests/conftest.py::approve_checked`. That step is now a required part of the workflow.
- The helper confirms only `unverified` fields; it never touches `contradicted` ones.
- Tests that expected a failure still call `review.approve` directly.
- The two Phase 5 "known limitation" tests were replaced by regression tests asserting the opposite outcome.
- The seeded-error self-check gained two errors: a reversed named party and swapped SCC 16.2 numbers. Its expected numeric count changed from 20 to 18 accordingly.
- **No gold-set value was changed** (`git diff data/gold/` is empty).
- **No demo-fixture value was changed.**

## 6. Evaluation (brief §4)

Generated by `python scripts/evaluate.py --provider demo|seeded|live`; reports are in `docs/eval/`.

| | Demo (pipeline validation) | Seeded errors (7 injected) | Groq | Gemini |
|---|---|---|---|---|
| Obligation recall / precision | 19/19 · 18/18 | 18/19 · 17/17 | **NOT RUN** | **NOT RUN** |
| Field accuracy | 76/76 | 64/76 | — | — |
| Numerical accuracy | 22/22 | 18/22 | — | — |
| Party accuracy (11 gold items with a party) | 11/11 | 8/11 | — | — |
| Missing obligations | none | G15 (SCC 18.1) | — | — |
| Validator verdicts (fields / parties) | 24 supported / 5 supported, 13 unverified | see report | — | — |
| LD 42 days from this extraction vs hand-worked ₹6.00 Cr | ₹6.00 Cr (preview) | **blocked** (stale rate) | — | — |

**What the app itself does about each seeded error**, without the gold set:

| Error | Phase 5 app | Phase 6A app |
|---|---|---|
| stale rate 0.5 | blocked | blocked |
| invented cap on 12.3 | blocked | blocked |
| paraphrased quote | blocked | blocked |
| omitted SCC 18.1 | **not detected** | flagged as a possible omission (R17) |
| wrong party where the text names nobody (9.1) | **not detected** | held until a person confirms. This is a forced review, not recognition of the error |
| wrong party where the text names one (4.1) | (not seeded) | blocked (PARTY_MISMATCH) |
| swapped 16.2 numbers | (not seeded) | blocked (FIELD_CONTRADICTED) |

**How to read this**

- Demo scores are not model accuracy: the fixture and the gold set share an author. 19 obligations in one document set are far too few to establish production-grade accuracy. Every report says so.
- **Extraction quality** (the metrics) is reported separately from **calculation correctness**. The latter is deterministic and tested against 27 hand-worked values (`test_p5_hand_calcs.py`, all re-run and passing).
- **Live runs:**
  - Keys go in the git-ignored `.env`; start from `.env.example`.
  - `scripts/check_llm_config.py` prints only names and "set"/"not set".
  - `--provider live` runs Groq and Gemini independently against the same gold set and writes one report each, including every failing field.
  - **Without keys each provider reports NOT RUN and no number is given.**

## 7. Regression and acceptance criteria (brief §6)

| # | Criterion | Result |
|---|---|---|
| 1 | Complete existing suite | 405 test cases / 183 functions, **all pass** (`phase6a_test_results.md`, generated from JUnit XML) |
| 2 | Dedicated L1 and L2 tests | `tests/test_p6a_grounding.py`: 28 functions / 46 cases, pass |
| 3 | All 13 adversarial scenarios | `tests/test_p5_adversarial.py`: 35 functions / 61 cases, pass |
| 4 | All 27 hand-calculation checks | `tests/test_p5_hand_calcs.py`: 27/27 pass, expected values unchanged |
| 5 | Full PDF-to-export workflow | `tests/test_p5_workflow.py` (4/4) and `test_l1_1_…` (correct values from the PDFs through to an approved ₹6.00 Cr) |
| 6 | Browser test of the corrected app | Done in Chrome against the running app (screenshots 12–15); the server log has no errors |
| 7 | SCC 12.1 / 12.3 safeguards intact | 12.1 amended rate cites Corrigendum No. 2; 12.3 still shows both readings (₹3.50–4.00 Cr at 52 days), no cap, Legal gate; D37 sweep over 0–119 days passes |
| 8 | Results generated from the actual run | `python scripts/test_matrix.py`; cases and unique functions reported separately |

## 8. Screenshots (real, from the running app after the fixes)

| File | Shows |
|---|---|
| ![](screenshots/12_6a_party_unverified_confirm_disabled.png) `12_6a_party_unverified_confirm_disabled.png` | SCC 1.4: offset 18 `supported`; party `unverified` (passive wording); Confirm disabled until a reason is typed; Approve disabled with the reason |
| ![](screenshots/13_6a_party_confirmed_approve_enabled.png) `13_6a_party_confirmed_approve_enabled.png` | After confirming: PARTY_CONFIRMED with reviewer, role, timestamp and reason; Approve enabled |
| ![](screenshots/14_6a_swapped_rate_cap_contradicted.png) `14_6a_swapped_rate_cap_contradicted.png` | SCC 12.1 edited to rate 10 / cap 1: both `contradicted` with the reason; override needs an unticked box plus a reason |
| ![](screenshots/15_6a_ld_blocked_no_figure.png) `15_6a_ld_blocked_no_figure.png` | LD for delay to completion: "—", blocked, naming both flags; SCC 12.3 still shows both readings |

The earlier screenshots 01–11 are unchanged in behaviour except as follows:

- **04:** Approve is now also disabled because the party is unconfirmed.
- **05:** the "approved" basis label has new wording.

Both are re-documented by screenshots 12–15.

## 9. Remaining limitations (not hidden)

1. **Live model accuracy is unmeasured.** No keys were available. A live extraction will often use wording the cue table does not cover; the expected effect is more `unverified` fields (more review), not wrong figures. That expectation is itself untested.
2. **The cue vocabulary is finite (A22).** It covers common Indian EPC drafting for these parameter types. Other drafting styles, tables, schedules and numbers written as words ("ten per cent") are not parsed; they show as `not_found` or `unverified`.
3. **Party contradiction depends on the text naming a party.** In the sample that is 5 of 18. For the rest, safety rests on a reviewer confirming with a reason, a step that can be rubber-stamped. Typed roles are not authentication (A14), so a confirmation is not attributable to a verified person.
4. **Inference is shown, not used (A21).** The tool will not infer the Contractor from "the Owner may …"; the reviewer must.
5. **The override exists.** A reviewer can override a contradicted field with a reason. This is necessary for validator mistakes, but it is a route by which a wrong value can be approved. It is always visible as `…_OVERRIDDEN`.
6. **R17 omission detection is a heuristic.** It misses duties without modal verbs and duties quoted under the wrong obligation.
7. **The gold set** is 19 items written by the same author as the fixture. Independent sign-off is pending, and it has one amendment case.
8. Unchanged from Phase 5: no OCR; single-user JSON storage; calendar days only; rule library tuned to Appendix B; no load testing.

## 10. Decisions needing your approval

- **D46 to D52** (DECISIONS.md):
  - D46: semantic numeric grounding.
  - D47: party grounding.
  - D48: outcomes and the override path.
  - D49: an unconfirmed party still allows a labelled preview.
  - D50: risk rules R16 and R17.
  - D51: local key configuration and the live evaluation format.
  - D52: labels.
- **A21, A22** (ASSUMPTIONS.md): counterparty inference is shown, not used; the cue-vocabulary approach.
- Whether the **override** path (D48) should exist at all in the assignment MVP, or be removed so that a contradicted value can only be edited or rejected.
- The **gold-set sign-off**: `docs/gold_set_human_review.md` lists 17 reviewer questions and 5 possible gaps.
- **API keys**, if you want a live result before the final submission. Put them in `.env` locally; do not paste them into chat.
