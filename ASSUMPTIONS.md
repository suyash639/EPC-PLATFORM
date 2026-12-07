# Assumptions Register

These are assumptions, not facts. None of them comes from company data. Each one is shown in the app wherever it affects an output.

Status:
- **Open** means it is still a guess and needs confirmation.
- **Labelled in app** means the prototype shows it next to every output it affects.

| ID | Assumption | Why needed | Where it affects outputs | Status |
|---|---|---|---|---|
| A1 | Contract Price is an illustrative input (default ₹100 Cr) | Appendix B states no price | All ₹ figures: illustrative exposure, not amounts payable | Labelled in app |
| A2 | Appendix B is representative of Indian PSU-style EPC tenders | Fictional sample | Product framing only | Open |
| A3 | Mobilisation advance is recovered pro-rata across the 10%–80% billing band | SCC 7.2 is silent on the recovery method | Advance recovery schedule | Labelled in app |
| A4 | Part 2 value estimates are order-of-magnitude, derived from stated drivers | No baseline data | Submission document | Open |
| A5 | A manual cited obligation register takes several days per contract | No baseline | Part 2 value (to be baselined) | Open |
| A6 | Effort sizes are planning estimates | Not quotes | Part 2 | Open |
| A7 | Number of notifiable claim events per project is unknown | No data | Claim Notice Guard value | Open |
| A8 | Error rate in client-certified deductions is unknown | No data | Bill Check value | Open |
| A9 | Precedence follows standard practice: a corrigendum amends only the clauses and words it names; a later corrigendum prevails over an earlier one; SCC prevail over GCC. Appendix B has no order-of-precedence clause | Needed to apply amendments | Clauses and Amendments screen: each rule shows "basis: assumption (A9)" | Labelled in app |
| A10 | Advance interest is simple, on the **outstanding (unrecovered) balance**, actual/365, accruing from disbursement to each bill date | SCC 7.2 gives the rate, not the base | Advance interest table; the alternative basis ("full advance amount") is shown for comparison | Labelled in app |
| A11 | "Months" are calendar months (month-end clamps, e.g. 31 Jan + 1 m = 28/29 Feb); "days" are calendar days | Appendix B does not define them | All key dates | Labelled in app |
| A12 | Revised: corrigendum order is taken from explicit references and dates first. Numbering is used only as a labelled fallback (D26). Appendix B gives Corrigendum No. 2 only a relative issue date ("10 days before the bid due date") | Only one corrigendum is present, so order does not affect Appendix B results | Amendment order basis column | Labelled in app |
| A13 | Sample PDFs reproduce Appendix B text verbatim. The SCC go in one document and Corrigendum No. 2 in a separate one. Page numbers refer to these generated PDFs | The original assignment PDF is not published (D29) | All page citations | Labelled in app |
| A14 | Reviewer identity is chosen in the sidebar; there is no authentication | Prototype | Audit log, role gating | Labelled in app |
| A15 | Mobilisation advance is disbursed on a reviewer-entered date (default: LOA date) at the full 10% maximum | SCC 7.2 says "up to 10%"; the disbursement date is not stated | Advance recovery and interest | Labelled in app |
| A16 | When actual MC/FA dates are not entered, planned dates are used: MC = LOA + 14 m (SCC 12.3) and FA = completion due (SCC 1.4) | Actual dates are unknown at award | DLP end, PBG validity, retention release, all labelled "planned" | Labelled in app |
| A17 | Calculations treat the 8" pipe threshold, rates and percentages exactly as worded. "Contract Price" means the original Contract Price, with no variations | Appendix B does not define Contract Price adjustments | LD, caps, advance band | Labelled in app |
| A18 | The SCC 16.2 wastage allowance (2.5%) is measured as a percentage of the quantity issued | The clause does not say "2.5% of" what | Wastage recovery | Labelled in app. Was used in code but missing from this register until Phase 5 |
| A19 | A key date's trigger is recognised by keywords: "LOA" / "Letter of Acceptance" for award-based dates and "certif…" for payment. Any other trigger (e.g. "site handover") is reported as "cannot calculate", not guessed | The tool knows only the LOA and certification dates the user enters | Key dates, payment due | Shown in the calculation note (Phase 5, D43) |
| A20 | Gold-set page numbers are pages of the generated sample PDFs; the original assignment has no clause page numbers | D29: the sample is regenerated, not the original | Gold-set clause accuracy | Stated in the gold-set metadata |
| A21 | The contract has two parties, Owner and Contractor. When the text names only who holds a right ("the Owner may …") or who receives something ("handed over to the Contractor"), the other party is responsible **by inference**. The tool shows this as unverified and never as proof. The Engineer-in-Charge is treated as a named recipient, not a contracting party | Needed to explain, not to decide, who bears a right-type obligation | Field evidence for the responsible party; always needs a reviewer's confirmation | Labelled in app (Phase 6A); approved by user 2026-12-08 |
| A22 | The role of a number is decided by generic contract wording next to it in the same sentence (e.g. "per week", "maximum", "starting when", "interest", "times the issue rate"), with commas, semicolons and brackets counting as distance. Wording outside the cue table is reported as unverified, not guessed | A deterministic check must use some vocabulary; it cannot understand every drafting style | Field evidence for every financially significant parameter | Labelled in app (Phase 6A); approved by user 2026-12-08 |
## Open interpretation questions (not assumptions: these are routed to a human and never resolved by the tool)
- SCC 12.3 × SCC 26.1: does the 100% aggregate cap bound milestone LD? Routed to **Legal** (D9).
- SCC 12.3 part-week rounding: the clause lacks "or part thereof". The **reviewer chooses** and no default is applied (D25).
- SCC 14.2: Annexure P-3 formula is missing, so price variation can't be calculated (R04).
- Corrigendum No. 1 was not found in the documents provided. The numbering suggests it **may** exist; this is not proof (D36). Does it exist, and what did it change? Routed to the contracts manager (R13).
