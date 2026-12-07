## Gold-set evaluation: seeded (2026-12-07T18:21:31+00:00)

> EVALUATOR SELF-CHECK. Demo output with seven known injected errors. Each one must show up as a drop in the matching metric; otherwise the evaluator is not trustworthy for live runs. The table at the end shows what the APP does about each error, independently of the gold set.

> **Sample size: 14 clauses, 19 gold obligations, 76 scored fields, one document set.** This is far too small to establish production-grade accuracy; one error moves a rate by several points.

Mode: `DEMO: hand-authored reference extractions for the Appendix B sample (not model output)`

| Metric | Result | Rate |
|---|---|---|
| Clause extraction (id + page + verbatim text) | 14 / 14 | 100.0% |
| Obligation recall (gold items found) | 18 / 19 | 94.7% |
| Obligation precision (extracted items matching gold) | 17 / 17 | 100.0% |
| Obligation field accuracy | 64 / 76 | 84.2% |
| Numerical extraction accuracy | 18 / 22 | 81.8% |
| Responsible-party accuracy (gold items with a party) | 8 / 11 | 72.7% |
| Amendment identification: recall | 1 / 1 | 100.0% |
| Amendment identification: precision | 1 / 1 | 100.0% |
| Review issues detected | 7 / 8 | 87.5% |
| Unsupported statement rate (lower is better) | 5 / 17 | 29.4% |

- False amendments (clauses that must not change but did): none
- Clauses with a new version: ['SCC 12.1']
- Extra clauses not in gold: none
- Extracted obligations not matching a gold item: none

**Extraction quality vs calculation correctness.** The metrics above measure the extraction. Calculation correctness is deterministic and is tested separately against hand-worked values (tests/test_p5_hand_calcs.py). What reaches the calculator from THIS extraction:

- SCC 12.1 LD for 42 days on CP Rs 100 Cr: hand-worked ₹6.00 Cr; from this extraction: status `blocked`, value None (NOT the hand-worked value).
- Validator verdicts on field evidence: {'field:contradicted': 2, 'field:not_found': 2, 'field:supported': 19, 'party:contradicted': 1, 'party:not_found': 1, 'party:supported': 3, 'party:unverified': 12}
- Obligations that cannot be approved until a person acts: 15; blocked from any calculation: ['OBL-SCC12.1-01', 'OBL-SCC12.3-02', 'OBL-SCC16.2-01', 'OBL-SCC26.1-01', 'OBL-SCC4.1-01']
- Gold obligations not extracted (missing): G15 SCC 18.1
- Possible omissions flagged in the app (R17): SCC 18.1, SCC 26.1

Individual failures (every wrong field):

| Gold | Field | Expected | Got |
|---|---|---|---|
| G03 | obligated_party | Contractor | Owner |
| G06 | obligated_party | Owner | Contractor |
| G08 | rate_pct | 1 | 0.5 |
| G10 | no cap_pct | absent | 10 |
| G13 | wastage_allowance_pct | 2.5 | 1.5 |
| G13 | recovery_multiplier | 1.5 | 2.5 |
| G15 | obligated_party | Contractor | None |
| G15 | days | 14 | None |
| G15 | recipient | Engineer-in-Charge | None |
| G15 | form | writing | None |
| G15 | consequence | waived | None |
| G15 | from_event | event | None |

Issues not detected: I7 Claim notice 14 days with deemed-waiver consequence (time bar)

### What the app itself does about each injected error (no gold set involved)

| Clause | Injected error | App outcome | Blocking codes |
|---|---|---|---|
| SCC 12.1 | stale pre-corrigendum rate: rate_pct 1 -> 0.5 | blocked: cannot be approved or calculated | UNGROUNDED_NUMBER |
| SCC 12.3 | invented cap: cap_pct 10 added to the milestone LD | blocked: cannot be approved or calculated | PARTY_UNVERIFIED, UNGROUNDED_NUMBER |
| SCC 18.1 | omission: the claim-notice obligation is dropped | flagged as possible omission (R17) | — |
| SCC 26.1 | paraphrased quote (not verbatim) | blocked: cannot be approved or calculated | UNGROUNDED_QUOTE |
| SCC 9.1 | wrong party where the text names nobody: payment deadline assigned to the Contractor | held: cannot be approved until a person confirms | PARTY_UNVERIFIED |
| SCC 4.1 | wrong party where the text names one: PBG deadline assigned to the Owner | blocked: cannot be approved or calculated | PARTY_MISMATCH |
| SCC 16.2 | swapped numbers (L1): wastage allowance 1.5 and recovery multiplier 2.5 | blocked: cannot be approved or calculated | FIELD_CONTRADICTED:recovery_multiplier, FIELD_CONTRADICTED:wastage_allowance_pct, PARTY_UNVERIFIED |

Note: on SCC 9.1 the text names no payer, so the app holds the payment obligation for a person to confirm the party whether or not it is right. That is a forced review, not proof that the app recognised this particular error.
