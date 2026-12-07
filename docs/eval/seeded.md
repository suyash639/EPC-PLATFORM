## Gold-set evaluation: seeded (2026-12-07T17:29:29+00:00)

> EVALUATOR SELF-CHECK. Demo output with five known injected errors. Each one must show up as a drop in the matching metric; otherwise the evaluator is not trustworthy for live runs.

Mode: `DEMO: hand-authored reference extractions for the Appendix B sample (not model output)`

| Metric | Result | Rate |
|---|---|---|
| Clause extraction (id + page + verbatim text) | 14 / 14 | 100.0% |
| Obligation recall (gold items found) | 18 / 19 | 94.7% |
| Obligation precision (extracted items matching gold) | 17 / 17 | 100.0% |
| Obligation field accuracy | 67 / 76 | 88.2% |
| Numerical extraction accuracy | 20 / 22 | 90.9% |
| Amendment identification: recall | 1 / 1 | 100.0% |
| Amendment identification: precision | 1 / 1 | 100.0% |
| Review issues detected | 7 / 8 | 87.5% |
| Unsupported statement rate (lower is better) | 3 / 17 | 17.6% |

- False amendments (clauses that must not change but did): none
- Clauses with a new version: ['SCC 12.1']
- Extra clauses not in gold: none
- Extracted obligations not matching a gold item: none

Field errors:

| Gold | Field | Expected | Got |
|---|---|---|---|
| G06 | obligated_party | Owner | Contractor |
| G08 | rate_pct | 1 | 0.5 |
| G10 | no cap_pct | absent | 10 |
| G15 | obligated_party | Contractor | None |
| G15 | days | 14 | None |
| G15 | recipient | Engineer-in-Charge | None |
| G15 | form | writing | None |
| G15 | consequence | waived | None |
| G15 | from_event | event | None |

Issues not detected: I7 Claim notice 14 days with deemed-waiver consequence (time bar)

Injected errors:
- SCC 12.1: stale pre-corrigendum rate: rate_pct 1 -> 0.5
- SCC 12.3: invented cap: cap_pct 10 added to the milestone LD
- SCC 18.1: omission: the claim-notice obligation is dropped
- SCC 26.1: paraphrased quote (not verbatim)
- SCC 9.1: wrong party: payment deadline assigned to the Contractor
