## Gold-set evaluation: demo (2026-12-07T17:29:29+00:00)

> PIPELINE VALIDATION, NOT MODEL ACCURACY. The demo fixture and the gold set were written by the same author from the same text, so this score is expected to be high. It shows that the deterministic pipeline (segmentation, amendment, grounding, matching) carries correct data end to end, and it records where the fixture itself disagrees with the gold set.

Mode: `DEMO: hand-authored reference extractions for the Appendix B sample (not model output)`

| Metric | Result | Rate |
|---|---|---|
| Clause extraction (id + page + verbatim text) | 14 / 14 | 100.0% |
| Obligation recall (gold items found) | 19 / 19 | 100.0% |
| Obligation precision (extracted items matching gold) | 18 / 18 | 100.0% |
| Obligation field accuracy | 76 / 76 | 100.0% |
| Numerical extraction accuracy | 22 / 22 | 100.0% |
| Amendment identification: recall | 1 / 1 | 100.0% |
| Amendment identification: precision | 1 / 1 | 100.0% |
| Review issues detected | 8 / 8 | 100.0% |
| Unsupported statement rate (lower is better) | 0 / 18 | 0.0% |

- False amendments (clauses that must not change but did): none
- Clauses with a new version: ['SCC 12.1']
- Extra clauses not in gold: none
- Extracted obligations not matching a gold item: none
