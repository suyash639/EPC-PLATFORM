"""Versioned prompts. The same JSON contract is used by live providers and demo fixtures."""
from __future__ import annotations

PROMPT_VERSION = "extract-v2"
# v2 (Phase 6A post-review): v1 never told the model which obligation fields are required. Groq's JSON mode
# does not enforce a schema, so the first live run failed 13 of 14 clauses on missing 'summary' /
# 'obligated_party'. That measured the prompt, not the model. The output contract itself is unchanged.

CATEGORIES = ["time", "guarantee", "payment", "advance", "retention", "ld", "price", "material",
              "notice", "variation", "dlp", "recovery", "liability"]
TYPES = ["deadline", "rate_rule", "cap", "restriction", "right_of_owner", "condition", "duration"]
RELATIONSHIPS = ["in_addition_to", "disapplies", "overrides", "references", "subject_to"]

# Parameter registry (design §3). The validator rejects missing required keys and unknown keys.
# Key = category for notice clauses; otherwise 'deadline' for deadlines; otherwise category.
PARAM_REGISTRY: dict[str, dict[str, list[str]]] = {
    "deadline":  {"required": ["offset_value", "offset_unit", "from_event"], "optional": ["action"]},
    "ld":        {"required": ["rate_pct", "rate_basis", "period", "part_period_rounding"],
                  "optional": ["cap_pct", "cap_basis"]},
    "guarantee": {"required": ["amount_pct", "amount_basis", "validity_offset_value", "validity_offset_unit",
                               "validity_from_event"], "optional": ["instrument"]},
    "advance":   {"required": ["max_pct", "amount_basis", "interest_pct_pa", "interest_type",
                               "recovery_start_pct", "recovery_end_pct", "recovery_method"],
                  "optional": ["security"]},
    "retention": {"required": ["retention_pct", "retention_basis", "release_event"], "optional": []},
    "price":     {"required": ["price_basis"], "optional": ["scope", "formula_ref", "condition",
                                                            "applies_during_eot"]},
    "material":  {"required": ["threshold_value", "threshold_unit", "wastage_allowance_pct",
                               "recovery_multiplier", "recovery_rate_basis"], "optional": ["supplied_by"]},
    "notice":    {"required": ["days", "from_event", "recipient", "form", "consequence"], "optional": []},
    "variation": {"required": ["band_pct", "band_basis", "rate_basis", "eot_allowed"], "optional": []},
    "dlp":       {"required": ["options", "combine"], "optional": []},
    "recovery":  {"required": ["scope"], "optional": []},
    "liability": {"required": ["cap_pct", "cap_basis"], "optional": ["exclusions", "excluded_losses"]},
    "time":      {"required": [], "optional": ["mode"]},
    "payment":   {"required": [], "optional": []},
}


def registry_key(category: str, obligation_type: str) -> str:
    if category == "notice":
        return "notice"
    return "deadline" if obligation_type == "deadline" else category


SYSTEM = f"""You extract contractual obligations from ONE clause of an EPC contract into JSON.
Rules:
- Output JSON only: {{"obligations": [ ... ]}}. Return {{"obligations": []}} if the clause creates none.
- Each obligation is an object with EXACTLY these fields (no others):
    required: "category", "obligation_type", "obligated_party" ("Owner", "Contractor" or the named party),
              "summary" (one plain sentence), "parameters" (object, see below), "quote"
    optional: "beneficiary", "trigger" (object), "conditions" (list of strings), "consequence" (string),
              "relationships" (list of {{"type": ..., "target": "SCC x.y", "scope": "..."}}),
              "consumers" (list of strings)
- If the clause does not name who must act, still give your best reading in "obligated_party"; a person
  verifies it against the text.
- For each obligation give "quote": the exact sentence(s) from the clause text that support it, copied
  character for character. Do not paraphrase the quote.
- Every number in "parameters" must appear in the clause text. Do not compute or infer numbers.
- If the clause is silent on something the parameter list needs, use the string "not_stated". Never guess.
- Record words like "in addition to", "notwithstanding", "shall not apply" as "relationships" with a type
  from {RELATIONSHIPS}. Do NOT decide their legal effect.
- Do not apply amendments or corrigenda; read only the text given.
- category in {CATEGORIES}; obligation_type in {TYPES}.
- "parameters" keys per key = (category=='notice' ? 'notice' : obligation_type=='deadline' ? 'deadline' : category):
{chr(10).join(f'    {k}: required {v["required"]}, optional {v["optional"]}' for k, v in PARAM_REGISTRY.items())}
- percentages as numbers without % (0.5 not "0.5%"); offsets as numbers with a unit word.
"""

OBLIGATION_SCHEMA = {
    "type": "object",
    "properties": {"obligations": {"type": "array", "items": {"type": "object", "properties": {
        "category": {"type": "string", "enum": CATEGORIES},
        "obligation_type": {"type": "string", "enum": TYPES},
        "obligated_party": {"type": "string"}, "beneficiary": {"type": "string"},
        "summary": {"type": "string"}, "trigger": {"type": "object"}, "parameters": {"type": "object"},
        "conditions": {"type": "array", "items": {"type": "string"}}, "consequence": {"type": "string"},
        "relationships": {"type": "array", "items": {"type": "object"}},
        "quote": {"type": "string"}, "consumers": {"type": "array", "items": {"type": "string"}}},
        "required": ["category", "obligation_type", "obligated_party", "summary", "parameters", "quote"]}}},
    "required": ["obligations"],
}


def user_prompt(clause_id: str, title: str, text: str) -> str:
    return f"Clause id: {clause_id}\nTitle: {title}\nClause text:\n<<<\n{text}\n>>>"


AMEND_PROMPT_VERSION = "amend-v1"
AMEND_SYSTEM = """You read ONE corrigendum sentence and describe the change it makes, as JSON:
{"operations": [{"target_clause_id": "SCC x.y", "op": "replace_words", "old_text": "...", "new_text": "..."}]}
old_text must be words that appear in the target clause text provided, copied exactly. If you cannot tell
exactly which words change, return {"operations": []}. Do not guess."""
