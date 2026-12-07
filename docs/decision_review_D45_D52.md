# Decision review: D45–D52, A21, A22 (Phase 6A)

**Prepared 2026-12-08 for your approval.** Each item is copied verbatim from `DECISIONS.md` / `ASSUMPTIONS.md`, with its rationale, what it drives in the code, the evidence that it is implemented (test names, all passing in the run of 2026-12-08: 412 test cases / 190 functions), and its approval status. Implementation claims were checked by reading the code and tests, not inferred from earlier documents.

Nothing here is marked approved unless you approved it. D53 (your decision of 2026-12-08) is listed only where it changes D48.

## Summary

| Item | Topic | Type | Implemented | Approval status |
|---|---|---|---|---|
| D45 | Phase 5 accepted as testing milestone; 6A scope = L1/L2 hardening only | User instruction | Yes (scope followed) | **Approved by user** (your instruction) |
| D46 | Semantic numeric grounding (L1) | Decision | Yes | Requires your approval |
| D47 | Responsible-party grounding (L2) | Decision | Yes | Requires your approval |
| D48 | Outcomes supported / unverified / contradicted; decisions tied to value; audited | Decision | Yes, as amended by D53 (override removed) | Requires your approval for the remainder; **override clause superseded by D53** (your decision) |
| D49 | Unconfirmed party allows a labelled preview, not approval | Decision | Yes | Requires your approval |
| D50 | Risk rules R16 (party not named) and R17 (possible omission) | Decision | Yes | Requires your approval |
| D51 | Local `.env` keys, names-only config check, live evaluation format | Decision implementing a user instruction (§4) | Yes; partly tested (config script has no automated test) | Requires your approval |
| D52 | Labels: "illustrative exposure, not an approved liability"; roles are a simulation | Decision implementing a user instruction (§5) | Yes | Requires your approval |
| A21 | Two contracting parties; counterparty inference shown, never used as proof | Assumption | Yes | Requires your approval |
| A22 | Role of a number decided by generic wording next to it (cue table) | Assumption | Yes | Requires your approval |

## Requires your approval

- D46
- D47
- D48 (everything except the override clause, which D53 already replaced)
- D49
- D50
- D51
- D52
- A21
- A22

Already decided by you: D45 (instruction) and D53 (no override). D54 (live-run reliability, added 2026-12-08) also awaits your approval but is outside the scope of this review; see `DECISIONS.md`.

## Decisions

### D45 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> Phase 5 accepted as a testing milestone (not production readiness). Phase 6A: trustworthiness hardening of L1 and L2 only; no new product features, screens or cosmetic work

**Recorded rationale:** User instruction  
**Recorded decided-by:** User

**Rationale:** Your instruction after the Phase 5 review.

**Impact on the system:** Scope only: Phase 6A changed grounding (`epc_engine/grounding.py`), validation (`epc_engine/validate.py`), review (`epc_engine/review.py`), risks R16/R17 (`epc_engine/risks.py`), evaluation and labels. No new screens or product features.

**Implemented:** Yes. Evidence is the scope of the change set (section 1 of `docs/phase6a_trustworthiness_hardening.md`); there is no test for a scope instruction.

**Type:** User instruction  
**Approval status:** Approved by user (recorded as User).

### D46 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> **Semantic numeric grounding (L1).** Every financially significant parameter carries field evidence: value, unit, meaning, the exact supporting sentence, clause/version/page (and the corrigendum when the words came from one), status and any reviewer decision. A number supports a parameter only if it carries the parameter's unit and the nearest role wording in the same sentence belongs to that parameter (generic cue table in `epc_engine/grounding.py`; no clause ids or values in it). Also checks the period ("per week" vs "per day"), "per year" for interest, the basis ("of the Contract Price"), the trigger event after a time period, DLP option/event pairing, and a cap or other value the clause states but the extraction omitted

**Recorded rationale:** Phase 5 L1: a swapped rate and cap passed and understated LD by ₹5 Cr  
**Recorded decided-by:** Claude, pending user approval

**Impact on the system:** `epc_engine/grounding.py` (`SPECS` cue table, `check_number`, `_qualifiers`, `check_dlp_options`, `_omission`); field evidence model in `epc_engine/models.py`; blocking flags FIELD_CONTRADICTED / FIELD_UNVERIFIED in `epc_engine/validate.py::field_flags`; `models.Obligation.calc_blocking_flags` stops calculations.

**Implemented:** Yes. `tests/test_p6a_grounding.py`: `test_l1_1_correct_rate_and_cap_flow_through_the_pipeline_to_the_figure`, `test_l1_2_swapped_rate_and_cap_is_contradicted_and_gives_no_figure`, `test_l1_2_swapped_values_never_reach_a_calculation`, `test_l1_3_missing_rate_never_calculates`, `test_l1_4_missing_cap`, `test_l1_4_cap_omitted_although_clause_states_one_is_caught`, `test_l1_5_*` (2), `test_l1_6_different_units_or_periods_are_contradicted`, `test_l1_7_number_from_an_unrelated_sentence_is_not_accepted`, `test_l1_8_*` (2), `test_l1_other_financial_parameters_are_role_checked`, `test_l1_dlp_options_swapped_events_are_contradicted`, `test_l1_every_numeric_parameter_in_the_registry_has_a_role_check`; `tests/test_p5_adversarial.py::test_l1_swapped_rate_and_cap_is_blocked_and_never_calculated`.

**Type:** Decision (Claude)  
**Approval status:** Requires human approval.

### D47 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> **Responsible-party grounding (L2).** The party is accepted only if the text names it: active "X shall/will/must", passive "by X", "recovered from X", "If X fails", "X's liability". Who holds a right or receives something makes the other party responsible only by inference, never proof. Passive wording without an agent names nobody. Parties named inside "either party" / "X or Y" are ambiguous. Party-valued parameters (supplied_by, recipient) are checked the same way

**Recorded rationale:** Phase 5 L2: a wrong party passed validation  
**Recorded decided-by:** Claude, pending user approval

**Impact on the system:** `epc_engine/grounding.py` (`PATTERNS`, `BOTH`, `statements`, `check_party`); flags PARTY_MISMATCH / PARTY_UNVERIFIED in `epc_engine/validate.py`; `obligated_party` and `beneficiary` made editable in `epc_engine/review.py`.

**Implemented:** Yes. `tests/test_p6a_grounding.py`: `test_l2_scc_16_2_each_duty_has_its_own_party`, `test_l2_scc_16_2_values_and_supplier_are_grounded`, `test_l2_scc_16_2_bundled_duties_of_both_parties_need_a_person`, `test_l2_owner_and_contractor_duties_independently`, `test_l2_passive_missing_and_ambiguous_parties`, `test_l2_on_the_sample_the_text_names_the_party_for_5_of_18`; `tests/test_p5_adversarial.py::test_l2_wrong_party_is_never_silently_accepted`.

**Type:** Decision (Claude)  
**Approval status:** Requires human approval.

### D48 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> Outcomes: **supported** (no action), **unverified** (blocks approval; a Contracts Manager or Legal reviewer confirms with a required reason; Legal only for legal-flagged items), **contradicted** (blocks approval and every calculation; the fix is to edit or reject; ~~an override needs an explicit flag, a reason and is shown as FIELD_OVERRIDDEN / PARTY_OVERRIDDEN in the register, calculations and export~~ **[superseded by D53 on 2026-12-08: there is no override; a contradicted field clears only by an edit with supporting source evidence that then passes validation, otherwise it stays blocked or is rejected]**). A decision is tied to the value: editing the field voids it. Every decision is an audit event

**Recorded rationale:** "Block approval and require human review" for unsupported or ambiguous wording, ~~with an audited escape hatch for validator errors~~ [escape hatch withdrawn by D53]  
**Recorded decided-by:** Claude, pending user approval (override clause superseded by D53, decided by User)

**Impact on the system:** `epc_engine/validate.py::field_flags` (contradicted always blocking; confirmed unverified fields become info flags), `epc_engine/review.py::decide_field` (confirm only; contradicted refused), `review.edit` (voids decisions on edit, requires supporting source evidence for value/quote/party edits under D53), audit events `confirm_field` and `edit`; `app/streamlit_app.py` shows "There is no override".

**Implemented:** Yes, in the D53 form. The original override clause is **no longer implemented**: `FIELD_OVERRIDDEN` / `PARTY_OVERRIDDEN` do not exist in `epc_engine/` or `app/`. Tests: `test_confirm_requires_name_role_and_reason_and_is_audited`, `test_editing_the_value_voids_the_confirmation`, `test_legal_item_evidence_is_decided_by_legal_only`, `test_decisions_survive_save_load_and_rebuild`, `test_d53_contradicted_value_cannot_be_overridden_by_a_reason`, `test_d53_edit_with_source_evidence_revalidates_then_normal_approval`, `test_d53_override_saved_before_the_policy_change_is_ignored` (all `tests/test_p6a_grounding.py`); `tests/test_app_smoke.py::test_app_contradicted_value_has_no_override_control`.

**Type:** Decision (Claude); override clause superseded by a user decision (D53)  
**Approval status:** Superseded in part (override clause → D53, decided by you). The rest requires human approval.

**Note:** the struck-through clause is the original text, kept visible. Since D53 (your decision, 2026-12-08) a contradicted value clears only by an edit with supporting source evidence that then passes validation; otherwise it stays blocked or is rejected. Any exceptional override would be a separate, not-implemented governance feature (stronger authentication, independent second approver, separate audit).

### D49 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> An unconfirmed party (PARTY_UNVERIFIED) blocks approval but not a labelled **preview** calculation, provided the numbers are supported; any failed, contradicted or unverified number, and any contradicted party, blocks calculations entirely

**Recorded rationale:** The numbers are grounded; approval (and so an "approved" basis) remains impossible until a person confirms the party. Without this, 13 of 18 sample obligations would show no preview at all  
**Recorded decided-by:** Claude, pending user approval

**Impact on the system:** `epc_engine/models.py::Obligation.calc_blocking_flags` excludes only PARTY_UNVERIFIED; calculations in `epc_engine/rules/` then report `basis_status == "preview"`; approval still blocked by `review.can_approve`.

**Implemented:** Yes. `tests/test_p6a_grounding.py::test_l2_on_the_sample_the_text_names_the_party_for_5_of_18` (asserts retention is a `preview`); `tests/test_validate.py` (only PARTY_UNVERIFIED blocks on the sample, no calc-blocking flags); `tests/test_p5_adversarial.py` (PARTY_UNVERIFIED blocks approval).

**Type:** Decision (Claude)  
**Approval status:** Requires human approval.

### D50 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> New risk rules R16 (medium: the responsible party is not named in the text for N obligations) and R17 (medium: a sentence with duty wording is not quoted by any obligation: possible omission)

**Recorded rationale:** Makes the size of the party-confirmation task visible, and gives the app its first check for omitted obligations (Phase 5 L3)  
**Recorded decided-by:** Claude, pending user approval

**Impact on the system:** `epc_engine/risks.py` (R16 aggregate of unnamed parties; R17 sentences with duty wording not quoted by any obligation); R12 narrowed to real validation failures.

**Implemented:** Yes. R16: `test_l2_on_the_sample_the_text_names_the_party_for_5_of_18` asserts an R16 risk. R17: `tests/test_p5_gold_eval.py::test_app_handles_every_seeded_error_without_the_gold_set` asserts the omitted SCC 18.1 is "flagged as possible omission" (R17). No dedicated test asserts R17 raises no false alarm on the clean sample.

**Type:** Decision (Claude)  
**Approval status:** Requires human approval.

### D51 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> Live-model keys are read from the environment or a git-ignored local `.env`; `scripts/check_llm_config.py` reports names and set/not set only; reports never contain key values. Live evaluation runs each provider independently, reports party accuracy, missing obligations, every failing field, sample size, and the calculation from that extraction separately from extraction quality

**Recorded rationale:** User instruction (§4)  
**Recorded decided-by:** Claude, pending user approval

**Impact on the system:** `epc_engine/llm/localconfig.py` (reads git-ignored `.env`; skipped in tests since D54), `scripts/check_llm_config.py` (prints names and set / not set only), `epc_engine/evaluate.py` + `scripts/evaluate.py` (per-provider reports with party accuracy, missing obligations, failing fields, calculation from the extraction; since D54 also per-clause extraction status and INCOMPLETE marking).

**Implemented:** Yes; partly tested. Tests: `tests/test_p5_gold_eval.py::test_live_evaluation_without_credentials_reports_not_run`, `::test_provider_failures_mark_the_run_incomplete_not_accuracy`; `tests/test_providers.py::test_test_suite_never_reads_the_local_env_file`. `scripts/check_llm_config.py` has no automated test (verified by reading: it prints only `status()` values, which are set / not set). Gemini has not been run (no credentials); Groq live results: see `docs/eval/groq.md` (being re-run).

**Type:** Decision (Claude) implementing a user instruction (brief §4)  
**Approval status:** Requires human approval.

### D52 (2026-12-07, phase 6A)

**Exact current text (DECISIONS.md, Decision column):**

> A calculation based on approved obligations is labelled "from approved obligations (illustrative exposure, not an approved liability)"; the sidebar states that typed reviewer roles are a prototype simulation, not authentication

**Recorded rationale:** User instruction (§5)  
**Recorded decided-by:** Claude, pending user approval

**Impact on the system:** `app/streamlit_app.py`: `BASIS["approved"]` label and the sidebar warning "Prototype simulation, not authentication."

**Implemented:** Yes. `tests/test_p6a_grounding.py::test_approved_calculation_is_not_labelled_a_liability` (checks the label text in the app source), `tests/test_app_smoke.py::test_app_role_is_labelled_as_simulation_not_authentication`.

**Type:** Decision (Claude) implementing a user instruction (brief §5)  
**Approval status:** Requires human approval.

## Assumptions

### A21

**Exact current text (ASSUMPTIONS.md, Assumption column):**

> The contract has two parties, Owner and Contractor. When the text names only who holds a right ("the Owner may …") or who receives something ("handed over to the Contractor"), the other party is responsible **by inference**. The tool shows this as unverified and never as proof. The Engineer-in-Charge is treated as a named recipient, not a contracting party

**Recorded rationale (Why needed):** Needed to explain, not to decide, who bears a right-type obligation  
**Where it affects outputs:** Field evidence for the responsible party; always needs a reviewer's confirmation  
**Recorded status:** Labelled in app (Phase 6A)

**Impact on the system:** `epc_engine/grounding.py::check_party`: `COUNTERPARTY` maps only Owner ↔ Contractor; inference from a right-holder or recipient gives `unverified` ("… by inference. A reviewer must confirm."), never `supported`; Engineer-in-Charge is a recognised name (`PARTY_NAMES`, `CANON`) but has no counterparty.

**Implemented:** Yes. `test_l2_passive_missing_and_ambiguous_parties`, `test_l2_owner_and_contractor_duties_independently`, `test_l2_on_the_sample_the_text_names_the_party_for_5_of_18` (13 of 18 sample parties are unverified, not inferred).

**Type:** Assumption  
**Approval status:** Requires human approval.

### A22

**Exact current text (ASSUMPTIONS.md, Assumption column):**

> The role of a number is decided by generic contract wording next to it in the same sentence (e.g. "per week", "maximum", "starting when", "interest", "times the issue rate"), with commas, semicolons and brackets counting as distance. Wording outside the cue table is reported as unverified, not guessed

**Recorded rationale (Why needed):** A deterministic check must use some vocabulary; it cannot understand every drafting style  
**Where it affects outputs:** Field evidence for every financially significant parameter  
**Recorded status:** Labelled in app (Phase 6A)

**Impact on the system:** `epc_engine/grounding.py`: `SPECS` (generic cue wording per parameter, no clause ids or values), `distance` (commas, semicolons, colons and brackets add distance via `BOUNDARY`), `check_number`. Wording outside the table gives `unverified` / `not_found`.

**Implemented:** Yes. `test_l1_every_numeric_parameter_in_the_registry_has_a_role_check`, `test_l1_5_repeated_number_in_two_roles_is_supported_in_each`, `test_l1_6_different_units_or_periods_are_contradicted`, and the other `test_l1_*` tests. Coverage of drafting styles outside the sample is untested (Phase 6A doc, limitation 2).

**Type:** Assumption  
**Approval status:** Requires human approval.
