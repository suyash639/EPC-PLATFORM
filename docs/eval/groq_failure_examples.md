# Live Groq run: worked failure examples (2026-12-08)

Model `openai/gpt-oss-120b` on Groq, prompt `extract-v2`, temperature 0. The full report is in [`groq.md`](groq.md).

## SCC 12.1: the liquidated-damages clause, as amended by Corrigendum No. 2

This is a single re-extraction of SCC 12.1, run after the evaluation because the report does not store raw model output. At temperature 0 it is expected to match the evaluation run, but this was not verified.

| | Model output | Correct (gold G08) |
|---|---|---|
| Category / type | `dlp` / `restriction` | `ld` / `rate_rule` |
| Responsible party | Owner | Contractor |
| Parameters | `options: not_stated`, `combine: not_stated` | rate 1% per week or part week; cap 10% of the Contract Price |
| Quote | verbatim, amended text | verbatim, amended text |

**What the app did:**
- **Party check (L2):** the check blocked the obligation with PARTY_MISMATCH: "The text makes the Contractor responsible ('If the Contractor fails to complete the Works…'), not the Owner."
- **No figure:** with no valid LD obligation, the SCC 12.1 LD calculation shows status `missing`. No figure was produced, so the wrong output never became a wrong ₹ amount.
- **Not caught:** the category error (`dlp` instead of `ld`) was not detected by a check of its own. It was blocked only because the party was also wrong. A human reviewer would also see that the register has no completion-LD obligation.

## Other failures in this run (from `groq.md`)

- **Missing obligations (7 of 19 gold items):**
  - G02 site handover (SCC 1.4);
  - G03 PBG within 21 days (SCC 4.1);
  - G06 payment within 30 days (SCC 9.1);
  - G08 completion LD (SCC 12.1, above);
  - G11 firm price (SCC 14.1);
  - G12 price-variation exception (SCC 14.2);
  - G18 set-off (SCC 25.1, where the model returned no obligations).
- **Unmatched extractions:** 10 of 21 extracted obligations match no gold item.
- **Wrong or partial fields:** these include `recovery_method` = "recovered from running bills" where the clause does not state a method, and the SCC 19.1 rate basis and extension-of-time flag given as `not_stated`. Every wrong field is listed in `groq.md`.
- **Wrong parties:** 2 were contradicted by the text and blocked. The party was unverified (left for a human to confirm) in 13 cases.
- **Possible omissions flagged by the app (R17):** SCC 12.3 and SCC 25.1.
