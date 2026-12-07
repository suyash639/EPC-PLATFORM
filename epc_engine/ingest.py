"""PDF -> Document with per-page text (PyMuPDF). Deterministic; no AI.

Pages with no text layer (scanned / image-only) are kept and reported, never silently skipped (E1).
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .models import Document, Page

_FOOTER = re.compile(r"^\s*Page\s+\d+\s+of\s+\d+\s*$", re.I)


def _strip_repeated_lines(pages: list[list[str]]) -> list[list[str]]:
    """Drop running headers/footers: lines that appear on every page of a multi-page document."""
    if len(pages) < 2:
        return pages
    key = lambda s: re.sub(r"\d+", "#", s.strip())  # noqa: E731
    text_pages = [p for p in pages if p]
    if len(text_pages) < 2:
        return pages
    common = set(key(l) for l in text_pages[0])
    for p in text_pages[1:]:
        common &= set(key(l) for l in p)
    return [[l for l in p if key(l) not in common] for p in pages]


def classify(pages: list[Page]) -> str:
    head = " ".join(p.text[:400] for p in pages[:1])
    if re.search(r"^\s*Corrigendum No\.\s*\d+", "\n".join(p.text for p in pages), re.M):
        if not re.search(r"^\s*(SCC|GCC)\s+\d", "\n".join(p.text for p in pages), re.M):
            return "corrigendum"
    if re.search(r"(SCC|GCC)\s+\d", head) or any(re.search(r"^\s*(SCC|GCC)\s+\d", p.text, re.M) for p in pages):
        return "contract"
    return "unknown"


def document_from_pages(doc_id: str, filename: str, page_texts: list[str],
                        raw_bytes: bytes | None = None) -> Document:
    """Build a Document from already-extracted page texts (also used by tests)."""
    lines = [[l for l in t.splitlines() if l.strip() and not _FOOTER.match(l)] for t in page_texts]
    lines = _strip_repeated_lines(lines)
    pages, warnings = [], []
    for i, (orig, ls) in enumerate(zip(page_texts, lines), start=1):
        has_text = bool(orig.strip())
        pages.append(Page(number=i, text="\n".join(ls), has_text_layer=has_text))
        if not has_text:
            warnings.append(f"Page {i} has no text layer (scanned or image-only). Its content was NOT "
                            f"read; OCR is outside the MVP scope. Check this page manually.")
    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else "\n".join(page_texts).encode()).hexdigest()
    doc = Document(doc_id=doc_id, filename=filename, sha256=sha, page_count=len(pages), pages=pages,
                   warnings=warnings)
    doc.doc_type = classify(pages)  # type: ignore[assignment]
    if doc.doc_type == "unknown":
        doc.warnings.append("No SCC/GCC clause headings or corrigendum heading found in this document.")
    return doc


def load_pdf(path: str | Path, doc_id: str | None = None) -> Document:
    return load_pdf_bytes(Path(path).read_bytes(), Path(path).name, doc_id)


def load_pdf_bytes(data: bytes, filename: str, doc_id: str | None = None) -> Document:
    import pymupdf

    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # corrupt / not a PDF
        raise ValueError(f"{filename}: could not be opened as a PDF ({exc})") from exc
    texts = [page.get_text("text") for page in pdf]
    return document_from_pages(doc_id or Path(filename).stem, filename, texts, raw_bytes=data)
