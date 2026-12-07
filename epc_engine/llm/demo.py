"""DEMO MODE: hand-authored reference extractions for the fictional Appendix B sample (D22).

* Keyed by (clause_id, sha256 of normalised clause text). Any other text -> NotAvailableInDemo.
* Never fabricates: if the exact clause text is not in the fixture, nothing is returned.
* These are NOT model outputs; the UI badge says so. Demo results say nothing about model accuracy.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..models import sha256_text
from .base import NotAvailableInDemo

FIXTURE = Path(__file__).resolve().parents[2] / "data" / "sample" / "demo_extractions.json"


class DemoProvider:
    name = "demo"
    model = "reference-extractions"
    is_live = False

    def __init__(self, fixture_path: str | Path = FIXTURE):
        data = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
        self.prompt_version = data.get("prompt_version", "")
        self._index = {(e["clause_id"], sha256_text(e["clause_text"])): e for e in data["entries"]}

    def has(self, clause_id: str, text: str) -> bool:
        return (clause_id, sha256_text(text)) in self._index

    def complete_json(self, system: str, user: str, schema: dict, meta: dict) -> dict:
        key = (meta.get("clause_id"), sha256_text(meta.get("clause_text", "")))
        entry = self._index.get(key)
        if entry is None:
            raise NotAvailableInDemo(
                f"Not available in demo mode: no reference extraction for this exact text of "
                f"{meta.get('clause_id')}. Set a provider key (Groq or Gemini) to extract it. "
                f"Nothing was invented.")
        return {"obligations": json.loads(json.dumps(entry["obligations"]))}
