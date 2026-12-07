## Gold-set evaluation: groq (2026-12-07T18:56:23+00:00)

> LIVE MODEL ACCURACY on 14 fictional clauses and 19 gold obligations. One run, temperature 0, against a gold set whose human sign-off is PENDING. Far too small to establish production-grade accuracy: indicative only.

> **Sample size: 14 clauses, 19 gold obligations, 76 scored fields, one document set.** This is far too small to establish production-grade accuracy; one error moves a rate by several points.

Mode: `LIVE: groq / openai/gpt-oss-120b (AI drafts; every item needs human approval)`

| Metric | Result | Rate |
|---|---|---|
| Clause extraction (id + page + verbatim text) | 14 / 14 | 100.0% |
| Obligation recall (gold items found) | 12 / 19 | 63.2% |
| Obligation precision (extracted items matching gold) | 11 / 21 | 52.4% |
| Obligation field accuracy | 45 / 76 | 59.2% |
| Numerical extraction accuracy | 16 / 22 | 72.7% |
| Responsible-party accuracy (gold items with a party) | 7 / 11 | 63.6% |
| Amendment identification: recall | 1 / 1 | 100.0% |
| Amendment identification: precision | 1 / 1 | 100.0% |
| Review issues detected | 4 / 8 | 50.0% |
| Unsupported statement rate (lower is better) | 3 / 21 | 14.3% |

- False amendments (clauses that must not change but did): none
- Clauses with a new version: ['SCC 12.1']
- Extra clauses not in gold: none
- Extracted obligations not matching a gold item: ['OBL-SCC1.4-02', 'OBL-SCC4.1-02', 'OBL-SCC9.1-01', 'OBL-SCC12.1-01', 'OBL-SCC14.1-01', 'OBL-SCC14.2-01', 'OBL-SCC16.2-01', 'OBL-SCC16.2-03', 'OBL-SCC19.1-02', 'OBL-SCC26.1-02']

**Extraction quality vs calculation correctness.** The metrics above measure the extraction. Calculation correctness is deterministic and is tested separately against hand-worked values (tests/test_p5_hand_calcs.py). What reaches the calculator from THIS extraction:

- SCC 12.1 LD for 42 days on CP Rs 100 Cr: hand-worked ₹6.00 Cr; from this extraction: status `missing`, value None (NOT the hand-worked value).
- Validator verdicts on field evidence: {'field:contradicted': 1, 'field:supported': 23, 'party:contradicted': 2, 'party:supported': 6, 'party:unverified': 13}
- Obligations that cannot be approved until a person acts: 15; blocked from any calculation: ['OBL-SCC12.1-01', 'OBL-SCC19.1-01', 'OBL-SCC26.1-02', 'OBL-SCC9.1-01']
- Gold obligations not extracted (missing): G02 SCC 1.4, G03 SCC 4.1, G06 SCC 9.1, G08 SCC 12.1, G11 SCC 14.1, G12 SCC 14.2, G18 SCC 25.1
- Possible omissions flagged in the app (R17): SCC 12.3, SCC 25.1

Extraction status per clause (failed clauses show no data; there is never a demo fallback):

| Clause | Status | Cause | Detail |
|---|---|---|---|
| SCC 1.4 | ok |  |  |
| SCC 4.1 | ok |  |  |
| SCC 7.2 | ok |  |  |
| SCC 9.1 | ok |  |  |
| SCC 12.1 | ok |  |  |
| SCC 12.3 | ok |  |  |
| SCC 14.1 | ok |  |  |
| SCC 14.2 | ok |  |  |
| SCC 16.2 | ok |  |  |
| SCC 18.1 | ok |  |  |
| SCC 19.1 | ok |  |  |
| SCC 22.1 | ok |  |  |
| SCC 25.1 | no_obligations |  |  |
| SCC 26.1 | ok |  |  |

Individual failures (every wrong field):

| Gold | Field | Expected | Got |
|---|---|---|---|
| G02 | obligated_party | Owner | None |
| G02 | quote | progressively | None |
| G03 | obligated_party | Contractor | None |
| G03 | offset_value | 21 | None |
| G03 | offset_unit | day | None |
| G03 | from_event | LOA | None |
| G04 | amount_basis | contract_price | Contract Price |
| G05 | security | bank guarantee | None |
| G05 | recovery_method | not_stated | recovered from running bills |
| G06 | obligated_party | Owner | None |
| G06 | offset_value | 30 | None |
| G06 | offset_unit | day | None |
| G06 | from_event | certification | None |
| G08 | obligated_party | Contractor | None |
| G08 | rate_pct | 1 | None |
| G08 | cap_pct | 10 | None |
| G08 | part_period_rounding | up | None |
| G08 | period | week | None |
| G08 | rate_basis | contract_price | None |
| G11 | price_basis | firm | None |
| G12 | formula_ref | Annexure P-3 | None |
| G12 | scope | steel plates | None |
| G12 | condition | solely attributable to the Owner | None |
| G12 | rel overrides SCC 14.1 | True | [] |
| G16 | rate_basis | rates | not_stated |
| G16 | eot_allowed | False | not_stated |
| G17 | options[12] | 12 | [] |
| G17 | options[18] | 18 | [] |
| G17 | combine | later_of | whichever ends later |
| G18 | scope | other contract | None |
| G19 | excluded_losses | consequential | None |

Issues not detected: I1 SCC 12.1 financial term amended by Corrigendum No. 2; I2 SCC 12.3 x SCC 26.1 interaction routed to Legal; I5 SCC 7.2 recovery method not stated; I8 Set-off across other contracts
