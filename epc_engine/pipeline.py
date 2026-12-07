"""Orchestration: documents + provider -> ContractRegister.

ingest -> segment -> amend (deterministic) -> extract per clause ([AI]/demo) -> validate -> risks.
Human decisions on amendments (confirm order, approve an AI-parsed draft, record or reject an
amendment) are stored in register.decisions and re-applied on every rebuild. Obligation reviews are
carried over only when the clause text they were made on is unchanged.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from . import amend as amend_mod
from . import risks as risk_rules
from .extract import extract_clause
from .ingest import load_pdf
from .llm.base import LLMError
from .llm.factory import provider_label
from .llm.prompts import AMEND_PROMPT_VERSION, AMEND_SYSTEM
from .models import (Amendment, AuditEvent, ContractRegister, Document, Flag, HumanDecisions, Inputs, Role,
                     norm_text, now_iso)
from .review import ReviewError
from .segment import segment
from .validate import validate_obligation

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "data" / "sample"
SAMPLE_FILES = [SAMPLE_DIR / "appendix_b_scc.pdf", SAMPLE_DIR / "corrigendum_2.pdf"]


def load_sample_documents() -> list[Document]:
    return [load_pdf(p) for p in SAMPLE_FILES]


def _ai_parse_unparsed(provider, corr_clauses, contract_clauses, decisions) -> list[Amendment]:
    """Live mode only: ask the model to describe non-standard corrigendum wording. Result = draft."""
    if not provider.is_live:
        return []
    by_id = {c.clause_id: c for c in contract_clauses}
    drafts: list[Amendment] = []
    for cc in corr_clauses:
        for a in amend_mod.parse_amendments(cc):
            if a.status != "unparsed" or a.target_clause_id not in by_id:
                continue
            target = by_id[a.target_clause_id]
            user = (f"Corrigendum sentence:\n{a.sentence}\n\nTarget clause {target.clause_id} text:\n"
                    f"{target.versions[0].text}")
            try:
                raw = provider.complete_json(AMEND_SYSTEM, user, {}, {"clause_id": a.target_clause_id,
                                                                      "clause_text": a.sentence})
            except LLMError:
                continue          # stays 'unparsed'; never falls back to demo
            for k, op in enumerate(raw.get("operations", []) or [], 1):
                if op.get("op") != "replace_words" or not op.get("old_text"):
                    continue
                drafts.append(Amendment(
                    amend_id=f"{a.amend_id}-AI{k}", source_label=a.source_label, source_doc_id=a.source_doc_id,
                    source_page=a.source_page, target_clause_id=op.get("target_clause_id", a.target_clause_id),
                    op="replace_words", old_text=norm_text(op["old_text"]), new_text=norm_text(op.get("new_text", "")),
                    sentence=a.sentence, parsed_by="ai", status="pending_review",
                    note=f"AI-parsed draft ({provider.name}/{provider.model}, {AMEND_PROMPT_VERSION}). "
                         f"Not applied until a human approves it."))
    return drafts


def build_register(documents: list[Document], provider, inputs: Optional[Inputs] = None,
                   decisions: Optional[HumanDecisions] = None,
                   previous: Optional[ContractRegister] = None,
                   contract_id: str = "SAMPLE-APPENDIX-B") -> ContractRegister:
    inputs = inputs or (previous.inputs if previous else Inputs())
    decisions = decisions or (previous.decisions if previous else HumanDecisions())
    reg = ContractRegister(contract_id=contract_id, mode=provider.name, provider_label=provider_label(provider),
                           documents=documents, inputs=inputs, decisions=decisions)
    if previous:
        reg.audit = list(previous.audit)
        reg.interpretations = list(previous.interpretations)

    # 1-2. segment
    contract_clauses, corr_clauses = [], []
    for d in documents:
        clauses, warns = segment(d)
        reg.warnings += d.warnings + warns
        for c in clauses:
            (corr_clauses if c.kind == "corrigendum" else contract_clauses).append(c)
    ids = [c.clause_id for c in contract_clauses if c.kind == "clause"]
    dup_ids = sorted({i for i in ids if ids.count(i) > 1})
    for cid in dup_ids:
        reg.warnings.append(f"{cid} appears in more than one document; check which is current. Its obligations "
                            f"are blocked and amendments to it are not applied until this is resolved.")

    # 3. amendments (deterministic) + live-mode AI drafts for non-standard wording
    drafts = _ai_parse_unparsed(provider, corr_clauses, contract_clauses, decisions)
    infos, amendments, warns = amend_mod.apply_amendments(contract_clauses, corr_clauses, decisions,
                                                          inputs.bid_due_date, extra=drafts)
    reg.corrigenda, reg.amendments = infos, amendments
    reg.warnings += warns
    reg.clauses = contract_clauses + corr_clauses
    reg.precedence = amend_mod.precedence_rules(contract_clauses)

    # 4-5. extract + validate
    corpus = [c.clause_id for c in reg.clauses]
    prev_obs = {o.obligation_id: o for o in (previous.obligations if previous else [])}
    prev_clause_sha = {c.clause_id: c.current.sha256 for c in (previous.clauses if previous else [])}
    for c in contract_clauses:
        if c.kind != "clause":
            continue
        if previous and prev_clause_sha.get(c.clause_id) == c.current.sha256 and \
                any(o.clause_id == c.clause_id for o in prev_obs.values()):
            kept = [o.model_copy(deep=True) for o in prev_obs.values() if o.clause_id == c.clause_id]
            for o in kept:
                o.flags = [f for f in o.flags if not f.code.startswith("R")]
                validate_obligation(o, c.current.text, corpus, c)
            reg.obligations += kept
            prev_status = next((x for x in previous.extraction if x.clause_id == c.clause_id), None)
            if prev_status:
                reg.extraction.append(prev_status)
            continue
        obs, status = extract_clause(c, provider, amendments)
        first_copy = next(x for x in contract_clauses if x.clause_id == c.clause_id)
        if c.clause_id in dup_ids and c is not first_copy:
            # Phase 5 fix B11: unique ids for a second copy of the same clause number
            for o in obs:
                o.obligation_id = o.obligation_id.replace(f"OBL-{c.clause_id.replace(' ', '')}-",
                                                          f"OBL-{c.clause_id.replace(' ', '')}@{c.doc_id}-")
        for o in obs:
            validate_obligation(o, c.current.text, corpus, c)
            old = prev_obs.get(o.obligation_id)
            if old and old.review.status == "approved":
                reg.audit.append(AuditEvent(actor="system", role="system", action="approval_reset",
                                            target_id=o.obligation_id, before="approved", after="draft",
                                            comment=f"{c.clause_id} text changed (now v{c.current.version}); "
                                                    f"the earlier approval does not carry over."))
        reg.obligations += obs
        reg.extraction.append(status)

    for o in reg.obligations:
        if o.clause_id in dup_ids and not any(f.code == "DUPLICATE_CLAUSE_ID" for f in o.flags):
            o.flags.append(Flag(code="DUPLICATE_CLAUSE_ID", severity="critical", blocking=True,
                                message=f"{o.clause_id} appears in more than one document ({o.evidence.doc_id} is one). "
                                        f"Resolve which copy is current before approving."))
    keep = {o.obligation_id for o in reg.obligations}
    reg.interpretations = [i for i in reg.interpretations if i.obligation_id in keep]
    # 6. risks
    reg.risks = risk_rules.evaluate(reg)
    if previous:
        st = {(r.rule_code, r.title): r.status for r in previous.risks}
        for r in reg.risks:
            r.status = st.get((r.rule_code, r.title), r.status)
    return reg


def run_sample(provider, inputs: Optional[Inputs] = None) -> ContractRegister:
    return build_register(load_sample_documents(), provider, inputs)


# ------------------------------------------------------------------ amendment decisions (need a rebuild)
def _need(reviewer: str, role: Role):
    if not reviewer.strip():
        raise ReviewError("Reviewer name is required.")
    if role not in ("contracts_manager", "legal"):
        raise ReviewError("Only a Contracts Manager or Legal reviewer can decide amendments.")


def decide_amendment(reg: ContractRegister, provider, action: str, reviewer: str, role: Role, *,
                     amend_id: str = "", order: Optional[list[str]] = None, target: str = "",
                     old_text: str = "", new_text: str = "", source_label: str = "",
                     sentence: str = "", comment: str = "") -> ContractRegister:
    """Record a human amendment decision, then rebuild the register so it takes effect."""
    _need(reviewer, role)
    d = reg.decisions.model_copy(deep=True)
    if action == "confirm_order":
        known = {c.clause_id for c in reg.corrigenda}
        if not order or set(order) != known:
            raise ReviewError(f"Order must list exactly: {sorted(known)}")
        before, d.amendment_order = list(d.amendment_order), list(order)
        after = order
    elif action == "approve_ai":
        a = next((a for a in reg.amendments if a.amend_id == amend_id and a.parsed_by == "ai"), None)
        if a is None:
            raise ReviewError("No AI-parsed amendment with that id.")
        before, after = a.status, "approved for application"
        d.approved_ai_amendments.append(amend_id)
    elif action == "reject":
        before, after = amend_id, "rejected"
        d.rejected_amendments.append(amend_id)
    elif action == "record_manual":
        if not (target and old_text and source_label):
            raise ReviewError("Target clause, exact old words and the corrigendum label are required.")
        # D35 safeguard: the original document reference must be retained, so the corrigendum
        # named must actually be in the document set.
        src = next((c for c in reg.corrigenda if c.clause_id == source_label), None)
        if src is None:
            raise ReviewError(f"\"{source_label}\" is not a corrigendum in the document set. "
                              f"Known: {[c.clause_id for c in reg.corrigenda]}")
        n = len(d.manual_amendments) + 1
        amend_id = f"AMD-MAN-{n:02d}"
        at = now_iso()
        d.manual_amendments.append(Amendment(
            amend_id=amend_id, source_label=source_label,
            source_doc_id=src.doc_id, source_page=src.page,
            target_clause_id=target, op="replace_words", old_text=norm_text(old_text),
            new_text=norm_text(new_text), sentence=norm_text(sentence), parsed_by="human",
            status="pending_review", note=f"Recorded manually by {reviewer} ({role}) at {at}. {comment}".strip(),
            recorded_by=reviewer, recorded_role=role, recorded_at=at))
        before = {"clause": target, "text": norm_text(old_text)}
        after = {"clause": target, "text": norm_text(new_text), "source": f"{source_label} ({src.doc_id} p.{src.page})",
                 "corrigendum_sentence": norm_text(sentence)}
    else:
        raise ReviewError(f"Unknown action {action}")
    reg.audit.append(AuditEvent(actor=reviewer, role=role, action=f"amendment_{action}",
                                target_id=amend_id or source_label or "corrigenda", before=before, after=after,
                                comment=comment))
    return build_register(reg.documents, provider, reg.inputs, d, previous=reg, contract_id=reg.contract_id)
