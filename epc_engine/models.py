"""Pydantic schema: the single source of truth for every record in a contract register.

Provenance vocabulary used throughout:
  [AI]    model interpretation (live provider) or demo reference extraction -> always a draft
  [Calc]  deterministic Python on stated inputs
  [Human] a decision recorded by a named reviewer with a role
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------- helpers
_QUOTES = {"“": '"', "”": '"', "‘": "'", "’": "'", " ": " ",
           "–": "-", "—": "-", "−": "-"}


def norm_text(s: str) -> str:
    """Canonical text form used for hashing, quote matching and amendment matching."""
    for k, v in _QUOTES.items():
        s = s.replace(k, v)
    return re.sub(r"\s+", " ", s).strip()


def sha256_text(s: str) -> str:
    return hashlib.sha256(norm_text(s).encode("utf-8")).hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


Role = Literal["contracts_manager", "legal", "finance"]
ROLE_LABELS = {"contracts_manager": "Contracts Manager", "legal": "Legal", "finance": "Finance"}


# ---------------------------------------------------------------- documents & clauses
class Page(BaseModel):
    number: int                      # 1-based
    text: str
    has_text_layer: bool = True


class Document(BaseModel):
    doc_id: str
    filename: str
    doc_type: Literal["contract", "corrigendum", "unknown"] = "unknown"
    sha256: str = ""
    page_count: int = 0
    pages: list[Page] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PageSpan(BaseModel):
    offset: int                      # char offset in the v1 text where this page's text starts
    page: int


class ClauseVersion(BaseModel):
    version: int
    text: str
    sha256: str
    created_by_amendment: Optional[str] = None


class Clause(BaseModel):
    clause_id: str                   # "SCC 12.1", "Corrigendum No. 2", "PREAMBLE:<doc>"
    kind: Literal["clause", "corrigendum", "preamble"] = "clause"
    title: str = ""
    heading_meta: str = ""           # e.g. "(issued 10 days before the bid due date)"
    doc_id: str
    page_start: int
    page_end: int
    page_spans: list[PageSpan] = Field(default_factory=list)
    versions: list[ClauseVersion]

    @property
    def current(self) -> ClauseVersion:
        return self.versions[-1]

    def page_for_offset(self, offset: int) -> int:
        page = self.page_start
        for span in self.page_spans:
            if span.offset <= offset:
                page = span.page
        return page


# ---------------------------------------------------------------- amendments
AmendStatus = Literal["applied", "failed_not_found", "failed_ambiguous", "conflict",
                      "order_unresolved", "pending_review", "unparsed", "rejected"]


class CorrigendumInfo(BaseModel):
    clause_id: str                   # "Corrigendum No. 2"
    number: int
    doc_id: str
    page: int
    issue_date: Optional[date] = None
    effective_date: Optional[date] = None
    relative_days: Optional[int] = None     # -10 = "10 days before"
    relative_anchor: Optional[str] = None   # "bid due date"
    supersedes: list[int] = Field(default_factory=list)
    order_rank: Optional[int] = None
    order_basis: str = ""


class Amendment(BaseModel):
    amend_id: str
    source_label: str                # "Corrigendum No. 2"
    source_doc_id: str
    source_page: int
    target_clause_id: str
    op: Literal["replace_words", "delete_clause", "unknown"]
    old_text: str = ""
    new_text: str = ""
    sentence: str = ""               # the corrigendum sentence this op came from (evidence)
    parsed_by: Literal["deterministic", "ai", "human", "none"] = "deterministic"
    status: AmendStatus = "pending_review"
    note: str = ""
    resulting_version: Optional[int] = None
    # human-recorded amendments (D35 safeguard): who, in what role, when
    recorded_by: str = ""
    recorded_role: str = ""
    recorded_at: str = ""


class PrecedenceRule(BaseModel):
    rule: str
    basis: Literal["contract", "assumption"]
    source: str                      # clause id or assumption id


# ---------------------------------------------------------------- obligations
class Flag(BaseModel):
    code: str
    severity: Literal["critical", "high", "medium", "low", "info"]
    message: str
    blocking: bool = False
    requires_role: Optional[Role] = None


class Evidence(BaseModel):
    doc_id: str
    page: Optional[int] = None
    quote: str
    char_start: Optional[int] = None


class AmendmentEvidence(BaseModel):
    amend_id: str
    source: str
    doc_id: str
    page: int
    old_text: str
    new_text: str
    parsed_by: str
    recorded_by: str = ""
    recorded_role: str = ""
    recorded_at: str = ""


class Provenance(BaseModel):
    origin: Literal["ai", "demo_reference", "human_edit"]
    provider: str
    model: str = ""
    prompt_version: str = ""
    at: str = Field(default_factory=now_iso)


class Validation(BaseModel):
    schema_ok: bool = True
    quote_found: bool = False
    numbers_grounded: bool = False
    ungrounded_numbers: list[float] = Field(default_factory=list)
    refs_resolved: bool = True
    missing_refs: list[str] = Field(default_factory=list)
    missing_params: list[str] = Field(default_factory=list)
    unknown_params: list[str] = Field(default_factory=list)


class FieldDecision(BaseModel):
    """A reviewer's decision on one field whose evidence the validator could not settle (Phase 6A)."""
    action: Literal["confirmed", "overridden"]   # "overridden" only in registers saved before D53; ignored
    value: Any = None                 # the value the decision was made on; a later edit voids it
    reviewer: str
    role: str
    at: str = Field(default_factory=now_iso)
    comment: str


class FieldEvidence(BaseModel):
    """Field-level evidence for one financially significant parameter or for the responsible party.

    status:
      supported     the wording next to the value says it plays this role (deterministic check)
      not_stated    the extraction says the clause is silent, and the validator found nothing either
      unverified    the wording does not settle it: approval is blocked until a reviewer confirms
      contradicted  the wording says otherwise: blocked until edited (and re-validated) or rejected; no override (D53)
      not_found     the value does not occur in the clause at all
    """
    field: str                        # "rate_pct", "options[0].months", "obligated_party", "supplied_by"
    value: Any = None
    unit: str = ""
    meaning: str = ""
    source_text: str = ""             # exact supporting text from the clause (current version)
    clause_id: str = ""
    clause_version: int = 0
    page: Optional[int] = None
    source: str = ""                  # e.g. "SCC 12.1 v2, words from Corrigendum No. 2 (corrigendum_2 p.1)"
    status: Literal["supported", "not_stated", "unverified", "contradicted", "not_found"] = "unverified"
    reason: str = ""
    method: str = "deterministic"
    action: str = ""                  # party evidence: the duty, e.g. "shall furnish"
    object: str = ""                  # party evidence: what it applies to
    decision: Optional[FieldDecision] = None

    @property
    def open(self) -> bool:
        return self.status in ("unverified", "contradicted") and self.decision is None


class Relationship(BaseModel):
    type: Literal["in_addition_to", "disapplies", "overrides", "references", "subject_to"]
    target: str
    scope: str = ""


class ReviewEdit(BaseModel):
    field: str
    before: Any = None
    after: Any = None


class Review(BaseModel):
    status: Literal["draft", "approved", "rejected", "needs_legal"] = "draft"
    reviewer: str = ""
    role: Optional[Role] = None
    at: str = ""
    comment: str = ""
    edits: list[ReviewEdit] = Field(default_factory=list)


Category = Literal["time", "guarantee", "payment", "advance", "retention", "ld", "price",
                   "material", "notice", "variation", "dlp", "recovery", "liability"]
ObligationType = Literal["deadline", "rate_rule", "cap", "restriction", "right_of_owner",
                         "condition", "duration"]


class Obligation(BaseModel):
    obligation_id: str
    clause_id: str
    clause_version: int
    category: Category
    obligation_type: ObligationType
    obligated_party: str
    beneficiary: str = ""
    summary: str
    trigger: dict[str, Any] = Field(default_factory=dict)
    parameters: dict[str, Any] = Field(default_factory=dict)
    conditions: list[str] = Field(default_factory=list)
    consequence: str = ""
    relationships: list[Relationship] = Field(default_factory=list)
    evidence: Evidence
    amendment_evidence: list[AmendmentEvidence] = Field(default_factory=list)
    provenance: Provenance
    validation: Validation = Field(default_factory=Validation)
    field_evidence: list[FieldEvidence] = Field(default_factory=list)
    flags: list[Flag] = Field(default_factory=list)
    review: Review = Field(default_factory=Review)
    consumers: list[str] = Field(default_factory=list)

    @property
    def blocked(self) -> bool:
        """Approval is impossible while any blocking flag is open."""
        return any(f.blocking for f in self.flags)

    @property
    def calc_blocking_flags(self) -> list["Flag"]:
        """Flags that stop this obligation feeding any calculation, even as a preview (Phase 6A).
        Everything blocking, except a responsible party that is merely unconfirmed: the numbers are
        grounded, the result stays a preview, and approval stays impossible until a person confirms."""
        return [f for f in self.flags if f.blocking and f.code != "PARTY_UNVERIFIED"]

    def evidence_for(self, field: str) -> Optional["FieldEvidence"]:
        return next((e for e in self.field_evidence if e.field == field), None)

    @property
    def requires_legal(self) -> bool:
        return any(f.requires_role == "legal" for f in self.flags)

    @property
    def tag(self) -> str:
        if self.review.status == "approved":
            return "[Human]"
        return "[AI]"


class ExtractionStatus(BaseModel):
    clause_id: str
    clause_version: int
    status: Literal["ok", "no_obligations", "failed", "not_available_in_demo"]
    message: str = ""


# ---------------------------------------------------------------- calc, risks, audit
class CalcResult(BaseModel):
    name: str
    value: Any = None
    display: str = ""
    formula: str = ""
    inputs: dict[str, Any] = Field(default_factory=dict)
    source_clauses: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    basis_status: Literal["approved", "preview", "missing", "needs_reviewer_choice", "blocked",
                          "invalid_input"] = "preview"
    notes: list[str] = Field(default_factory=list)
    tag: str = "[Calc]"


class Risk(BaseModel):
    risk_id: str
    rule_code: str
    title: str
    severity: Literal["critical", "high", "medium", "low"]
    why_severity: str
    rationale: str
    clauses: list[str] = Field(default_factory=list)
    requires_role: Role = "contracts_manager"
    route_to: list[str] = Field(default_factory=list)
    status: Literal["open", "acknowledged", "sent_to_legal", "closed"] = "open"


class AuditEvent(BaseModel):
    at: str = Field(default_factory=now_iso)
    actor: str
    role: str
    action: str
    target_id: str
    before: Any = None
    after: Any = None
    comment: str = ""


class Interpretation(BaseModel):
    """A reviewer's choice where the contract text is silent or ambiguous (e.g. SCC 12.3 rounding)."""
    obligation_id: str
    field: str
    value: str
    reviewer: str
    role: Role
    at: str = Field(default_factory=now_iso)
    comment: str = ""


class Inputs(BaseModel):
    contract_price_cr: float = Field(default=100.0, gt=0)   # A1: illustrative; must be positive
    loa_date: date = date(2027, 1, 1)           # illustrative
    bid_due_date: Optional[date] = None
    actual_mc_date: Optional[date] = None
    actual_fa_date: Optional[date] = None
    advance_disbursed_date: Optional[date] = None   # A15: default = LOA


class HumanDecisions(BaseModel):
    """Decisions that change how documents are processed; re-applied on every pipeline run."""
    amendment_order: list[str] = Field(default_factory=list)       # confirmed corrigendum ids, in order
    approved_ai_amendments: list[str] = Field(default_factory=list)  # amend_ids approved by a human
    rejected_amendments: list[str] = Field(default_factory=list)
    manual_amendments: list["Amendment"] = Field(default_factory=list)  # recorded by a human reviewer


class ContractRegister(BaseModel):
    contract_id: str
    mode: str                                     # "demo" | "groq" | "gemini"
    provider_label: str
    documents: list[Document] = Field(default_factory=list)
    clauses: list[Clause] = Field(default_factory=list)
    corrigenda: list[CorrigendumInfo] = Field(default_factory=list)
    amendments: list[Amendment] = Field(default_factory=list)
    precedence: list[PrecedenceRule] = Field(default_factory=list)
    obligations: list[Obligation] = Field(default_factory=list)
    extraction: list[ExtractionStatus] = Field(default_factory=list)
    risks: list[Risk] = Field(default_factory=list)
    interpretations: list[Interpretation] = Field(default_factory=list)
    decisions: HumanDecisions = Field(default_factory=HumanDecisions)
    inputs: Inputs = Field(default_factory=Inputs)
    audit: list[AuditEvent] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    # lookups
    def clause(self, clause_id: str) -> Optional[Clause]:
        return next((c for c in self.clauses if c.clause_id == clause_id), None)

    def obligation(self, obligation_id: str) -> Optional[Obligation]:
        return next((o for o in self.obligations if o.obligation_id == obligation_id), None)

    def obligations_for(self, clause_id: str) -> list[Obligation]:
        return [o for o in self.obligations if o.clause_id == clause_id]

    def interpretation(self, obligation_id: str, field: str) -> Optional[Interpretation]:
        hits = [i for i in self.interpretations if i.obligation_id == obligation_id and i.field == field]
        return hits[-1] if hits else None
