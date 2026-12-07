# Deliverables

| File | What it is |
|---|---|
| `EPC_Product_Decision_Rationale_Report.pdf` | Supplementary decision rationale report (23 pages, v1.3, 8 Dec 2026). **Not** the official four-page submission. |
| `EPC_Product_Decision_Rationale_Report.docx` | Editable source of the same report. |
| `source/diagrams/*.svg` / `*.png` | Source diagrams (SVG) and the 2× PNG renders used in the report. |
| `source/make_diagrams.py` | Regenerates the SVG diagrams. |
| `source/build_report.js` | Regenerates the DOCX (docx-js). |

Rebuild:
```bash
cd deliverables/source
python3 make_diagrams.py                     # SVGs; render each to a 2x PNG with headless Chrome, e.g.
#   "Google Chrome" --headless=new --hide-scrollbars --force-device-scale-factor=2 \
#     --window-size=1600,470 --screenshot=diagrams/05_roadmap.png file://$PWD/diagrams/05_roadmap.svg
npm install && node build_report.js          # DOCX
cd .. && soffice --headless --convert-to pdf EPC_Product_Decision_Rationale_Report.docx   # PDF
```
Status reflected in the report (v1.3, 8 Dec 2026):
- Phases 1–4 are approved. Phase 5 was accepted as a testing milestone only (not production readiness); D40–D44 approved 7 Dec 2026.
- Phase 6A was accepted as an implementation milestone with safeguards (8 Dec 2026). D53 (no reviewer override of a failed source check) is the user's decision. D46–D52, D54, A21 and A22 await approval.
- 433 test cases from 201 test functions pass (27 hand-calculation checks, 13 adversarial scenarios).
- Groq measured live once (19 gold obligations; indicative only); Gemini not measured; gold-set sign-off pending.
- No accuracy, savings or production-readiness claims. Supplementary to the official four-page submission in `submission/`.
