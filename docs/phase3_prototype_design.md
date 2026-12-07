# Phase 3 — Prototype Design: Contract Intelligence Engine

Status: **approved 2026-12-07 with safeguards D25–D31** (see DECISIONS.md). Where this document differs from those safeguards, the safeguards win. In particular: SCC 12.3 rounding has **no default** (D25), and corrigendum order uses references and dates before numbering (D26). What was actually built is described in `phase4_build_notes.md`.
Provenance tags: **[AI]** model interpretation (always a draft) · **[Calc]** deterministic Python on stated inputs · **[Human]** approved by a named reviewer.

---

## 0. Product definition

**Job to be done:** *"At contract award, give me a cited, amendment-correct, approved register of what this contract obliges us to do, with the dates and money computed and the risky clauses flagged, so I can hand it to planning, procurement, site and billing with confidence."* (Contracts manager, at the bid → project handoff.)

**What makes it more than PDF summarisation:**
1. It produces **typed records** (obligations with parameters), not prose.
2. Amendments are **applied as traceable operations**, with versions kept.
3. Numbers come from a **rule engine** that reads approved parameters, so a corrigendum flows into the money.
4. **Every record is grounded**: a verbatim quote, document and page, checked by code.
5. **Conflicts are flagged and routed** to the right reviewer, never resolved.
6. **Nothing is contractual until a human approves it**, with an audit trail.

### MVP scope (prioritised, so the build fits the time budget)

| Priority | Capability |
|---|---|
| **Must** | PDF ingest + deterministic clause segmentation with pages · demo provider · schema validation + grounding checks · corrigendum application (Corr. 2 → SCC 12.1 only) · date + LD + retention + advance calculations · review/approve/reject with audit · Streamlit UI · pytest suite on Appendix B |
| **Should** | Live Groq + Gemini providers · risk rule library + prioritisation · export of the approved register (JSON/CSV) · wastage calculator |
| **Could** | Gold-set evaluation script for live mode · clause v1/v2 diff view |
| **Won't (MVP)** | OCR for scanned PDFs, multi-contract portfolio, GCC parsing, SSO/RBAC, ERP integration, Claim Notice Guard / Bill Check (shown only as register consumers in the doc) |

---

## 1. Architecture and data flow

```
            ┌────────────────────────── deterministic ──────────────────────────┐
 PDFs ──► [1 Ingest] ──► [2 Segment] ──► Clauses (id, text, doc, page) ──► [3 Amend]
 (contract,  PyMuPDF        regex            │                               │ parser for standard
 corrigenda) text/page     headings          │                               │ corrigendum wording;
                                             ▼                               ▼ LLM fallback = draft
                                      [4 Extract]  ◄── LLMProvider ──  Clause versions (v1, v2…)
                                       per clause     (Groq | Gemini | Demo)
                                             │ [AI] JSON
                                             ▼
                                      [5 Validate]  schema · quote found verbatim · numbers grounded ·
                                             │       refs resolved · required params present
                                             ▼
                          Obligations (draft) ──► [6 Risk rules] ──► Risks (prioritised) [Calc]
                                             │
                                             ▼
                                      [7 Human review]  approve / edit / reject / send to legal
                                             │ [Human]
                                             ▼
                          Approved register ──► [8 Rule engine] dates, LD, retention, advance, wastage [Calc]
                                             │
                                             ▼
                                Export (JSON/CSV) → consumed later by Claim Notice Guard, Bill Check
```

**Split of responsibility (the core design principle):**

| Task | Done by | Why |
|---|---|---|
| Find clause boundaries, IDs, pages | Python (regex) | Traceability can't depend on a model. IDs must be stable across runs |
| Apply standard-form corrigenda | Python | High stakes, standard drafting. Exact-match replacement can be proven |
| Read a clause into typed obligation(s), relationships | LLM [AI] | Natural-language variety is what LLMs are good at |
| Check the LLM's output against the source | Python | Cheap, deterministic protection against invented quotes or numbers |
| Dates, LD, recoveries, retention | Python [Calc] | Money must be reproducible and testable |
| Flag risks and conflicts | Python rule library [Calc] | Explainable and testable. "Why is this high?" has an answer |
| Decide interpretation, approve | Human [Human] | Legal and financial accountability |

---

## 2. Module breakdown

```
epc_engine/
  models.py          Pydantic schema (§3) — single source of truth for all records
  ingest.py          PDF → Page[] (PyMuPDF); detects pages with no text layer
  segment.py         Page[] → Clause[] via heading regex; tracks page_start/page_end
  amend.py           Corrigendum → Amendment ops → apply to target clause → new ClauseVersion
  llm/
    base.py          LLMProvider protocol: complete_json(system, user, schema) -> dict; errors; retry/backoff
    groq.py          OpenAI-compatible REST (GROQ_API_KEY, GROQ_MODEL), JSON response format
    gemini.py        Gemini REST (GEMINI_API_KEY, GEMINI_MODEL), JSON MIME type
    demo.py          Deterministic: reference extractions keyed by (clause_id, sha256(text))
    factory.py       Chooses provider from LLM_PROVIDER env; defaults to demo when no key
    prompts.py       Versioned prompts (PROMPT_VERSION) + JSON schema sent to the model
  extract.py         Clause → raw JSON → Obligation[] (draft, provenance stamped)
  validate.py        Schema, grounding, parameter registry, reference resolution → flags
  rules/
    dates.py         Key-date engine (LOA, PBG due, MC due, completion, DLP end, PBG validity, notice & payment clocks)
    money.py         LD (12.1, 12.3), retention, mobilisation advance + interest, wastage, variation band
  risks.py           Rule library → Risk[] with severity, rationale, required reviewer role
  review.py          State machine, role gating, audit events
  pipeline.py        Orchestration: build ContractRegister from documents + provider
  store.py           JSON save/load of a register (workspace/<contract_id>.json)
app/
  streamlit_app.py   Six screens (§8)
data/sample/
  appendix_b_scc.pdf          Generated from Appendix B text, verbatim (fictional source)
  corrigendum_2.pdf           Corrigendum No. 2 as a separate document (how corrigenda arrive in practice)
  demo_extractions.json       Hand-authored reference extractions for demo mode
  variants/                   Failure-case inputs (reworded corrigendum, image-only page, odd numbering)
scripts/
  make_sample_pdfs.py        Reproducibly builds the sample PDFs
  eval.py                    Compare live-mode output to gold set (Could)
tests/  …                    (§10)
```

Dependencies (all free): `pymupdf`, `pydantic`, `python-dateutil`, `pandas`, `requests`, `streamlit`, `pytest`. No vector DB, no agent framework, no paid SDK.

---

## 3. Data schema

```python
class Document:     doc_id, filename, doc_type: contract|corrigendum|annexure,
                    sequence (corrigendum no.), sha256, page_count, warnings[]

class Clause:       clause_id ("SCC 12.1"), title, doc_id, page_start, page_end,
                    versions: [ClauseVersion]          # v1 = as issued
class ClauseVersion: version, text, source (doc_id, page), created_by_amendment: amend_id|None

class Amendment:    amend_id, source_doc_id, source_page, source_label ("Corrigendum No. 2"),
                    target_clause_id, op: replace_words|substitute_clause|delete_clause|add_clause,
                    old_text, new_text, parsed_by: deterministic|ai,
                    status: applied|failed_not_found|failed_ambiguous|conflict|pending_review, note

class Obligation:
    obligation_id            "OBL-SCC12.1-01"
    clause_id, clause_version
    category                 time | guarantee | payment | advance | retention | ld | price |
                             material | notice | variation | dlp | recovery | liability
    obligation_type          deadline | rate_rule | cap | restriction | right_of_owner | condition | duration
    obligated_party          Contractor | Owner | Engineer-in-Charge
    beneficiary
    summary                  one plain sentence
    trigger                  {event: "LOA"|"completion_delay"|"claim_event"|…, offset: {value, unit}}
    parameters               typed dict, validated per obligation_type (registry below)
    conditions[]             e.g. "delays solely attributable to the Owner"
    consequence              e.g. "claim deemed waived"
    relationships[]          {type: in_addition_to|disapplies|overrides|references|amended_by, target, scope}
    evidence                 {doc_id, page, quote (verbatim), char_start, char_end}
                             + amendment_evidence[] when the version came from a corrigendum
    provenance               {origin: ai|demo_reference|human_edit, provider, model, prompt_version, at}
    validation               {schema_ok, quote_found, numbers_grounded, refs_resolved, missing_params[]}
    flags[]                  {code, severity, message, requires_role}
    review                   {status: draft|approved|rejected|needs_legal, reviewer, role, at, comment,
                              edits: [{field, before, after}]}
    consumers[]              planning | procurement | site | billing | treasury   (routing for handoff)

class KeyDate:      name, date|None, kind: planned|actual|computed, formula (human-readable),
                    source_clauses[], depends_on[], assumptions[], provenance: Calc
class Risk:         risk_id, rule_code, title, severity, rationale, clauses[], exposure {pct_cp, basis},
                    requires_role, status: open|acknowledged|sent_to_legal|closed
class AuditEvent:   at, actor, role, action, target_id, before, after, comment
class ContractRegister: contract_id, documents, clauses, amendments, obligations, risks,
                    inputs {contract_price (illustrative), loa_date, actual MC/FA dates}, audit[]
```

**Parameter registry** (validator rejects missing or extra keys; this stops the model inventing fields):

| obligation_type / category | Required parameters |
|---|---|
| rate_rule / ld | `rate_pct, rate_basis, period, part_period_rounding` (+ optional `cap_pct, cap_basis`) |
| deadline | `offset_value, offset_unit, from_event` |
| guarantee | `amount_pct, amount_basis, validity_rule` |
| advance | `max_pct, interest_pct_pa, interest_type, recovery_start_pct, recovery_end_pct` |
| retention | `retention_pct, release_event` |
| cap / liability | `cap_pct, cap_basis, exclusions[]` |
| material | `threshold, wastage_allowance_pct, recovery_multiplier` |
| notice | `days, from_event, recipient, consequence` |
| variation | `band_pct, rate_basis, eot_allowed` |
| dlp | `options[{months, from_event}], combine: later_of` |

---

## 4. Clause extraction and classification

- **Segmentation (deterministic):** headings matching `^(SCC|GCC)\s+\d+(\.\d+)*` and `^Corrigendum No\.\s*\d+`. Text up to the next heading belongs to the clause. Page numbers come from where the text was found. Unmatched text is kept as an `UNSEGMENTED` block with a warning, never dropped.
- **Extraction ([AI], per clause, temperature 0, JSON mode):** the prompt gives the clause text, its ID and the schema, and instructs the model:
  - Quote the exact sentence supporting each obligation.
  - Report relationships ("in addition to", "notwithstanding", "shall not apply") as structure, without interpreting what they mean in law.
  - Don't apply amendments.
  - Return `[]` if the clause creates no obligation.
- **One call per clause:** smaller context means fewer cross-clause hallucinations, failures stay isolated to one clause, and it's easy to cache and re-run when a clause changes.
- **Classification** = the `category` + `obligation_type` fields from the extraction, then checked against the parameter registry.

### Validation (runs identically in live and demo mode)
| Check | Rule | On failure |
|---|---|---|
| Schema | Pydantic parse | Clause marked `extraction_failed`; one retry in live mode with the error appended |
| Quote found | normalised `quote ∈ clause_version.text` | flag `UNGROUNDED_QUOTE`, approval blocked |
| Numbers grounded | every number in `parameters` appears in the quote/clause text (14, 0.5, 10…), with unit normalisation (e.g. "18 (eighteen) months") | flag `UNGROUNDED_NUMBER`, approval blocked until edited |
| References resolved | every referenced clause/annexure exists in the corpus | flag `MISSING_REFERENCE` (e.g. Annexure P-3) |
| Params complete | registry keys present | flag `MISSING_PARAMETER` |

**PM rationale:** reviewers trust a tool that shows its evidence and blocks itself when it can't, more than a tool that's usually right. Grounding checks turn "trust the model" into "check the quote", which is the review a contracts manager can actually do in seconds.

---

## 5. Amendment and corrigendum precedence

**Rules (assumption A9: Appendix B has no order-of-precedence clause, so we assume standard practice and show it in the UI):**
1. A corrigendum amends **only the clauses it names**, and only the words it quotes.
2. Later corrigenda prevail over earlier ones (ordered by number; A12).
3. SCC prevail over GCC (GCC not parsed in MVP).
4. Clause-level relationships (`notwithstanding`, `shall not apply`, `in addition to`) are recorded as typed relationships and **flagged**. They aren't evaluated in law.

**Mechanics:**
- **Parse:** a deterministic parser handles the standard form `In <clause>, the words "<A>" are replaced by "<B>"`. Anything else goes to the LLM, whose output is an `ai`-parsed amendment with status `pending_review`, never auto-applied.
- **Apply:** `<A>` must occur **exactly once** in the target clause. Then a new `ClauseVersion` is created with `created_by_amendment`, and v1 is kept. If `<A>` occurs 0 times the status is `failed_not_found`; more than once, `failed_ambiguous`. Two amendments touching the same text give `conflict`. All of these show on screen with a red banner.
- **Scope guarantee:** only `target_clause_id` is touched. SCC 12.3 contains similar words (`0.5% of the Contract Price per week`) and is **provably unchanged**. This is a dedicated test.
- **Re-extraction:** amended clauses are re-extracted from v2. The obligation cites **both** the clause page and the corrigendum page.

**PM rationale:** a missed or over-applied corrigendum is the exact failure at the handoff we named. Deterministic application gives a guarantee we can state in the submission ("Corr. 2 changes SCC 12.1 only — tested"), which an LLM-only approach can't.

---

## 6. Rule engine (deterministic) [Calc]

All functions are pure, take parameters **from obligations** (not constants), and return `{value, formula, inputs, source_clauses, assumptions, basis_status: approved|draft}`. If any input obligation isn't approved, the result is labelled **"Preview — based on unapproved parameters"**.

### 6.1 Dates (calendar months via `relativedelta`; calendar days; A11)
| Key date | Formula | Source |
|---|---|---|
| PBG due | LOA + 21 days | SCC 4.1 |
| MC milestone due | LOA + 14 months | SCC 12.3 |
| Completion due | LOA + 18 months | SCC 1.4 |
| DLP end | **later of** (FA + 12 m, MC + 18 m), using actual dates if entered, else planned and labelled "planned" | SCC 22.1 |
| PBG validity required | DLP end + 90 days | SCC 4.1 |
| Retention release eligible | after DLP end | SCC 9.1 |
| Claim notice deadline | event date + 14 days | SCC 18.1 |
| Payment due | certification date + 30 days | SCC 9.1 |

### 6.2 Money
| Function | Rule | Labels |
|---|---|---|
| `ld_completion(days_late)` | weeks = ceil(days/7) ("or part thereof"); `min(rate × weeks, cap) × CP` | rate/cap come from the approved SCC 12.1 version, so Corr. 2 flows in |
| `ld_milestone(days_late)` | `rate × weeks × CP`; **no SCC 12.1 cap** (the clause says so) | Always shown with **"SCC 12.3 × 26.1 interaction: legal review"**. No 26.1 cap is applied or asserted |
| `advance_recovery(bills[])` | recovers `advance × (billing inside the 10–80% band) / (70% × CP)` | **A3: pro-rata, the clause is silent.** Shown on every output |
| `advance_interest(...)` | 10% simple p.a. on outstanding balance, actual/365 between bills | **A10: interest basis assumed** |
| `retention(bill)` | 5% × gross bill; cumulative held | SCC 9.1 |
| `wastage_recovery(issued, consumed, rate)` | `max(0, wasted − 2.5% × issued) × 1.5 × rate` | SCC 16.2 |
| `variation_band(delta)` | is \|delta\| ≤ 25% CP; flags "no EOT for variations" | SCC 19.1 |

Contract Price isn't in Appendix B: it's a required input, default ₹100 Cr, **labelled illustrative** (A1).

**PM rationale:** finance won't adopt numbers they can't reproduce. Each result shows its formula and clause, so a billing engineer can check it on a calculator. Tying parameters to approved obligations means the "one system" claim is real: approve a change once, and every number updates.

---

## 7. Risk identification and prioritisation [Calc]

A rule library over obligations, relationships and validation results. Priority is a **transparent table**, not a model score.

| Code | Rule (fires when…) | Appendix B hit | Severity | Routed to |
|---|---|---|---|---|
| R01 AMENDED_FINANCIAL | a financial parameter changed via corrigendum | SCC 12.1 (0.5 → 1%) | High | Contracts manager |
| R02 CAP_INTERACTION | clause disapplies another's cap **and** an aggregate liability cap exists | 12.3 × 12.1 × 26.1 | Critical | **Legal** |
| R03 TIME_BAR | notice obligation with waiver consequence | SCC 18.1 | Critical | Contracts manager → site |
| R04 MISSING_REFERENCE | referenced document not in corpus | Annexure P-3 (14.2) | High | Contracts manager |
| R05 SCOPED_EXCEPTION | `overrides` relationship | 14.2 over 14.1 | Medium | Contracts / procurement |
| R06 ASSUMPTION_REQUIRED | a calculation needs an assumption | 7.2 recovery method | Medium | Finance |
| R07 DEPENDENT_DATE | date depends on unknown actual events | 22.1 → 4.1 → 9.1 | Medium | Treasury |
| R08 COMMERCIAL_CLUSTER | variation without EOT + firm price + LD present | 19.1 + 14.1 + 12.1 | High | Contracts / PM |
| R09 CROSS_CONTRACT | set-off beyond this contract | SCC 25.1 | High | Finance |
| R10 SHORT_DEADLINE | deadline ≤ 30 days from LOA | PBG 21 days | High | Treasury |
| R11 DOWNSTREAM_RESTRICTION | restriction affecting procurement/site | SCC 16.2 | Medium | Procurement, site |
| R12 VALIDATION_FAILURE | any blocked obligation | — | High | Reviewer |

**Severity bands:**
- **Critical:** loss of contractual rights, or exposure not bounded within the clause.
- **High:** ≥ 5% CP, a deadline ≤ 30 days, or a changed financial term.
- **Medium:** timing / cash-flow, or needs an assumption.
- **Low:** informational.

Each risk shows *why* it got its band.

**PM rationale:** an opaque "risk score 87" invites either blind trust or dismissal. A named rule with a clause citation and a routed owner is something a contracts manager can act on, and the list is testable.

---

## 8. Human review and approval

**State machine:** `draft → approved | rejected | needs_legal → approved | rejected`; an edit creates a new draft revision (diff kept).

**Gating rules:**
- An obligation with a blocking validation flag **can't be approved** until it's edited and re-validated.
- An obligation with `requires_role = legal` (R02) needs a reviewer with role Legal. The contracts manager can only send it to legal.
- The rule engine labels any output that depends on non-approved obligations as **preview**.
- Export contains **approved items only**, each with reviewer, timestamp, prompt version and source.
- Every action is an AuditEvent. Reviewer name and role are set in the sidebar (prototype-level identity, not real auth; stated openly).

**What a reviewer checks (shown as a checklist on each card):**
1. Does the highlighted quote say what the summary says?
2. Are the parameters right?
3. Is the version right (amended or not)?
4. Are the flags understood?
5. Who needs to know (consumers)?

**PM rationale:** human-in-the-loop only works if the human's task is small and specific. The system does the reading and arithmetic; the human does judgement on a short card. Role gating encodes "who is allowed to decide what", which is what makes it enterprise-safe.

---

## 9. Screen-by-screen UX (Streamlit)

Persistent **sidebar**: mode badge, provider/model, reviewer name + role, Contract Price (illustrative), LOA date, Save/Load.

```
┌ Sidebar ─────────────┐┌ 1. DOCUMENTS ─────────────────────────────────────────────────┐
│ MODE: ■ DEMO         ││ [Load Appendix B sample]   [Upload PDFs…]                     │
│ reference extractions││ ┌──────────────────┬──────┬───────┬────────┬────────────────┐ │
│ (not model output)   ││ │ Document         │ Type │ Pages │Clauses │ Warnings       │ │
│ Provider: demo       ││ │ appendix_b_scc   │ SCC  │   3   │   14   │ —              │ │
│ Reviewer: Reviewer 1 ││ │ corrigendum_2    │ Corr │   1   │    1   │ —              │ │
│ Role: Contracts Mgr ▾││ └──────────────────┴──────┴───────┴────────┴────────────────┘ │
│ CP ₹ [100 Cr] illus. ││ [Run extraction ▶]   Status: 15/15 clauses processed          │
│ LOA  [2027-01-01]    │└───────────────────────────────────────────────────────────────┘
└──────────────────────┘
┌ 2. CLAUSES & AMENDMENTS ──────────────────────────────────────────────────────────────┐
│ SCC 12.1  Liquidated Damages      p.2   ⚠ AMENDED by Corrigendum No. 2 (p.1)          │
│   v1: …at ~~0.5% of the Contract Price for each week~~ …                              │
│   v2: …at **1% of the Contract Price for each week** …      [applied: deterministic]  │
│ SCC 12.3  Milestone LD            p.2   ✓ not amended (Corr. 2 targets SCC 12.1 only) │
└───────────────────────────────────────────────────────────────────────────────────────┘
┌ 3. OBLIGATION REGISTER (review queue) ────────────────────────────────────────────────┐
│ Filter: [status ▾] [category ▾] [flags ▾]          10 draft · 3 approved · 1 legal    │
│ ID              Category  Summary                    Source         Tag     Status    │
│ OBL-SCC4.1-01   guarantee PBG 10% within 21d of LOA  SCC 4.1 p.1    [AI]    draft     │
│ OBL-SCC12.1-01  ld        LD 1%/wk, cap 10%          SCC12.1 p.2+C2 [Human] approved  │
│ OBL-SCC12.3-01  ld        Milestone LD 0.5%/wk       SCC12.3 p.2    [AI]    ⚖ legal   │
│ ─ Detail ──────────────────────────────────────────────────────────────────────────── │
│ Quote:  "...recover liquidated damages at ‹1% of the Contract Price for each week›…"  │
│ Checks: ✓ quote found  ✓ numbers grounded  ✓ refs resolved  ✓ params complete         │
│ Params: rate 1.0% · per week · round up · cap 10% CP     Consumers: planning, billing │
│ Flags:  R01 Amended financial term (0.5% → 1%)                                        │
│ [Approve]  [Edit]  [Reject]  [Send to Legal]   Comment: [__________________]          │
└───────────────────────────────────────────────────────────────────────────────────────┘
┌ 4. DATES & MONEY  [Calc] ─────────────────────────────────────────────────────────────┐
│ Actual MC [ ]  Actual FA [ ]   (blank = planned dates used, labelled "planned")       │
│ Key date            Date        Formula                       Source      Basis       │
│ PBG due             2027-01-22  LOA + 21 d                    SCC 4.1     approved    │
│ DLP end (planned)   2029-09-01  later of FA+12m, MC+18m       SCC 22.1    preview ⚠   │
│ LD scenario: completion [6] wks late → ₹6.00 Cr (6% CP; cap 10% at wk 10)  illustrative│
│ Milestone: MC [8] wks late → ₹4.00 Cr  ⚖ no SCC 12.1 cap; 26.1 interaction: legal     │
│ Advance recovery schedule (A3 pro-rata — assumption, clause silent)   [table]         │
└───────────────────────────────────────────────────────────────────────────────────────┘
┌ 5. RISKS ─────────────────────────────────────────────────────────────────────────────┐
│ CRIT R02 Cap interaction 12.3×12.1×26.1   why: cap disapplied + aggregate cap exists │
│          → Legal  [Acknowledge] [Sent to legal]                                       │
│ CRIT R03 14-day claim notice, deemed waived (SCC 18.1) → route to site engineers      │
│ HIGH R01 LD rate amended by Corr. 2 · HIGH R04 Annexure P-3 missing · …               │
└───────────────────────────────────────────────────────────────────────────────────────┘
┌ 6. AUDIT & EXPORT ────────────────────────────────────────────────────────────────────┐
│ Audit log (who/when/what/before→after) · [Export approved register JSON] [CSV]        │
│ "What this run could not do": unsegmented text, failed amendments, blocked items      │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

**PM rationale for the flow:** it mirrors the real handoff sequence: receive documents, see what changed, approve obligations, see dates and money, act on risks, hand over. Screen 6's "could not do" list makes failure visible by design, which is also Part 3's "show where it fails".

---

## 10. Provider-agnostic LLM and demo mode

```python
class LLMProvider(Protocol):
    name: str; model: str
    def complete_json(self, system: str, user: str, schema: dict) -> dict: ...
```

| Provider | Selection | Notes |
|---|---|---|
| `demo` | default when no key, or `LLM_PROVIDER=demo` | Returns **hand-authored reference extractions** keyed by `(clause_id, sha256(text))`. **Unknown or changed text → no output + "not available in demo mode"** (never fabricates). UI badge: *"Demo: reference extractions, not model output."* |
| `groq` | `LLM_PROVIDER=groq`, `GROQ_API_KEY`, `GROQ_MODEL` | OpenAI-compatible chat completions, JSON response format, temperature 0 |
| `gemini` | `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, `GEMINI_MODEL` | `generateContent` with JSON MIME type, temperature 0 |

Model names are configurable, not hard-coded assumptions about what's current. Common behaviour in `base.py`: timeout, 3× exponential backoff on 429/5xx, one repair retry on invalid JSON, then `extraction_failed`. A live-mode failure **never** silently falls back to demo data.

**Honesty constraint for the submission:** demo mode shows the *pipeline* (segmentation, amendment, validation, calculation, review). It doesn't show *model accuracy*. Accuracy claims will only be made from actual live runs scored against the gold set. If we don't run them, we won't claim them.

**PM rationale:** reviewers must be able to run it in two minutes with no key and no cost. Hidden fallback would make results untrustworthy, so mode is always visible.

---

## 11. Sample structured outputs (target shapes; values derived from Appendix B)

**SCC 12.1 after Corrigendum No. 2**
```json
{
  "obligation_id": "OBL-SCC12.1-01",
  "clause_id": "SCC 12.1", "clause_version": 2,
  "category": "ld", "obligation_type": "rate_rule",
  "obligated_party": "Contractor", "beneficiary": "Owner",
  "summary": "LD for delay to completion beyond the Time for Completion.",
  "trigger": {"event": "completion_delay", "reference": "SCC 1.4"},
  "parameters": {"rate_pct": 1.0, "rate_basis": "contract_price", "period": "week",
                 "part_period_rounding": "up", "cap_pct": 10.0, "cap_basis": "contract_price"},
  "evidence": {"doc_id": "appendix_b_scc", "page": 2,
               "quote": "the Owner shall recover liquidated damages at 1% of the Contract Price for each week of delay or part thereof, subject to a maximum of 10% of the Contract Price"},
  "amendment_evidence": [{"amend_id": "AMD-C2-01", "source": "Corrigendum No. 2", "doc_id": "corrigendum_2", "page": 1,
                          "old_text": "0.5% of the Contract Price for each week",
                          "new_text": "1% of the Contract Price for each week", "parsed_by": "deterministic"}],
  "provenance": {"origin": "demo_reference", "prompt_version": "extract-v1"},
  "validation": {"schema_ok": true, "quote_found": true, "numbers_grounded": true, "refs_resolved": true},
  "flags": [{"code": "R01", "severity": "high", "message": "Rate amended 0.5% → 1% by Corrigendum No. 2", "requires_role": "contracts_manager"}],
  "consumers": ["planning", "billing"],
  "review": {"status": "draft"}
}
```

**SCC 12.3 (not amended; legal flag)**
```json
{
  "obligation_id": "OBL-SCC12.3-01", "clause_id": "SCC 12.3", "clause_version": 1,
  "category": "ld", "obligation_type": "rate_rule",
  "summary": "Milestone LD for delay to mechanical completion of the three bullets (14 months from LOA).",
  "parameters": {"rate_pct": 0.5, "rate_basis": "contract_price", "period": "week", "part_period_rounding": "not_stated"},
  "relationships": [{"type": "in_addition_to", "target": "SCC 12.1"},
                    {"type": "disapplies", "target": "SCC 12.1", "scope": "ceiling"}],
  "flags": [{"code": "R02", "severity": "critical",
             "message": "SCC 12.1 ceiling disapplied; interaction with SCC 26.1 aggregate cap requires legal review. No interpretation asserted.",
             "requires_role": "legal"}],
  "review": {"status": "needs_legal"}
}
```
Note: SCC 12.3 doesn't say "or part thereof". The demo extraction records `part_period_rounding: "not_stated"`, and the calculator then asks the reviewer to choose (default round up, labelled). This is another place where a human, not code, makes the interpretation.

**SCC 18.1** → `category: notice, parameters: {days: 14, from_event: "event giving rise to claim", recipient: "Engineer-in-Charge", consequence: "deemed waived"}`, flag R03 (Critical), consumers: site, billing.

**SCC 7.2** → `category: advance, parameters: {max_pct: 10, interest_pct_pa: 10, interest_type: "simple", recovery_start_pct: 10, recovery_end_pct: 80}`, flag R06 *"recovery method not stated; pro-rata assumed (A3)"*.

**Key-date output** (LOA 2027-01-01, planned dates, illustrative)
```json
[{"name": "PBG due", "date": "2027-01-22", "formula": "LOA + 21 days", "source_clauses": ["SCC 4.1"], "kind": "computed"},
 {"name": "MC due", "date": "2028-03-01", "formula": "LOA + 14 months", "source_clauses": ["SCC 12.3"]},
 {"name": "Completion due", "date": "2028-07-01", "formula": "LOA + 18 months", "source_clauses": ["SCC 1.4"]},
 {"name": "DLP end (planned)", "date": "2029-09-01", "formula": "later of FA+12m (2029-07-01), MC+18m (2029-09-01)",
  "source_clauses": ["SCC 22.1"], "assumptions": ["FA assumed = completion due; MC = MC due (planned, not actual)"]},
 {"name": "PBG validity required to", "date": "2029-11-30", "formula": "DLP end + 90 days", "source_clauses": ["SCC 4.1", "SCC 22.1"]}]
```

**Risk output**
```json
{"risk_id": "RSK-002", "rule_code": "R02", "severity": "critical", "title": "Milestone LD outside SCC 12.1 ceiling",
 "rationale": "SCC 12.3 states the SCC 12.1 ceiling shall not apply; SCC 26.1 sets an aggregate liability cap of 100% CP. Whether 26.1 bounds 12.3 is not determined by this tool.",
 "clauses": ["SCC 12.3", "SCC 12.1", "SCC 26.1"], "requires_role": "legal", "status": "open"}
```

---

## 12. Error handling and failure scenarios

| # | Scenario | Detection | Behaviour |
|---|---|---|---|
| E1 | Scanned / image-only page | page has no text layer | Document warning; page listed under "could not do"; OCR out of MVP scope |
| E2 | Unknown clause numbering (e.g. "Clause 12(a)") | no heading matches | `UNSEGMENTED` block, warning; never dropped silently |
| E3 | LLM timeout / 429 / 5xx | HTTP errors | Backoff ×3 → `extraction_failed` on that clause; others continue |
| E4 | Invalid JSON / schema | Pydantic | One repair retry → `extraction_failed` |
| E5 | Invented quote | quote not in clause text | `UNGROUNDED_QUOTE`, approval blocked |
| E6 | Invented or wrong number | number not in text | `UNGROUNDED_NUMBER`, approval blocked |
| E7 | Corrigendum in non-standard wording | parser no match | LLM-parsed amendment, `pending_review`, not applied until approved |
| E8 | Amendment text not found / found twice | exact-match count ≠ 1 | `failed_not_found` / `failed_ambiguous`, red banner, original kept |
| E9 | Two amendments to the same words | overlap check | `conflict`, both shown, human chooses |
| E10 | Referenced annexure missing | ref resolution | `MISSING_REFERENCE` (P-3); 14.2 can't be calculated |
| E11 | Calculation with unapproved inputs | basis check | "Preview" label |
| E12 | Missing CP / LOA / actual dates | input check | Calculation shows what's missing; planned dates labelled |
| E13 | Demo mode on a non-sample document | fixture hash miss | "Not available in demo mode: set a provider key", no fabricated output |
| E14 | Month-end date arithmetic (LOA 31 Jan + 1 month) | rule | relativedelta → 28/29 Feb; assumption A11 shown |

**Known limitations to demonstrate in Phase 5** (planned, results not yet known): reworded corrigendum (E7/E8), an image-only page (E1), odd numbering (E2), missing Annexure P-3 (E10), assumption-dependent calculations (7.2, 12.3 rounding), and, in live mode only, implied obligations the model may miss (e.g. SCC 16.2 "shall account for" → a reconciliation duty).

---

## 13. Test plan (pytest; written in Phase 4, results reported only after running)

| Area | Key cases |
|---|---|
| Segmentation | 14 SCC clauses + Corrigendum No. 2 found, correct IDs and pages; unsegmented text kept |
| Amendment | Corr. 2 → SCC 12.1 v2 contains "1% … for each week"; **SCC 12.3 text byte-identical**; v1 retained; not-found and ambiguous cases fail loudly |
| Grounding | fake quote blocked; fake number blocked; Annexure P-3 flagged |
| LD | 1 day → 1 week; 7 → 1; 8 → 2; 6 weeks → 6% CP; 12 weeks → capped at 10%; uses v2 rate only after approval path; 12.3 not capped and carries legal flag |
| Dates | values in §11; month-end case; actual dates override planned |
| Money | advance recovery sums to the advance, starts at 10%, ends at 80%, A3 label present; retention 5%; wastage threshold 2.5% × 1.5 |
| Review | legal-flag item can't be approved by contracts manager; blocked item can't be approved; edits audited; export = approved only |
| Providers | Groq/Gemini request build and response parse with mocked HTTP (no network in tests); demo returns nothing for unknown text |
| Risks | expected rule codes fire on Appendix B (R01–R04, R06–R11) |

Gold set: `tests/gold/appendix_b_gold.json` (hand-authored expected key fields). **Caveat:** demo fixtures and gold are written by the same author, so demo-mode "accuracy" is meaningless and won't be reported. The gold set is for scoring live runs.

---

## 14. Key design decisions — PM rationale (summary)

| Decision | Why, from a PM's view |
|---|---|
| Typed register, not a summary | Downstream teams act on records (dates, amounts, owners), not paragraphs. This is the shared-data foundation from Part 2 |
| Deterministic segmentation + amendment | The two places where silent error is most expensive and most checkable. A guarantee beats a probability |
| LLM only for interpretation, always draft | Uses AI where it adds value and keeps accountability with people |
| Grounding validation | Changes the reviewer's job from "re-read the contract" to "confirm this quote", so review is fast enough to actually happen |
| Rule-based risk list | Explainable, testable, routable. Avoids an opaque score nobody acts on |
| Role-gated approval + audit | Matches how contract decisions are really authorised. Makes the prototype credible as an enterprise product |
| Visible demo mode, no silent fallback | Runnable by any reviewer for free, without overstating what the model does |
| Pages and failure list built into the UI | "Show where it fails" isn't a slide; it's a screen |
| Strict MoSCoW scope | Fits the brief's time budget. Depth on the trap cases beats breadth |

## Assumptions added in this phase
- **A9** No order-of-precedence clause given; standard practice assumed (corrigenda amend named clauses; later prevails; SCC over GCC).
- **A10** Advance interest: simple, on outstanding balance, actual/365 between bills.
- **A11** "Months" = calendar months (relativedelta); "days" = calendar days.
- **A12** Corrigenda ordered by number (issue dates are relative in Appendix B).
- **A13** Sample PDFs reproduce Appendix B text verbatim, split into a contract document and a separate corrigendum document. Page numbers refer to these generated PDFs. The original assignment PDF can also be uploaded, in which case pages 3–4 are cited.
- **A14** Reviewer identity is a sidebar selection (prototype), not authentication.

## Open questions for you
1. **SCC 12.3 rounding:** the clause lacks "or part thereof". Is the proposed "reviewer chooses, default round-up, labelled" behaviour acceptable?
2. **Sample layout:** OK to generate our own two PDFs (contract + separate corrigendum) rather than committing the assignment PDF to a public repo?
3. **Scope:** is the Must/Should/Could split right for the time budget? I'd build all Musts and the Should items (live providers, risk rules, export) before anything else.
