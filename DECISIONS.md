# Decision Log

| ID | Date | Phase | Decision | Rationale | Decided by |
|---|---|---|---|---|---|
| D1 | 2026-12-06 | 1 | Three products: Contract Obligation Register (prototype), Claim Notice Guard, Running-Bill Deduction Check | One foundation + two consumers = one platform; covers the brief's "what billing can claim" breakage | Proposed by Claude, approved by user |
| D2 | 2026-12-06 | 1 | Defer Procurement Compliance Checker | Needs vendor/PO/spec data; its rules come from the register | Approved by user |
| D3 | 2026-12-06 | 1 | LLM is provider-agnostic; Groq/Gemini via env vars; deterministic demo mode without a key; no paid-API dependency | Reviewers must be able to run it free | User |
| D4 | 2026-12-06 | 1 | Local-first GitHub repo, README, reproducible setup; Streamlit hosting only after MVP is stable | Reliability over reach | User |
| D5 | 2026-12-06 | 1 | No deadline assumed until user confirms receipt date | User instruction | User |
| D6 | 2026-12-06 | 1 | Final submission as PDF with editable DOCX source; ≤ 4 pages | User instruction + brief | User |
| D7 | 2026-12-06 | 1 | Appendix B is the primary test dataset | Contains deliberate traps; fictional, so safe to publish | User |
| D8 | 2026-12-06 | 1 | Corrigendum 2 modifies SCC 12.1 only, never SCC 12.3 | Corrigendum names 12.1; wording in 12.3 differs | User |
| D9 | 2026-12-06 | 1 | SCC 12.3 × 26.1 interaction is flagged for legal review, not resolved | Interpretation with legal/financial consequence | User |
| D10 | 2026-12-06 | 1 | Pro-rata mobilisation advance recovery is a labelled assumption (A3) everywhere it's used | Clause 7.2 is silent on method | User |
| D11 | 2026-12-06 | 1 | No invented savings or test results; value shown as contract-derived ₹-at-stake + measurement plan | Honesty; rubric rewards reasoning | User |
| D12 | 2026-12-06 | 2 | Parts 1 and 2 combined in Phase 2; remaining phases: 3 design, 4 build, 5 test/failure analysis, 6 document | User merged map + prioritisation into one phase | User |
| D13 | 2026-12-06 | 2 | Critical handoff named: Tender & bid → Contract award (bid team → project team) | Bid team holds clause knowledge and disbands; Appendix B shows four downstream breakages | Claude; approved by user |
| D14 | 2026-12-06 | 2 | Shared data set up first: versioned clause/obligation register + key-date calendar (LOA, MC, FA) | Every downstream calculation keys off them | Claude; approved by user |
| D15 | 2026-12-06 | 2 | AI explicitly excluded from: bid/no-bid & price, design calcs/code sign-off, PO award, weld/NDT acceptance, safety go/no-go, payable amounts | Accountability, safety, statutory sign-off | Claude; approved by user |
| D16 | 2026-12-06 | 2 | Claim-notice examples separate the contractual requirement (SCC 18.1) from the possible legal consequence; no automatic LD conclusion | Legal outcome depends on facts and law | User |
| D17 | 2026-12-06 | 2 | All ₹ figures labelled as illustrative exposure, not amounts payable; outputs tagged [AI] / [Calc] / [Human] | Keeps interpretation, arithmetic and decisions distinct | User |
| D18 | 2026-12-06 | 3 | Deterministic clause segmentation and corrigendum application; LLM used only for clause interpretation (always draft) | Traceability and amendment scope must be guaranteed and testable | Claude, pending user approval |
| D19 | 2026-12-06 | 3 | Grounding validation: quote must appear verbatim, numbers must appear in source, references must resolve; failures block approval | Anti-hallucination; makes review fast | Claude, pending user approval |
| D20 | 2026-12-06 | 3 | Rule engine reads parameters from approved obligations; outputs from unapproved inputs labelled "preview" | One system: approve once, numbers update; no silent use of drafts | Claude, pending user approval |
| D21 | 2026-12-06 | 3 | Risks from a transparent rule library (R01–R12) with severity bands, not an AI score | Explainable, testable, routable | Claude, pending user approval |
| D22 | 2026-12-06 | 3 | Demo mode = hand-authored reference extractions keyed by clause text hash; no fabrication on unknown text; no silent fallback from live mode; demo accuracy never reported | Honest, free, reproducible | Claude, pending user approval |
| D23 | 2026-12-06 | 3 | Legal-flagged items (R02) need Legal role to approve; SCC 12.3 rounding left to reviewer (clause lacks "or part thereof") | Encodes who may decide interpretations | Claude, pending user approval |
| D24 | 2026-12-07 | 3 | Produce a supplementary decision rationale report (PDF + DOCX + source diagrams) in deliverables/, separate from the official 4-page submission | Evaluator-facing explanation of reasoning; keeps the official submission within its limit | User |
