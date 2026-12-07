"""Build the fictional sample PDFs from data/sample/appendix_b_source.json (reproducible).

Outputs (decision D29; assumption A13):
  data/sample/appendix_b_scc.pdf          SCC clauses, 3 pages, verbatim Appendix B text
  data/sample/corrigendum_2.pdf           Corrigendum No. 2 as a separate document
  data/sample/variants/*.pdf              failure-case inputs used in Phase 5 / tests

Run:  python scripts/make_sample_pdfs.py
"""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
VARIANTS = SAMPLE / "variants"
BANNER = "FICTIONAL SAMPLE - reproduced from the take-home assignment, Appendix B. Not a real contract."

BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=14, alignment=TA_LEFT,
                      spaceAfter=9)
TITLE = ParagraphStyle("title", parent=BODY, fontName="Helvetica-Bold", fontSize=12.5, leading=16,
                       spaceAfter=12)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _decorate(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica-Oblique", 8)
    canvas.drawString(20 * mm, A4[1] - 12 * mm, BANNER)
    canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Page {doc.page} of {doc._total}")
    canvas.restoreState()


def _build(path: Path, story: list) -> None:
    """Two-pass build so the footer can say 'Page n of m'."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pages = {"n": 0}

    def count(canvas, doc):
        pages["n"] = doc.page

    tmp = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=22 * mm, bottomMargin=20 * mm)
    tmp.build(list(story), onFirstPage=count, onLaterPages=count)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=22 * mm, bottomMargin=20 * mm,
                            title=path.stem, author="Fictional sample generator", subject=BANNER)
    doc._total = pages["n"]
    doc.build(list(story), onFirstPage=_decorate, onLaterPages=_decorate)


def clause_para(cid: str, title: str, body: str) -> Paragraph:
    return Paragraph(f"<b>{_esc(cid)} {_esc(title)}.</b> {_esc(body)}", BODY)


def contract_story(src: dict, clauses: list[dict] | None = None, title: str | None = None) -> list:
    clauses = clauses if clauses is not None else src["contract"]["clauses"]
    story = [Paragraph(_esc(title or src["contract"]["title"]), TITLE)]
    page = clauses[0]["page"] if clauses else 1
    for c in clauses:
        if c["page"] != page:
            story.append(PageBreak())
            page = c["page"]
        story.append(clause_para(c["id"], c["title"], c["body"]))
    return story


def corrigendum_story(heading: str, meta: str | None, body: str) -> list:
    head = f"{heading} ({meta})." if meta else f"{heading}."
    return [Paragraph("Corrigendum to the Special Conditions of Contract", TITLE),
            Paragraph(f"<b>{_esc(head)}</b> {_esc(body)}", BODY)]


def make_image_only_variant(text_pdf: Path, out: Path, image_page: int = 2) -> None:
    """Copy of the contract where one page is replaced by a picture of itself (no text layer)."""
    import pymupdf

    src = pymupdf.open(text_pdf)
    dst = pymupdf.open()
    for i, page in enumerate(src, start=1):
        if i == image_page:
            pix = page.get_pixmap(dpi=100, colorspace=pymupdf.csGRAY)
            new = dst.new_page(width=page.rect.width, height=page.rect.height)
            new.insert_image(new.rect, stream=pix.tobytes("jpeg", jpg_quality=70))
        else:
            dst.insert_pdf(src, from_page=i - 1, to_page=i - 1)
    dst.save(out, garbage=4, deflate=True)


def main() -> None:
    src = json.loads((SAMPLE / "appendix_b_source.json").read_text(encoding="utf-8"))
    corr = src["corrigendum"]

    contract = SAMPLE / "appendix_b_scc.pdf"
    _build(contract, contract_story(src))
    _build(SAMPLE / "corrigendum_2.pdf", corrigendum_story(corr["heading"], corr["meta"], corr["body"]))

    # ---- failure-case variants (fictional; used to demonstrate where the tool fails)
    _build(VARIANTS / "corrigendum_3_reworded.pdf", corrigendum_story(
        "Corrigendum No. 3", "issued 5 days before the bid due date",
        "The rate of liquidated damages under SCC 12.1 is revised to 0.75% per week. "
        "All other terms remain unchanged."))
    _build(VARIANTS / "corrigendum_3_wrong_words.pdf", corrigendum_story(
        "Corrigendum No. 3", "issued 5 days before the bid due date",
        'In SCC 12.3, the words "0.5% of the Contract Price for each week" are replaced by '
        '"1% of the Contract Price for each week". All other terms remain unchanged.'))
    _build(VARIANTS / "corrigendum_3_undated_same_clause.pdf", corrigendum_story(
        "Corrigendum No. 3", None,
        'In SCC 12.1, the words "subject to a maximum of 10% of the Contract Price" are replaced by '
        '"subject to a maximum of 5% of the Contract Price". All other terms remain unchanged.'))
    odd = [dict(c) for c in src["contract"]["clauses"] if c["id"] in ("SCC 12.1", "SCC 12.3")]
    for c in odd:
        c["page"] = 1
    story = contract_story(src, odd, "SCC extract with non-standard numbering (fictional variant)")
    story.append(Paragraph("<b>Clause 12(a) Bonus for Early Completion.</b> A bonus of 0.25% of the "
                           "Contract Price per week shall be paid for early completion, subject to a "
                           "maximum of 2.5% of the Contract Price.", BODY))
    _build(VARIANTS / "odd_numbering.pdf", story)
    make_image_only_variant(contract, VARIANTS / "appendix_b_scc_page2_image_only.pdf")
    print("Sample PDFs written to", SAMPLE)


if __name__ == "__main__":
    main()
