"""Document pages -> Clause records with stable IDs and page numbers. Deterministic; no AI.

Rules (design §4):
  * a heading is a line starting "SCC n.n Title." / "GCC n.n Title." or "Corrigendum No. n (meta)."
  * text up to the next heading belongs to that clause; page spans are tracked
  * text before the first heading is kept as a PREAMBLE block (never dropped)
  * lines that look like headings in an unrecognised numbering style raise a warning (E2)
"""
from __future__ import annotations

import re

from .models import Clause, ClauseVersion, Document, PageSpan, norm_text, sha256_text

HEADING = re.compile(
    r"^(?P<id>(?:SCC|GCC)\s+\d+(?:\.\d+)*)\s+(?P<title>[A-Z][A-Za-z\-'’ ]{1,80}?)\.(?:\s+(?P<rest>.*))?$")
CORR_HEADING = re.compile(
    r"^(?P<id>Corrigendum\s+No\.\s*(?P<num>\d+))\s*(?:\((?P<meta>[^)]*)\))?\s*\.?(?:\s+(?P<rest>.*))?$", re.I)
SUSPICIOUS = re.compile(
    r"^(?:(?:Clause|Article|Section|Para(?:graph)?)\s+\d+[\w().]*|\d+(?:\.\d+)+|\d+\([a-z]\))\s+[A-Z][a-z]")


def _id_norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())


def segment(doc: Document) -> tuple[list[Clause], list[str]]:
    clauses: list[Clause] = []
    warnings: list[str] = []
    cur: dict | None = None

    def start(cid, kind, title, meta, page):
        return {"id": cid, "kind": kind, "title": title, "meta": meta, "parts": [], "spans": [],
                "page_start": page, "page_end": page, "len": 0}

    def add(block, text, page):
        text = norm_text(text)
        if not text:
            return
        if block["page_end"] != page or not block["spans"]:
            block["spans"].append(PageSpan(offset=block["len"] + (1 if block["parts"] else 0), page=page))
        block["parts"].append(text)
        block["len"] += len(text) + (1 if block["len"] else 0)
        block["page_end"] = page

    def close(block):
        if block is None:
            return
        text = " ".join(block["parts"]).strip()
        if block["kind"] == "preamble" and not text:
            return
        clauses.append(Clause(
            clause_id=block["id"], kind=block["kind"], title=block["title"], heading_meta=block["meta"],
            doc_id=doc.doc_id, page_start=block["page_start"], page_end=block["page_end"],
            page_spans=block["spans"],
            versions=[ClauseVersion(version=1, text=text, sha256=sha256_text(text))]))

    for page in doc.pages:
        for raw in page.text.splitlines():
            line = norm_text(raw)
            if not line:
                continue
            m = HEADING.match(line)
            mc = CORR_HEADING.match(line) if not m else None
            if m:
                close(cur)
                cur = start(_id_norm(m["id"]), "clause", m["title"].strip(), "", page.number)
                add(cur, m["rest"] or "", page.number)
                continue
            if mc:
                close(cur)
                cid = f"Corrigendum No. {int(mc['num'])}"
                cur = start(cid, "corrigendum", "", (mc["meta"] or "").strip(), page.number)
                add(cur, mc["rest"] or "", page.number)
                continue
            if SUSPICIOUS.match(line):
                where = f"inside {cur['id']}" if cur and cur["kind"] != "preamble" else "in the preamble"
                warnings.append(
                    f"{doc.filename} p.{page.number}: line looks like a heading in an unrecognised "
                    f"numbering style and was NOT split out (it is kept {where}): \"{line[:70]}\"")
            if cur is None:
                cur = start(f"PREAMBLE:{doc.doc_id}", "preamble", "Text before the first clause heading",
                            "", page.number)
            add(cur, line, page.number)
    close(cur)

    seen: dict[str, int] = {}
    for c in clauses:
        seen[c.clause_id] = seen.get(c.clause_id, 0) + 1
    for cid, n in seen.items():
        if n > 1 and not cid.startswith("PREAMBLE"):
            warnings.append(f"{doc.filename}: clause id {cid} appears {n} times; review the document.")
    return clauses, warnings
