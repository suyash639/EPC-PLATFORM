# Deliverables

| File | What it is |
|---|---|
| `EPC_Product_Decision_Rationale_Report.pdf` | Supplementary decision rationale report (20 pages, v1.1). **Not** the official four-page submission. |
| `EPC_Product_Decision_Rationale_Report.docx` | Editable source of the same report. |
| `source/diagrams/*.svg` / `*.png` | Source diagrams (SVG) and the 2× PNG renders used in the report. |
| `source/make_diagrams.py` | Regenerates the SVG diagrams. |
| `source/build_report.js` | Regenerates the DOCX (docx-js). |

Rebuild:
```bash
cd deliverables/source
python3 make_diagrams.py                     # SVGs; render to PNG with headless Chrome (see commit history)
npm install && node build_report.js          # DOCX
cd .. && soffice --headless --convert-to pdf EPC_Product_Decision_Rationale_Report.docx   # PDF
```
Status reflected in the report (v1.1, 7 Dec 2026):
- Phases 1–3 are approved. D18–D23 were approved with safeguards D25–D31.
- The Phase 4 MVP is built and its 74 tests pass.
- D33–D35 are awaiting approval.
- The live providers have been tested with mocked HTTP only.
- No accuracy or savings figures are claimed.
