# Phase 2 — Process Map (Part 1) and Prioritisation (Part 2)

Status: draft for approval. This is the long form. The final 4-page submission will compress it (Phase 6).
Labels used: **[A#]** = assumption, **[Clause]** = derived from Appendix B text, **[Illustrative]** = example numbers, not company data.
Output provenance used throughout: **[AI]** = model-generated interpretation (always draft), **[Calc]** = deterministic calculation from approved inputs, **[Human]** = decision approved by a named person. Nothing is treated as contractual until it is [Human].

---

## PART 1 — The whole process

### 1.1 Eight-stage map

| Stage | Who does the work (roles) | In → Out (documents, data, approvals) | Biggest expected pain | AI / automation: where it helps, and where it shouldn't |
|---|---|---|---|---|
| **1. Tender & bid** | Bid manager, estimators, discipline engineers (process, mechanical, civil, E&I), contracts/legal, procurement (budget quotes), finance (BG limits), management (bid/no-bid) | **In:** ITB, GCC/SCC, technical specs, BOQ/price schedule, drawings, **corrigenda**, pre-bid clarifications, vendor budget quotes. **Out:** bid/no-bid decision, cost estimate, risk register, deviation list, technical + commercial offer, bid security | Thousands of pages read in a few weeks by a team that will not run the project. Late corrigenda (Corr. 2 arrived 10 days before bid due) may not reach the estimate. Risk pricing depends on who read which clause | **Helps:** clause extraction with citations, corrigendum-to-clause diff, compliance matrix draft, risk flags against a checklist. **Shouldn't:** the bid/no-bid decision and final price. These are commercial judgements that depend on strategy, competition and capacity, which no document contains, and someone must be accountable for them |
| **2. Contract award** | Contracts manager, project manager, legal, treasury (bank guarantees), planning | **In:** LOA, signed contract incl. agreed deviations and corrigenda, bid assumptions. **Out:** Performance BG (21 days, SCC 4.1), advance BG (SCC 7.2), insurances, baseline schedule and milestones, kick-off, **obligation register** (often a spreadsheet, if it exists at all) | Obligations stay in PDFs and in the bid team's heads. Short deadlines (21-day PBG) and time-bars (14-day claim notice) aren't turned into anyone's task. The gap between bid assumptions and the signed contract goes unrecorded | **Helps:** extracting typed obligations with source clause and page, computing dates and amounts (deterministic), routing each item to an owner. **Shouldn't:** deciding the legal interpretation of conflicting clauses. That stays with contracts/legal, and the system only flags the conflict |
| **3. Engineering** | Engineering manager, discipline engineers, designers, document controller; client's reviewer / PMC | **In:** specs, FEED/basic design, codes, vendor data. **Out:** P&IDs, datasheets, drawings, MTOs, purchase requisitions, client review codes (approved / approved-with-comments / rejected), AFC drawings, document register | Repeated client comment cycles delay AFC. Late MTO changes force procurement to re-buy. Revision confusion: the shop or site works from a superseded drawing | **Helps:** tracking review comments and turnaround, revision-consistency checks between register, requisition and PO, spec-vs-datasheet mismatch flags. **Shouldn't:** design calculations or code sign-off for pressure equipment. These are safety-critical and need a qualified engineer's sign-off |
| **4. Procurement** | Procurement manager, buyers, expediters, inspection engineers / third-party inspectors, logistics; vendors | **In:** requisitions/MTOs, client-approved vendor list, specs, budget, **contract restrictions** (owner-supplied items SCC 16.2, price-variation scope SCC 14.2). **Out:** enquiries, technical and commercial bid evaluations, POs, vendor drawings, inspection release notes, shipping documents, site receipts | Buying items the owner supplies (≥ 8" pipe). Ordering on unapproved drawing revisions. Delivery slips found late. Plate-price evidence for the narrow SCC 14.2 exception isn't captured | **Helps:** drafting bid-evaluation comparisons, reading vendor documents, delivery-risk alerts from expediting reports, checking requisitions against contract restrictions. **Shouldn't:** awarding POs or choosing vendors. These need commercial, ethical and audit accountability |
| **5. Shop fabrication** | Shop manager, fabrication planners, welders, QA/QC inspectors, NDT technicians, client / third-party inspectors | **In:** AFC drawings, plates and material certificates, weld procedures and qualifications, quality/inspection plan with hold points. **Out:** fabricated vessels/bullets, NDT and radiography reports, hydrotest certificates, manufacturing data record (MDR), dispatch release | Waiting for client inspectors at hold points. Rework from drawing revision mismatch. The MDR is assembled at the end, so a missing certificate delays dispatch and, later, handover | **Helps:** MDR completeness checks against the inspection plan, hold-point scheduling and notification. **Shouldn't:** accepting or rejecting welds or interpreting NDT results. That's code-governed, done by certified people, and safety-critical |
| **6. Site construction** | Construction manager, site/area engineers, subcontractors, HSE officer, planner, QA/QC, stores | **In:** AFC drawings, materials incl. owner-supplied pipe, work fronts (handed over progressively, SCC 1.4), subcontracts, permits. **Out:** installed works, daily progress reports (DPR), **hindrance register**, joint measurement records, material reconciliation, safety records | Hindrances (late work fronts, late owner material, late approvals) are recorded in DPRs but **not notified within 14 days**, so the claim or EOT may be deemed waived under SCC 18.1 (legal consequence depends on facts). Measurement disputes. Owner-material wastage over 2.5% is charged at 1.5× (SCC 16.2) | **Helps:** reading DPR/hindrance entries for potential claim events and starting notice clocks; material reconciliation against the 2.5% allowance. **Shouldn't:** permit-to-work, lifting or other safety-critical go/no-go decisions |
| **7. Commissioning** | Commissioning manager, pre-commissioning engineers, vendor specialists, client operations, QA | **In:** mechanically complete systems, punch lists, test procedures, vendor manuals. **Out:** **mechanical completion certificate** (milestone LD SCC 12.3; DLP option SCC 22.1), punch-list closure, performance tests, handover dossier, **final acceptance** | Punch lists live in spreadsheets. An incomplete handover dossier delays final acceptance, which delays the DLP end, which delays retention and PBG release. MC/FA dates aren't fed back to commercial | **Helps:** dossier completeness checks, punch-list de-duplication and ageing, pushing actual MC/FA dates into the date engine. **Shouldn't:** deciding that a system is safe to introduce hydrocarbons into (LPG). That's a statutory and safety sign-off by competent persons |
| **8. Billing & closeout** | Billing engineer / quantity surveyor, contracts manager, claims specialist, finance (receivables, treasury); client's Engineer-in-Charge | **In:** measurements, milestone certificates, contract rates, variations (SCC 19.1), claim notices, LD and recoveries. **Out:** RA bills, certified payments, variation and claim submissions, EOT applications, final bill, retention release (SCC 9.1), BG release, no-claim certificate | Certified deductions not checked line by line (5% retention, advance recovery and interest, wastage recovery, LD, **cross-contract set-off SCC 25.1**). Claims rejected as time-barred. Retention and BGs released late because nobody tracks the DLP end. BG commission keeps running | **Helps:** an LLM drafts claims from logged evidence; Python recomputes each deduction from approved contract rules. **Shouldn't:** an LLM producing payable amounts. Money is calculated by deterministic code from approved inputs, and a human releases it |

### 1.2 The handoff where information is lost most often

**Tender & bid → Contract award (the bid team hands over to the project team).**

The people who read every clause and corrigendum are the bid team, and they move on to the next tender. What they hand over is usually the signed PDF, the estimate and a kick-off presentation. Nothing turns clauses into owned, dated obligations. What breaks downstream, using Appendix B:

- **Billing / site → LD exposure:** Corrigendum 2 doubles LD under SCC 12.1 to 1%/week, so the 10% cap is reached in 10 weeks, not 20. A schedule team still planning against 0.5% under-values every week of float. **[Illustrative SCC 12.1 exposure, CP ₹100 Cr; not an amount actually payable]** 6 weeks late = ₹6 Cr of exposure, not ₹3 Cr.
- **Site → billing (what billing can claim):** *Contractual requirement:* SCC 18.1 requires written notice within 14 days and says an un-notified claim "shall be deemed waived". If site engineers don't know this, owner-caused delays (e.g. late work fronts under SCC 1.4) aren't notified. *Possible consequence:* the contractor loses the contractual basis for EOT or extra payment, which can leave it exposed to LD for delay it didn't cause. Whether a time-bar is enforced, and what follows, is a legal question that depends on the facts. The product secures the notice; it doesn't predict the legal outcome.
- **Procurement (what procurement can buy):** SCC 16.2 makes ≥ 8" pipe owner-supplied. A requisition raised from the MTO without this flag buys material twice. SCC 14.2 price variation applies only to bullet plates and only for owner-attributable delay, so procurement must record dates and evidence on the plate POs or the exception can't be used.
- **Treasury / closeout:** PBG validity (SCC 4.1) = DLP end + 90 days, and the DLP (SCC 22.1) is the later of FA + 12 months or MC + 18 months. With dates unmanaged, BGs are either extended in a panic or kept (and paid for) longer than needed. Retention (SCC 9.1) release is delayed the same way.

---

## PART 2 — Where to start

### 2.1 The platform frame

One connected platform. Product 1 creates the shared contract record that products 2 and 3 consume:

```
Contract docs + corrigenda ──► [1] Contract Obligation Register ──► approved obligations, rules, key dates
                                         │ (human-approved)
              site events (DPR/hindrance)┼──► [2] Claim Notice Guard ──► notice clocks + draft notices
               certified RA bills ───────┴──► [3] Running-Bill Deduction Check ──► discrepancy list
```

### 2.2 The three picks

#### Pick 1 — Contract Obligation Register (Contract Intelligence Engine) — *the prototype*

- **Problem / who:** The contracts manager and project manager have no reliable, owned list of what the contract requires, with amendments applied. Downstream, planners, buyers, site engineers and billing engineers act without knowing the relevant clause.
- **Value and how derived:**
  - *Risk reduced (money at stake, from contract text):* **[Calc on clause text + illustrative CP ₹100 Cr; exposure, not an amount payable]** Missing Corrigendum 2 under-states SCC 12.1 exposure by ₹0.5 Cr per week of delay, peaking at ₹5 Cr at week 10 (amended cap reached) and narrowing to zero at week 20 (original cap reached). Milestone LD (SCC 12.3, 0.5%/week, "in addition to" 12.1 and outside its ceiling) is a separate exposure. Its interaction with the SCC 26.1 aggregate cap is **flagged for legal review**, not interpreted.
  - *Time saved:* **[A5]** We assume building a cited register by hand takes a contracts manager several days per contract. The pilot will baseline this first. Our target is to cut time-to-approved-register by at least half, while keeping human review of every obligation. We don't claim a saving until it's measured.
- **Effort / main risk:** **[A6]** Medium: about 2 engineers × 6–8 weeks to a pilot-grade version (ingestion, extraction, rule engine, review UI). *Main risk:* a confidently wrong extraction (e.g. spreading Corr. 2 to SCC 12.3) that someone relies on. *Mitigations:* every obligation carries source clause and page; amendments are applied as explicit, traceable operations; conflicts are flagged, never resolved; nothing is "approved" without a named reviewer; and the gold test set includes the Appendix B traps.
- **How we'd know it worked:** recall and precision against a lawyer-built gold register (target: no missed financial or time-bar obligations); 100% of obligations with a source clause and page; corrigendum handling correct on the test set; time from LOA to approved register; number of downstream teams using register items (adoption).

#### Pick 2 — Claim Notice Guard

- **Problem / who:** Site and planning engineers record hindrances but don't know which ones create a claim or EOT right, or that the notice deadline is 14 days (SCC 18.1). The contracts manager finds out when the claim is rejected as waived.
- **Value and how derived:** **[Clause + Illustrative CP ₹100 Cr]** **[Illustrative exposure]** Each week of owner-caused delay that is properly notified **and** granted as EOT removes up to 1% of CP = ₹1 Cr/week of SCC 12.1 exposure as amended. A missed notice doesn't automatically mean LD is paid. It means the contractual right to EOT or payment may be deemed waived (SCC 18.1), which weakens the contractor's position. Actual outcomes depend on facts, negotiation and law. The number of notifiable events per project is unknown **[A7]**, so we'll baseline it from historic hindrance registers.
- **Effort / main risk:** **[A6]** Medium-low once Pick 1 exists: it reads the approved notice rule from the register and adds event intake, classification and a clock. *Main risk:* false negatives (a real event not flagged) and alert fatigue from false positives. Inputs are messy free-text DPRs. *Mitigation:* when unsure, flag it (tuned for high recall), with one-click dismissal by the contracts manager. The clock is deterministic and the notice is sent by a human.
- **How we'd know it worked:** % of qualifying events notified within 14 days (target 100%); median days from event to notice; number of claims rejected as time-barred (target 0); false-positive rate per week (adoption guardrail).

#### Pick 3 — Running-Bill Deduction Check

- **Problem / who:** The billing engineer and finance receive RA bills certified by the Engineer-in-Charge with deductions (retention, advance recovery and interest, wastage, LD, cross-contract set-off) that are hard to verify by hand.
- **Value and how derived:** **[Clause + Illustrative CP ₹100 Cr]** Cash held or recovered under the contract is large: ₹5 Cr retention (5%); a ₹10 Cr mobilisation advance recovered at ≈ 14.3% of each rupee billed between ₹10 Cr and ₹80 Cr of cumulative billing (1/7 of each rupee in a ₹70 Cr band), **[A3] assuming pro-rata recovery, which the clause does not state**; plus interest. The error rate in certified deductions is unknown **[A8]**, so value = discrepancies found × amount, measured in the pilot, not assumed. Secondary value: tracking the 30-day payment clock (SCC 9.1).
- **Effort / main risk:** **[A6]** Low-medium: mostly deterministic Python over approved register rules; AI only reads certificate PDFs into fields. *Main risk:* our own interpretation is wrong (e.g. the recovery method) and we dispute a correct deduction. *Mitigation:* every assumption is labelled, and a discrepancy is a question for a person to raise, not an automatic dispute.
- **How we'd know it worked:** ₹ value of confirmed discrepancies; reviewer minutes per bill; % of bills checked before the payment-clock deadline; days from certification to payment vs 30.

### 2.3 Left for later, on purpose

| Deferred | Why |
|---|---|
| Procurement compliance checker | Needs PO, vendor and spec data we don't have, and its contract rules (SCC 16.2, 14.2) come from Pick 1. It's the next consumer of the register |
| Engineering revision ↔ requisition ↔ PO consistency | High value, but needs integration with the document-control and ERP systems first |
| Fabrication MDR and commissioning dossier compilers | Good AI fit, but less money at risk per build-week than claims and LD |
| Cross-contract set-off view (SCC 25.1) | Needs company-wide data across contracts. Flag it in Pick 1 now, build the portfolio view later |
| AI bid/no-bid scoring | Deliberately **not planned**: judgement-heavy, little reliable data, and an AI score would be over-trusted |

### 2.4 Shared data: what makes this one system

Two shared records matter more than any feature: **what the contract says** and **what actually happened (dates and events)**.

| Entity | Key fields | Written by | Read by |
|---|---|---|---|
| Contract & document version | contract_id, document, version, issue date, supersedes | Stage 1–2 | all |
| Clause | clause_id (e.g. SCC 12.1), text, document, **page**, amended_by[] | Pick 1 | all |
| Obligation / rule | type (deadline, payment, LD, BG, notice, restriction), party, trigger, parameters (rate, cap, days), source clause and page, status (draft → approved), approver, conflict flags | Pick 1 + reviewer | Picks 2, 3, procurement, treasury |
| Key date | LOA, MC, FA, DLP end (computed), planned vs **actual** | Planning, commissioning | rule engine, Picks 2, 3 |
| Event | date, type (hindrance, owner delay, variation), evidence, linked obligation, notice status | Site, Pick 2 | billing, claims |
| Commercial ledger | RA bills, certified amounts, deductions, BGs (amount, expiry) | Billing, treasury | Pick 3, treasury |
| Item master flags | owner-supplied (SCC 16.2), PV-eligible (SCC 14.2) | Pick 1 → procurement | procurement, site stores |

**Set up first:** the clause and obligation register (versioned, with approval status) and the key-date calendar (LOA, MC, FA). Every downstream calculation keys off those two: LD, DLP, BG validity, retention release, advance recovery and notice clocks. Shared IDs (contract_id, clause_id, milestone_id) are fixed on day one so later products link instead of copying.

---

## Assumptions added in this phase

- **A5** A manual cited obligation register takes a contracts manager several days per contract. To be baselined, not claimed.
- **A6** Effort sizes are planning estimates, not quotes.
- **A7** Number of notifiable claim events per project is unknown; baseline from historic hindrance registers.
- **A8** Error rate in client-certified deductions is unknown; measure in pilot.
- (Carried) **A1** CP ₹100 Cr illustrative; **A3** pro-rata advance recovery (clause silent, labelled wherever used).

## Unresolved

1. Value estimates deliberately show *money at stake per clause* and *how to measure*, not invented savings. Reviewers may expect one headline number per pick. I recommend keeping the "₹ at stake + measurement plan" framing, because that's the honest version.
2. The phase plan changes because Parts 1 and 2 are combined here. Remaining: Phase 3 prototype design → Phase 4 build → Phase 5 test and failure analysis → Phase 6 document (PDF + DOCX) and claim-vs-code check.
