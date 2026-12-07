"""Clause -> provider JSON -> draft Obligation records (provenance stamped, evidence located by code).

The model (or demo fixture) supplies the interpretation and the quote. Code supplies the clause id,
version, document, page and character offset, so traceability never depends on the model.
"""
from __future__ import annotations

from typing import Optional

from pydantic import ValidationError

from .llm.base import LLMError, NotAvailableInDemo
from .llm.prompts import OBLIGATION_SCHEMA, PROMPT_VERSION, SYSTEM, user_prompt
from .models import (Amendment, AmendmentEvidence, Clause, Evidence, ExtractionStatus, Obligation,
                     Provenance, Relationship, norm_text)

ALLOWED = {"category", "obligation_type", "obligated_party", "beneficiary", "summary", "trigger",
           "parameters", "conditions", "consequence", "relationships", "quote", "consumers"}


def _oid(clause_id: str, n: int) -> str:
    return f"OBL-{clause_id.replace(' ', '')}-{n:02d}"


def build_obligations(clause: Clause, raw: dict, provider, amendments: list[Amendment],
                      doc_pages: Optional[dict] = None) -> list[Obligation]:
    if not isinstance(raw, dict) or not isinstance(raw.get("obligations"), list):
        raise ValueError("Response must be an object with an 'obligations' list.")
    ver = clause.current
    text = ver.text
    amend_ev = []
    for a in amendments:
        if a.status == "applied" and a.target_clause_id == clause.clause_id:
            amend_ev.append(AmendmentEvidence(amend_id=a.amend_id, source=a.source_label, doc_id=a.source_doc_id,
                                              page=a.source_page, old_text=a.old_text, new_text=a.new_text,
                                              parsed_by=a.parsed_by, recorded_by=a.recorded_by,
                                              recorded_role=a.recorded_role, recorded_at=a.recorded_at))
    out = []
    for n, item in enumerate(raw["obligations"], start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Obligation {n} is not an object.")
        extra = set(item) - ALLOWED
        if extra:
            raise ValueError(f"Obligation {n} has unexpected fields: {sorted(extra)}")
        quote = norm_text(str(item.get("quote", "")))
        pos = norm_text(text).find(quote) if quote else -1
        ob = Obligation(
            obligation_id=_oid(clause.clause_id, n), clause_id=clause.clause_id, clause_version=ver.version,
            category=item["category"], obligation_type=item["obligation_type"],
            obligated_party=item["obligated_party"], beneficiary=item.get("beneficiary", ""),
            summary=item["summary"], trigger=item.get("trigger") or {}, parameters=item.get("parameters") or {},
            conditions=item.get("conditions") or [], consequence=item.get("consequence", ""),
            relationships=[Relationship(**r) for r in item.get("relationships") or []],
            evidence=Evidence(doc_id=clause.doc_id, quote=quote,
                              page=clause.page_for_offset(pos) if pos >= 0 else None,
                              char_start=pos if pos >= 0 else None),
            amendment_evidence=amend_ev,
            provenance=Provenance(origin="ai" if provider.is_live else "demo_reference",
                                  provider=provider.name, model=provider.model, prompt_version=getattr(provider, "prompt_version", "") or PROMPT_VERSION),
            consumers=item.get("consumers") or [])
        out.append(ob)
    return out


def extract_clause(clause: Clause, provider, amendments: list[Amendment]
                   ) -> tuple[list[Obligation], ExtractionStatus]:
    ver = clause.current
    meta = {"clause_id": clause.clause_id, "clause_text": ver.text}
    system, user = SYSTEM, user_prompt(clause.clause_id, clause.title, ver.text)
    attempts = 2 if provider.is_live else 1          # one repair retry in live mode (E4)
    last_err = ""
    for attempt in range(attempts):
        try:
            raw = provider.complete_json(system, user, OBLIGATION_SCHEMA, meta)
            obs = build_obligations(clause, raw, provider, amendments)
            status = "ok" if obs else "no_obligations"
            return obs, ExtractionStatus(clause_id=clause.clause_id, clause_version=ver.version, status=status)
        except NotAvailableInDemo as exc:
            return [], ExtractionStatus(clause_id=clause.clause_id, clause_version=ver.version,
                                        status="not_available_in_demo", message=str(exc))
        except KeyError as exc:
            last_err = f"Output did not match the schema: missing required field {exc}"
            user = (user_prompt(clause.clause_id, clause.title, ver.text) +
                    f"\n\nYour previous answer was invalid: {last_err}\nReturn corrected JSON only.")
        except (ValidationError, ValueError, TypeError) as exc:
            last_err = f"Output did not match the schema: {str(exc)[:300]}"
            user = (user_prompt(clause.clause_id, clause.title, ver.text) +
                    f"\n\nYour previous answer was invalid: {last_err}\nReturn corrected JSON only.")
        except LLMError as exc:
            last_err = str(exc)
            break
    return [], ExtractionStatus(clause_id=clause.clause_id, clause_version=ver.version, status="failed",
                                message=f"Extraction failed (no data shown for this clause; no demo fallback): "
                                        f"{last_err}")
