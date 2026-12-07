# Deliverables

| File | What it is |
|---|---|
| `EPC_Product_Decision_Rationale_Report.pdf` | Supplementary decision rationale report (18 pages). **Not** the official four-page submission. |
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
Status reflected in the report: Phases 1–2 approved; Phase 3 design awaiting approval (D18–D23); nothing implemented or tested.
