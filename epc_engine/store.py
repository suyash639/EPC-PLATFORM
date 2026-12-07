"""Save/load a register as JSON; export the APPROVED register only (JSON / CSV)."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from .models import ContractRegister

WORKSPACE = Path(__file__).resolve().parents[1] / "workspace"


def save(reg: ContractRegister, path: str | Path | None = None) -> Path:
    path = Path(path) if path else WORKSPACE / f"{reg.contract_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(reg.model_dump_json(indent=1), encoding="utf-8")
    return path


def load(path: str | Path) -> ContractRegister:
    """Load a saved register and re-validate it: stored approvals are not trusted (D49 safeguard)."""
    from .review import revalidate_loaded
    reg = ContractRegister.model_validate_json(Path(path).read_text(encoding="utf-8"))
    revalidate_loaded(reg)
    return reg


def approved_records(reg: ContractRegister) -> list[dict]:
    out = []
    for o in reg.obligations:
        if o.review.status != "approved" or o.blocked:      # never export an item that fails validation
            continue
        clause = reg.clause(o.clause_id)
        out.append({
            "obligation_id": o.obligation_id, "clause_id": o.clause_id, "clause_version": o.clause_version,
            "clause_title": clause.title if clause else "", "category": o.category,
            "obligation_type": o.obligation_type, "obligated_party": o.obligated_party, "summary": o.summary,
            "parameters": o.parameters, "conditions": o.conditions, "consequence": o.consequence,
            "relationships": [r.model_dump() for r in o.relationships],
            "source_doc": o.evidence.doc_id, "source_page": o.evidence.page, "quote": o.evidence.quote,
            "amended_by": [f"{a.source} ({a.doc_id} p.{a.page})" + (
                f"; recorded manually by {a.recorded_by} ({a.recorded_role}) at {a.recorded_at}"
                if a.parsed_by == "human" else "") for a in o.amendment_evidence],
            "amendment_changes": [{"source": a.source, "doc_id": a.doc_id, "page": a.page, "before": a.old_text,
                                   "after": a.new_text, "parsed_by": a.parsed_by, "recorded_by": a.recorded_by,
                                   "recorded_role": a.recorded_role, "recorded_at": a.recorded_at}
                                  for a in o.amendment_evidence],
            "interpretations": [i.model_dump() for i in reg.interpretations if i.obligation_id == o.obligation_id],
            "field_evidence": [{"field": e.field, "value": e.value, "meaning": e.meaning, "status": e.status,
                                "reason": e.reason, "supporting_text": e.source_text, "source": e.source,
                                "page": e.page, "action": e.action, "object": e.object,
                                "decision": e.decision.action if e.decision else None,
                                "decided_by": e.decision.reviewer if e.decision else None,
                                "decided_role": e.decision.role if e.decision else None,
                                "decided_at": e.decision.at if e.decision else None,
                                "decision_comment": e.decision.comment if e.decision else None}
                               for e in o.field_evidence],
            "consumers": o.consumers, "flags": [f.code for f in o.flags],
            "extracted_by": f"{o.provenance.origin}:{o.provenance.provider}/{o.provenance.model}",
            "prompt_version": o.provenance.prompt_version,
            "approved_by": o.review.reviewer, "approver_role": o.review.role, "approved_at": o.review.at,
            "review_comment": o.review.comment, "tag": "[Human]",
        })
    return out


def export_json(reg: ContractRegister) -> str:
    return json.dumps({"contract_id": reg.contract_id, "mode": reg.provider_label,
                       "note": "Approved obligations only. ₹ figures are not included; see the calculator.",
                       "obligations": approved_records(reg)}, indent=1, ensure_ascii=False, default=str)


def export_csv(reg: ContractRegister) -> str:
    rows = approved_records(reg)
    buf = io.StringIO()
    cols = ["obligation_id", "clause_id", "clause_version", "clause_title", "category", "obligation_type",
            "obligated_party", "summary", "parameters", "consequence", "source_doc", "source_page", "quote",
            "amended_by", "interpretations", "consumers", "flags", "field_evidence", "extracted_by", "prompt_version",
            "approved_by", "approver_role", "approved_at", "review_comment"]
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
                    for k, v in r.items()})
    return buf.getvalue()
