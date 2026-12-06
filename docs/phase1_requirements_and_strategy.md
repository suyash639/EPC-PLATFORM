# Phase 1 — Requirements Analysis & Strategy Validation

Source of truth: `~/Downloads/Take-home assignment (basic) Product Manager, EPC Platform.pdf` (4 pages, read in full).

## 1. Requirements checklist (from the PDF, nothing added)

| # | Requirement | Where | Weight |
|---|---|---|---|
| R1 | Table, 8 rows (one per stage) × 4 columns: roles; inputs→outputs (docs, data, approvals); biggest pain; where AI/automation helps **or why it shouldn't** | Part 1 | 30% |
| R2 | A few lines: which handoff loses the most information, and what breaks downstream | Part 1 | |
| R3 | Three opportunities, from any stage. Each: problem + who has it; value (time/money/risk) **with rough estimate and how derived**; effort + main risk; how we'd know it worked | Part 2 | 40% |
| R4 | What was deliberately left for later, and why | Part 2 | |
| R5 | What data the stages must share to be one system, and what to set up first | Part 2 | |
| R6 | Small working version of one pick (script / notebook / clickable mock-up), on made-up data or Appendix B | Part 3 | 30% |
| R7 | Show it working on a few examples | Part 3 | |
| R8 | Show where it fails, and what you'd change | Part 3 | |
| R9 | Explain how a person checks the output before anyone relies on it | Part 3 | |
| R10 | One document, ≤ 4 pages, plus a link (GitHub/Colab/etc.) | Brief | |
| R11 | State the tools/LLMs/AI assistants used | Brief | |
| R12 | Write down assumptions and keep going | Brief | |
| R13 | ~3–4 h of effort, stop at 5; reviewers value reasoning over polish | Brief | |
| R14 | Deadline: 3 days after receipt; send to the address in the PDF | Brief | |

Reviewer rubric signals to optimise for: *"honest about where AI doesn't fit"*, *"a real handoff problem named"*, *"a way to measure each"*, *"cuts explained"*, *"tested, and shows where it fails"*.

## 2. What Appendix B is really testing (traps planted in the sample clauses)

These clauses aren't neutral sample data. Each one tests whether a tool or a reader would silently get something wrong:

| Clause(s) | Trap | Correct handling |
|---|---|---|
| Corrigendum 2 → SCC 12.1 | LD rate changes from 0.5% to **1%**/week. The 10% cap is unchanged, so the cap is now hit in 10 weeks instead of 20 | Apply the amendment, keep both versions, and cite both sources |
| Corrigendum 2 vs SCC 12.3 | 12.3 also says 0.5%, but in different words ("per week" vs "for each week"). The corrigendum amends **only 12.1** | Don't spread the amendment to 12.3. A naive "replace 0.5% → 1%" would get this wrong |
| SCC 12.3 vs 12.1 vs 26.1 | Milestone LD is "in addition to" 12.1 and outside its 10% ceiling. Whether the 100% aggregate cap in 26.1 bounds it is a legal question | Flag the interaction for legal review. No interpretation is asserted |
| SCC 14.1 vs 14.2 | Firm price (14.1) vs plate price variation (14.2, "notwithstanding"). 14.2 is narrow: plates for the bullets only, owner-caused delay only | Model as a rule plus a scoped exception. Flag that **Annexure P-3 is referenced but missing** |
| SCC 12.1 | "each week of delay **or part thereof**" | Round up: LD weeks = ceil(days / 7). Deterministic, so Python does it, not the LLM |
| SCC 22.1 → 4.1 → 9.1 | DLP = later of (final acceptance + 12 months, mechanical completion + 18 months). PBG validity = DLP end + 90 days. Retention is released after the DLP | Chain of dependent dates. Computed by the rule engine; recomputed when actual dates change |
| SCC 7.2 | Mobilisation advance is recovered between 10% and 80% cumulative billing, but the per-bill **method isn't stated** (pro-rata assumed). Interest is 10% simple | Calculate with a labelled assumption and route it to a human |
| SCC 18.1 | 14-day claim notice, **otherwise waived** | Time-bar obligation: needs an event trigger, not a fixed date |
| SCC 19.1 + 14.1 + 12.1 | Up to ±25% scope change at contract rates, **no extension of time**, firm price, now higher LD | Combined commercial risk. Flag it as a cluster |
| SCC 16.2 | Owner supplies pipes ≥ 8"; wastage over 2.5% is recovered at 1.5× | Downstream: procurement must **not** buy these, and site must reconcile material |
| SCC 25.1 | Owner can set off dues across **other** contracts | Billing risk invisible inside one project. Flag it |
| SCC 1.4 | Progressive site handover | Evidence source for owner-delay EOT claims (links to 18.1) |

**Illustrative impact** (assumed Contract Price ₹100 Cr, for illustration only). Illustrative SCC 12.1 exposure for a 6-week overall delay is ₹3 Cr under the original text and **₹6 Cr after Corrigendum 2**. This is exposure arithmetic, not an amount actually payable (that depends on EOTs, the facts and enforcement). A team that misses the corrigendum under-states exposure by ₹3 Cr.

## 3. Independent evaluation of the proposed product direction

**Hypothesis given:** (1) Contract Intelligence Engine, (2) Procurement Compliance Checker, (3) Billing & Claims Intelligence. Prototype #1.

**Verdict: keep #1, tighten #3 into two sharper products, and move #2 to "later".**

| Proposed | Assessment |
|---|---|
| 1. Contract Intelligence Engine | **Keep. Build this.** It fixes the worst handoff (tender team → execution teams) and it creates the **shared obligation register** that every later product reads, which directly answers R5 (shared data). Appendix B gives a ready, trap-rich test set. |
| 2. Procurement Compliance Checker | **Move to later.** Real pain, but it depends on messy ERP/PO and vendor data we don't have, and its contract-derived rules (16.2 owner-supplied items, 14.2 PV scope) come *from* #1 anyway. It's a natural phase-2 consumer of the register. |
| 3. Billing & Claims Intelligence | **Too broad. Split it.** "Claims" and "billing" have different users, data and risks. |

**Recommended three:**

1. **Contract Obligation Register** (Stages 1–2 → all). The LLM extracts clauses into typed obligations (deadline, payment term, LD, guarantee, notice, restriction). Each obligation has a source clause and page, corrigenda are applied with version history, and conflicts are flagged, not resolved. Python computes dates and amounts. A contracts manager approves each obligation before it reaches other teams. **This is the prototype.**
2. **Claim Notice Guard** (Stage 6 → 8). Site hindrance and delay events (daily progress reports, hindrance register) start a 14-day notice clock under SCC 18.1, with a pre-filled notice draft for a human to send. This is the most clear-cut money leak in the sample: a valid claim lost on a technicality. It's easy to measure (notices sent in time vs events logged).
3. **Running-Bill Deduction Check** (Stage 8). A mostly deterministic check of each client-certified RA bill against the register: retention 5%, mobilisation advance recovery and interest, owner-material wastage recovery, LD deductions, and the 30-day payment clock. The AI role is small on purpose. This is where the rubric's "honest about where AI doesn't fit" gets shown in practice.

Why this set is stronger: one foundation plus two consumers of it, so it reads as one system rather than three tools. It covers the exact downstream breakages the brief cites ("what billing can claim"). There's a deliberate range of AI-heavy, AI-assisted and deterministic. Each has a crisp metric.

Candidates considered and deferred (for R4): procurement checker (above); engineering drawing-revision vs PO mismatch (high value, needs document-control system integration); fabrication QA dossier / commissioning handover pack compilation (good AI fit, but lower money-at-risk per hour of build); bid/no-bid scoring (judgement-heavy, low data, AI would be over-trusted).

## 4. Proposed six phases

| Phase | Output | Maps to |
|---|---|---|
| 1. Requirements & strategy (this) | This file | All |
| 2. Process map | 8-stage table, AI-fit/AI-unfit per stage, handoff analysis | R1, R2 |
| 3. Prioritisation | 3 opportunities with value maths, effort/risk, metrics; cuts; shared data model and first set-up | R3–R5 |
| 4. Prototype design | Obligation schema, LLM/rule/human split, test cases (incl. the traps above), failure cases, UI flow | R6–R9 |
| 5. Build & test | Streamlit app, PDF ingest, LLM extraction (JSON), rule engine, review/approve screen, pytest suite, GitHub repo | R6–R9 |
| 6. Document & verify | 4-page submission; check that every claim in it matches the code and tests; tools disclosure | R10–R13 |

## 5. Assumptions (labelled)

- A1. "Contract Price" values in any example are illustrative (₹100 Cr default), not company data.
- A2. The fictional LPG terminal clauses are representative of Indian PSU-style EPC tenders (LOA, Engineer-in-Charge, RA bills).
- A3. Mobilisation advance recovery is pro-rata across the 10%–80% billing band (the clause is silent).
- A4. Value estimates in Part 2 will be order-of-magnitude, derived from stated drivers (contract value, LD rate, claim frequency), not benchmarks.

## 6. Unresolved issues / decisions needed

1. **LLM provider and key.** A live LLM call needs an API key. I propose live mode when a key is present, plus a **recorded-response mode** (clearly labelled) so reviewers can run the demo and tests without a key.
2. **Hosting.** GitHub repo only, or also a hosted Streamlit Community Cloud link? Hosting needs a public repo.
3. **Time budget.** The brief says stop at 5 hours. Should the prototype stay scoped to what's believable in that time, with the document stating honestly that AI assistants were used?
4. **Deadline.** When did you receive the assignment? I'll plan around the 3-day window.
5. **Document format.** Word/PDF (needed for the 4-page check and for emailing)?
