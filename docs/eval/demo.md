## Gold-set evaluation: demo (2026-12-07T18:21:31+00:00)

> PIPELINE VALIDATION, NOT MODEL ACCURACY. The demo fixture and the gold set were written by the same author from the same text, so this score is expected to be high. It shows that the deterministic pipeline (segmentation, amendment, grounding, matching) carries correct data end to end, and it records where the fixture itself disagrees with the gold set.

> **Sample size: 14 clauses, 19 gold obligations, 76 scored fields, one document set.** This is far too small to establish production-grade accuracy; one error moves a rate by several points.

Mode: `DEMO: hand-authored reference extractions for the Appendix B sample (not model output)`

| Metric | Result | Rate |
|---|---|---|
| Clause extraction (id + page + verbatim text) | 14 / 14 | 100.0% |
| Obligation recall (gold items found) | 19 / 19 | 100.0% |
| Obligation precision (extracted items matching gold) | 18 / 18 | 100.0% |
| Obligation field accuracy | 76 / 76 | 100.0% |
| Numerical extraction accuracy | 22 / 22 | 100.0% |
| Responsible-party accuracy (gold items with a party) | 11 / 11 | 100.0% |
| Amendment identification: recall | 1 / 1 | 100.0% |
| Amendment identification: precision | 1 / 1 | 100.0% |
| Review issues detected | 8 / 8 | 100.0% |
| Unsupported statement rate (lower is better) | 0 / 18 | 0.0% |

- False amendments (clauses that must not change but did): none
- Clauses with a new version: ['SCC 12.1']
- Extra clauses not in gold: none
- Extracted obligations not matching a gold item: none

**Extraction quality vs calculation correctness.** The metrics above measure the extraction. Calculation correctness is deterministic and is tested separately against hand-worked values (tests/test_p5_hand_calcs.py). What reaches the calculator from THIS extraction:

- SCC 12.1 LD for 42 days on CP Rs 100 Cr: hand-worked ₹6.00 Cr; from this extraction: status `preview`, value 6.0 (correct).
- Validator verdicts on field evidence: {'field:supported': 24, 'party:supported': 5, 'party:unverified': 13}
- Obligations that cannot be approved until a person acts: 13; blocked from any calculation: none
- Gold obligations not extracted (missing): none
- Possible omissions flagged in the app (R17): none
