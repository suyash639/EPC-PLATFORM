"""Contract Intelligence Engine: Streamlit UI (six screens, design §9).

Run:  streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import difflib
import html
import json
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from epc_engine import review, store  # noqa: E402
from epc_engine.ingest import load_pdf, load_pdf_bytes  # noqa: E402
from epc_engine.llm.base import ConfigError  # noqa: E402
from epc_engine.llm.factory import get_provider, provider_label  # noqa: E402
from epc_engine.models import ROLE_LABELS, ContractRegister, Inputs  # noqa: E402
from epc_engine.pipeline import SAMPLE_DIR, SAMPLE_FILES, build_register, decide_amendment  # noqa: E402
from epc_engine.review import ReviewError  # noqa: E402
from epc_engine.rules import dates, money  # noqa: E402
from epc_engine.rules.money import ROUNDING_CHOICES  # noqa: E402

st.set_page_config(page_title="Contract Intelligence Engine", layout="wide")

VARIANTS = {
    "Corrigendum No. 3, non-standard wording": SAMPLE_DIR / "variants" / "corrigendum_3_reworded.pdf",
    "Corrigendum No. 3, wrong clause / words not found": SAMPLE_DIR / "variants" / "corrigendum_3_wrong_words.pdf",
    "Corrigendum No. 3, undated, same clause as No. 2": SAMPLE_DIR / "variants" / "corrigendum_3_undated_same_clause.pdf",
    "Contract with page 2 as an image (no text layer)": SAMPLE_DIR / "variants" / "appendix_b_scc_page2_image_only.pdf",
    "Contract extract with unrecognised numbering": SAMPLE_DIR / "variants" / "odd_numbering.pdf",
}
SEV_ICON = {"critical": "🟥 CRITICAL", "high": "🟧 HIGH", "medium": "🟨 MEDIUM", "low": "⬜ LOW"}
STATUS_ICON = {"draft": "📝 draft", "approved": "✅ approved", "rejected": "❌ rejected", "needs_legal": "⚖️ legal"}
BASIS = {"approved": "✅ from approved obligations (illustrative exposure, not an approved liability)", "preview": "⚠️ PREVIEW (unapproved inputs)",
         "missing": "⛔ cannot calculate", "needs_reviewer_choice": "✋ reviewer must choose",
         "blocked": "⛔ blocked: source evidence failed or is unconfirmed", "invalid_input": "⛔ invalid input"}

from epc_engine.llm.localconfig import load_local_env  # noqa: E402

load_local_env()   # git-ignored .env; values never shown

ss = st.session_state
ss.setdefault("reg", None)
ss.setdefault("provider_name", (os.environ.get("LLM_PROVIDER") or "demo").lower())
ss.setdefault("msg", None)
ss.setdefault("reviewer_name", "Reviewer 1")


# ------------------------------------------------------------------ helpers
def provider_or_error():
    try:
        return get_provider(ss.provider_name), None
    except ConfigError as exc:
        return None, str(exc)


def flash(kind: str, text: str):
    ss.msg = (kind, text)


def show_flash():
    if ss.msg:
        kind, text = ss.msg
        getattr(st, kind)(text)
        ss.msg = None


def reviewer():
    return ss.get("reviewer_name", "").strip(), ss.get("reviewer_role", "contracts_manager")


def run_pipeline(docs, previous=None):
    p, err = provider_or_error()
    if err:
        flash("error", err)
        return
    inputs = ss.reg.inputs if ss.reg else current_inputs()
    with st.spinner("Segmenting, applying corrigenda, extracting, validating…"):
        ss.reg = build_register(docs, p, inputs, previous=previous)
    flash("success", f"Processed {len(docs)} document(s): {len(ss.reg.obligations)} draft obligations.")


def current_inputs() -> Inputs:
    return Inputs(contract_price_cr=ss.get("cp", 100.0), loa_date=ss.get("loa", date(2027, 1, 1)),
                  bid_due_date=ss.get("bid_due") if ss.get("use_bid_due") else None)


def highlight(text: str, quote: str) -> str:
    t, q = html.escape(text), html.escape(quote)
    if q and q in t:
        t = t.replace(q, f"<mark>{q}</mark>", 1)
    return t


def word_diff(a: str, b: str) -> str:
    aw, bw = a.split(" "), b.split(" ")
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, aw, bw).get_opcodes():
        if op == "equal":
            out.append(html.escape(" ".join(aw[i1:i2])))
        else:
            if i2 > i1:
                out.append(f"<del style='color:#b00'>{html.escape(' '.join(aw[i1:i2]))}</del>")
            if j2 > j1:
                out.append(f"<ins style='color:#060;font-weight:600'>{html.escape(' '.join(bw[j1:j2]))}</ins>")
    return " ".join(out)


def calc_block(r, show_assumptions=True):
    st.markdown(f"**{r.name}**: {r.display}  `[Calc]` · {BASIS[r.basis_status]}")
    if r.formula:
        st.caption(f"Formula: {r.formula}")
    if r.source_clauses:
        st.caption("Source: " + ", ".join(dict.fromkeys(r.source_clauses)))
    for n in r.notes:
        st.caption("• " + n)
    if show_assumptions:
        for a in r.assumptions:
            st.caption("Assumption: " + a)


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Contract Intelligence Engine")
    choice = st.selectbox("Extraction mode", ["demo", "groq", "gemini"],
                          index=["demo", "groq", "gemini"].index(ss.provider_name)
                          if ss.provider_name in ("demo", "groq", "gemini") else 0,
                          help="Live modes read GROQ_/GEMINI_ API key and model from environment variables.")
    if choice != ss.provider_name:
        ss.provider_name = choice
    prov, perr = provider_or_error()
    if perr:
        st.error(perr)
    elif prov.is_live:
        st.success(provider_label(prov))
    else:
        st.info("**DEMO MODE**: hand-authored reference extractions for the fictional Appendix B sample. "
                "Not model output; says nothing about model accuracy.")
    if ss.reg and ss.reg.mode != (prov.name if prov else None):
        st.warning(f"The register on screen was built in **{ss.reg.mode}** mode. Re-run to use the selected mode.")

    st.subheader("Reviewer")
    st.text_input("Name", key="reviewer_name")
    st.selectbox("Role", list(ROLE_LABELS), format_func=ROLE_LABELS.get, key="reviewer_role")
    st.warning("**Prototype simulation, not authentication.** Name and role are typed here and are not "
               "verified. Approvals and the audit log in this prototype cannot be attributed to a real, "
               "authenticated person (A14).")

    st.subheader("Contract inputs")
    st.number_input("Contract Price (₹ Cr): illustrative (A1)", min_value=1.0, value=100.0, step=10.0, key="cp")
    st.date_input("LOA date", value=date(2027, 1, 1), key="loa")
    st.checkbox("Enter bid due date (used to order corrigenda with relative dates)", key="use_bid_due")
    if ss.get("use_bid_due"):
        st.date_input("Bid due date", value=date(2026, 11, 30), key="bid_due")
    if ss.reg:
        new = current_inputs()
        old = ss.reg.inputs
        if (new.contract_price_cr, new.loa_date) != (old.contract_price_cr, old.loa_date):
            ss.reg.inputs.contract_price_cr, ss.reg.inputs.loa_date = new.contract_price_cr, new.loa_date
        if new.bid_due_date != old.bid_due_date and prov:
            ss.reg.inputs.bid_due_date = new.bid_due_date
            ss.reg = build_register(ss.reg.documents, prov, ss.reg.inputs, previous=ss.reg)

    st.subheader("Save / load")
    if ss.reg and st.button("Save register to workspace/"):
        flash("success", f"Saved to {store.save(ss.reg)}")
    up = st.file_uploader("Load a saved register (.json)", type=["json"], key="load_json")
    if up is not None and st.button("Load"):
        ss.reg = ContractRegister.model_validate_json(up.getvalue())
        gone = review.revalidate_loaded(ss.reg)        # stored approvals are not trusted (D49 safeguard)
        flash("warning" if gone else "success",
              "Register loaded and re-validated." + (f" Approval withdrawn (no longer passes validation): "
                                                      f"{', '.join(gone)}." if gone else ""))

st.title("Contract Intelligence Engine: obligation register")
st.caption("Tags: **[AI]** model or demo-reference interpretation (always a draft) · **[Calc]** deterministic "
           "Python on stated inputs · **[Human]** approved by a named reviewer. ₹ figures are illustrative "
           "exposure on an illustrative Contract Price, not amounts payable.")
show_flash()

tabs = st.tabs(["1 · Documents", "2 · Clauses & amendments", "3 · Obligation register", "4 · Dates & money",
                "5 · Risks", "6 · Audit & export"])

# ------------------------------------------------------------------ 1. documents
with tabs[0]:
    c1, c2 = st.columns([1, 1])
    with c1:
        st.markdown("**Fictional sample** (generated from assignment Appendix B, D29): SCC (3 pages) and "
                    "Corrigendum No. 2 as a separate document.")
        picked = st.multiselect("Add failure-case variants (Phase 5 demonstrations)", list(VARIANTS))
        if st.button("▶ Load sample and run", type="primary"):
            docs = [load_pdf(p) for p in SAMPLE_FILES]
            for name in picked:
                v = load_pdf(VARIANTS[name])
                if "Contract" in name:      # replaces the clean contract
                    docs[0] = v
                else:
                    docs.append(v)
            ss.reg = None
            run_pipeline(docs)
            st.rerun()
    with c2:
        files = st.file_uploader("Or upload your own PDFs (contract + corrigenda)", type=["pdf"],
                                 accept_multiple_files=True)
        if files and st.button("▶ Run on uploaded PDFs"):
            try:
                docs = [load_pdf_bytes(f.getvalue(), f.name) for f in files]
                ss.reg = None
                run_pipeline(docs)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        st.caption("In demo mode, text that is not the exact sample returns 'not available in demo mode'. "
                   "Nothing is invented (E13).")

    reg = ss.reg
    if reg:
        rows = []
        for d in reg.documents:
            n = sum(1 for c in reg.clauses if c.doc_id == d.doc_id and c.kind != "preamble")
            rows.append({"Document": d.filename, "Type": d.doc_type, "Pages": d.page_count, "Clauses": n,
                         "Warnings": " | ".join(d.warnings) or "—"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        ok = sum(1 for x in reg.extraction if x.status in ("ok", "no_obligations"))
        st.markdown(f"Extraction: **{ok}/{len(reg.extraction)}** clauses processed · mode **{reg.mode}** · "
                    f"{len(reg.obligations)} obligations · {len(reg.risks)} risks")
        for w in reg.warnings:
            st.warning(w)
        for x in reg.extraction:
            if x.status in ("failed", "not_available_in_demo"):
                st.error(f"{x.clause_id} (v{x.clause_version}): {x.message}")

# ------------------------------------------------------------------ 2. clauses & amendments
with tabs[1]:
    reg = ss.reg
    if not reg:
        st.info("Load documents first.")
    else:
        st.subheader("Corrigenda and order")
        st.dataframe(pd.DataFrame([{
            "Corrigendum": c.clause_id, "Doc / page": f"{c.doc_id} p.{c.page}", "Rank": c.order_rank,
            "Issue date": c.issue_date or (f"{-c.relative_days} days before {c.relative_anchor}"
                                           if c.relative_days and c.relative_days < 0 else
                                           (f"{c.relative_days} days after {c.relative_anchor}" if c.relative_days else "not stated")),
            "Effective date": c.effective_date or "not stated", "Order basis": c.order_basis}
            for c in reg.corrigenda]), hide_index=True, width="stretch")

        st.subheader("Amendments")
        for a in reg.amendments:
            head = f"**{a.amend_id}** · {a.source_label} (p.{a.source_page}) → **{a.target_clause_id}** · " \
                   f"parsed by *{a.parsed_by}* · status **{a.status}**"
            body = f"{head}\n\nCorrigendum text: \"{a.sentence}\"\n\n{a.note}"
            if a.parsed_by == "human":
                body += (f"\n\nBefore: \"{a.old_text}\" → After: \"{a.new_text}\" · source {a.source_doc_id} "
                         f"p.{a.source_page} · recorded by {a.recorded_by} ({a.recorded_role}) at {a.recorded_at}")
            (st.success if a.status == "applied" else st.info if a.status == "rejected" else st.error)(body)
            if a.status in ("pending_review",) and a.parsed_by == "ai":
                st.caption(f'AI draft: replace "{a.old_text}" with "{a.new_text}"')
                if st.button(f"Approve AI draft {a.amend_id}", key=f"ai_{a.amend_id}"):
                    try:
                        ss.reg = decide_amendment(reg, provider_or_error()[0], "approve_ai", *reviewer(),
                                                  amend_id=a.amend_id)
                        st.rerun()
                    except ReviewError as exc:
                        st.error(str(exc))
            if a.status not in ("applied", "rejected"):
                if st.button(f"Reject {a.amend_id}", key=f"rej_{a.amend_id}"):
                    try:
                        ss.reg = decide_amendment(reg, provider_or_error()[0], "reject", *reviewer(),
                                                  amend_id=a.amend_id)
                        st.rerun()
                    except ReviewError as exc:
                        st.error(str(exc))

        if any(a.status == "order_unresolved" for a in reg.amendments):
            st.markdown("**Confirm corrigendum order** (earliest first). Numbering alone is not proof of sequence.")
            order = st.multiselect("Order", [c.clause_id for c in reg.corrigenda],
                                   default=[c.clause_id for c in reg.corrigenda], key="order_pick")
            note = st.text_input("Basis for the order (e.g. issue dates from the tender portal)", key="order_note")
            if st.button("Confirm order"):
                try:
                    ss.reg = decide_amendment(reg, provider_or_error()[0], "confirm_order", *reviewer(),
                                              order=order, comment=note)
                    st.rerun()
                except ReviewError as exc:
                    st.error(str(exc))

        unparsed = [a for a in reg.amendments if a.status == "unparsed"]
        if unparsed:
            with st.expander("Record an amendment manually (for wording the parser cannot read)", expanded=True):
                a = st.selectbox("Corrigendum sentence", unparsed, format_func=lambda a: f"{a.source_label}: {a.sentence}")
                tgt = st.text_input("Target clause", value=a.target_clause_id)
                old = st.text_input("Exact words to replace (must occur once in the clause)")
                new = st.text_input("Replacement words")
                if st.button("Record and apply"):
                    try:
                        ss.reg = decide_amendment(reg, provider_or_error()[0], "record_manual", *reviewer(),
                                                  source_label=a.source_label, target=tgt, old_text=old,
                                                  new_text=new, sentence=a.sentence)
                        st.rerun()
                    except ReviewError as exc:
                        st.error(str(exc))

        st.subheader("Precedence rules in use")
        st.dataframe(pd.DataFrame([{"Rule": r.rule, "Basis": "📄 contract" if r.basis == "contract" else
                                    "⚠️ ASSUMPTION", "Source": r.source} for r in reg.precedence]),
                     hide_index=True, width="stretch")

        st.subheader("Clauses")
        for c in reg.clauses:
            if c.kind != "clause":
                continue
            amended = len(c.versions) > 1
            label = (f"{c.clause_id} {c.title}: p.{c.page_start}" + (f"–{c.page_end}" if c.page_end != c.page_start else "")
                     + ("  ⚠️ AMENDED" if amended else ""))
            with st.expander(label, expanded=amended):
                if amended:
                    v = c.current
                    st.markdown(f"v1 → v{v.version} (by {v.created_by_amendment}):")
                    st.markdown(word_diff(c.versions[0].text, v.text), unsafe_allow_html=True)
                else:
                    st.write(c.current.text)
                    targeted = [a for a in reg.amendments if a.target_clause_id == c.clause_id]
                    if targeted:
                        st.caption("Not amended: " + "; ".join(f"{a.amend_id} {a.status}" for a in targeted))
                    else:
                        st.caption("✓ Not amended (no corrigendum names this clause).")

# ------------------------------------------------------------------ 3. register
with tabs[2]:
    reg = ss.reg
    if not reg:
        st.info("Load documents first.")
    else:
        counts = pd.Series([o.review.status for o in reg.obligations]).value_counts().to_dict()
        st.markdown(" · ".join(f"{STATUS_ICON[k]}: **{v}**" for k, v in counts.items()))
        f1, f2, f3 = st.columns(3)
        fs = f1.multiselect("Status", list(STATUS_ICON), default=[])
        fc = f2.multiselect("Category", sorted({o.category for o in reg.obligations}), default=[])
        ff = f3.checkbox("Only items with flags")
        obs = [o for o in reg.obligations if (not fs or o.review.status in fs) and (not fc or o.category in fc)
               and (not ff or o.flags)]
        st.dataframe(pd.DataFrame([{
            "ID": o.obligation_id, "Category": o.category, "Summary": o.summary,
            "Source": f"{o.clause_id} v{o.clause_version} p.{o.evidence.page}" +
                      (" + " + ", ".join(a.source for a in o.amendment_evidence) if o.amendment_evidence else ""),
            "Tag": o.tag, "Status": STATUS_ICON[o.review.status],
            "Flags": ", ".join(f.code for f in o.flags) or "—"} for o in obs]),
            hide_index=True, width="stretch")

        if obs:
            sel = st.selectbox("Review an obligation", [o.obligation_id for o in obs])
            o = reg.obligation(sel)
            clause = reg.clause(o.clause_id)
            vtext = next(v.text for v in clause.versions if v.version == o.clause_version)
            st.markdown(f"### {o.obligation_id} · {o.tag} · {STATUS_ICON[o.review.status]}")
            st.markdown(f"**{o.summary}**")
            st.caption(f"Extracted by {o.provenance.origin} ({o.provenance.provider}/{o.provenance.model}, "
                       f"{o.provenance.prompt_version}). Obligated: {o.obligated_party} → {o.beneficiary}. "
                       f"Consumers: {', '.join(o.consumers)}")
            st.markdown(f"**Source:** {o.clause_id} v{o.clause_version}, {o.evidence.doc_id} p.{o.evidence.page}"
                        + "".join(f"; amended by {a.source} ({a.doc_id} p.{a.page}, {a.parsed_by})"
                                  for a in o.amendment_evidence))
            st.markdown(f"<div style='border-left:4px solid #2E7D7A;padding:6px 10px;background:#f6f8f8'>"
                        f"{highlight(vtext, o.evidence.quote)}</div>", unsafe_allow_html=True)
            v = o.validation
            chk = lambda b: "✓" if b else "✗"  # noqa: E731
            st.markdown(f"Checks: {chk(v.quote_found)} quote found · {chk(v.numbers_grounded)} numbers grounded "
                        f"· {chk(v.refs_resolved)} references resolved · "
                        f"{chk(not v.missing_params and not v.unknown_params)} parameters complete")
            st.json(o.parameters, expanded=True)
            FE_ICON = {"supported": "✓ supported", "not_stated": "— not stated", "unverified": "✋ unverified",
                       "contradicted": "⛔ contradicted", "not_found": "⛔ not in clause"}
            if o.field_evidence:
                st.markdown("**Field evidence** (deterministic check that each value and the responsible party "
                            "are supported by the right wording, not just present in the clause)")
                st.dataframe(pd.DataFrame([{
                    "Field": e.field, "Value": str(e.value), "Meaning": e.meaning, "Status": FE_ICON[e.status],
                    "Supporting text": e.source_text, "Source": e.source, "Why": e.reason,
                    "Reviewer decision": (f"{e.decision.action} by {e.decision.reviewer} ({e.decision.role}): "
                                          f"{e.decision.comment}" if e.decision else "—")}
                    for e in o.field_evidence]), hide_index=True, width="stretch")
                for e in [e for e in o.field_evidence if e.open and o.review.status != "approved"]:
                    with st.container(border=True):
                        st.markdown(f"**`{e.field}` = {e.value}** · {FE_ICON[e.status]} · {e.reason}")
                        if e.status == "contradicted":
                            # D53: a failed source check is never cleared with a reason. No override control.
                            st.caption("The clause wording contradicts this value. Fix it with **✏️ Edit** below "
                                       "(say where the source supports the new value; validation re-runs and "
                                       "must pass) or **❌ Reject** the obligation. There is no override.")
                            continue
                        why_f = st.text_input("What did you check in the clause? (required, audited)",
                                              key=f"fe_c_{o.obligation_id}_{e.field}")
                        if st.button("Confirm", key=f"fe_b_{o.obligation_id}_{e.field}",
                                     disabled=not why_f.strip()):
                            try:
                                review.decide_field(reg, o.obligation_id, e.field, *reviewer(), why_f)
                                flash("success", "Confirmation recorded in the audit log.")
                                st.rerun()
                            except ReviewError as exc:
                                st.error(str(exc))
            if o.relationships:
                st.caption("Relationships (recorded, not interpreted): " +
                           "; ".join(f"{r.type} {r.target} {('(' + r.scope + ')') if r.scope else ''}" for r in o.relationships))
            for fl in o.flags:
                (st.error if fl.blocking or fl.severity == "critical" else st.warning)(
                    f"{fl.code}: {fl.message}" + (f" → requires **{ROLE_LABELS[fl.requires_role]}**"
                                                  if fl.requires_role else ""))

            with st.expander("Reviewer checklist", expanded=False):
                st.markdown("1. Does the highlighted quote say what the summary says?\n2. Are the parameters "
                            "right?\n3. Is the clause version right (amended or not)?\n4. Are the flags "
                            "understood?\n5. Who needs to know (consumers)?")

            for k, val in o.parameters.items():
                if val == "not_stated" and k == "part_period_rounding":
                    cur = reg.interpretation(o.obligation_id, k)
                    st.markdown(f"**Interpretation needed: `{k}`.** The clause is silent, so no default is "
                                f"applied (D25). Current: **{cur.value if cur else 'not chosen'}**")
                    # Phase 5 fix U1: nothing pre-selected, so the reviewer must actively choose (D25).
                    pick = st.radio("Part weeks", list(ROUNDING_CHOICES), format_func=ROUNDING_CHOICES.get,
                                    horizontal=True, index=None, key=f"int_{o.obligation_id}")
                    why = st.text_input("Reason (recorded in the audit log)", key=f"intwhy_{o.obligation_id}")
                    if st.button("Record interpretation", key=f"intbtn_{o.obligation_id}", disabled=pick is None):
                        try:
                            review.set_interpretation(reg, o.obligation_id, k, pick, *reviewer(), comment=why)
                            flash("success", "Interpretation recorded.")
                            st.rerun()
                        except ReviewError as exc:
                            st.error(str(exc))

            comment = st.text_input("Comment", key=f"cm_{o.obligation_id}")
            b1, b2, b3 = st.columns(3)
            name, role = reviewer()
            ok, why = review.can_approve(reg, o.obligation_id, role)
            if b1.button("✅ Approve", disabled=not ok, key=f"ap_{o.obligation_id}", help=why or None):
                try:
                    review.approve(reg, o.obligation_id, name, role, comment)
                    st.rerun()
                except ReviewError as exc:
                    st.error(str(exc))
            if not ok and o.review.status != "approved":
                st.caption(f"Approve disabled: {why}")
            if b2.button("⚖️ Send to Legal", key=f"lg_{o.obligation_id}", disabled=o.review.status == "approved"):
                try:
                    review.send_to_legal(reg, o.obligation_id, name, role, comment)
                    st.rerun()
                except ReviewError as exc:
                    st.error(str(exc))
            if b3.button("❌ Reject", key=f"rj_{o.obligation_id}"):
                try:
                    review.reject(reg, o.obligation_id, name, role, comment)
                    st.rerun()
                except ReviewError as exc:
                    st.error(str(exc))
            with st.expander("✏️ Edit (creates a new draft; validation re-runs)"):
                new_sum = st.text_area("Summary", o.summary, key=f"es_{o.obligation_id}")
                new_party = st.text_input("Responsible party", o.obligated_party, key=f"epy_{o.obligation_id}")
                new_quote = st.text_area("Quote", o.evidence.quote, key=f"eq_{o.obligation_id}")
                new_params = st.text_area("Parameters (JSON)", json.dumps(o.parameters, indent=1),
                                          key=f"ep_{o.obligation_id}", height=180)
                src_note = st.text_input("Supporting source evidence (required for a value, party or quote "
                                         "change: clause, page and wording)", key=f"esrc_{o.obligation_id}")
                st.caption("Saving re-runs validation against the quote. If the new value is still not "
                           "supported by the clause wording, the obligation stays blocked.")
                if st.button("Save edit", key=f"eb_{o.obligation_id}"):
                    try:
                        changes = {}
                        if new_sum != o.summary:
                            changes["summary"] = new_sum
                        if new_party != o.obligated_party:
                            changes["obligated_party"] = new_party
                        if new_quote != o.evidence.quote:
                            changes["evidence.quote"] = new_quote
                        p = json.loads(new_params)
                        if p != o.parameters:
                            changes["parameters"] = p
                        if changes:
                            review.edit(reg, o.obligation_id, name, role, changes,
                                        "; ".join(x for x in (src_note.strip(), comment.strip()) if x))
                            st.rerun()
                    except (json.JSONDecodeError, ReviewError) as exc:
                        st.error(str(exc))

# ------------------------------------------------------------------ 4. dates & money
with tabs[3]:
    reg = ss.reg
    if not reg:
        st.info("Load documents first.")
    else:
        st.caption("Every number below is **[Calc]**: deterministic, from the parameters of the obligations "
                   "in the register (not constants). If those obligations are not approved, results are "
                   "labelled PREVIEW.")
        a1, a2, a3 = st.columns(3)
        mc = a1.date_input("Actual mechanical completion (blank = planned)", value=reg.inputs.actual_mc_date)
        fa = a2.date_input("Actual final acceptance (blank = planned)", value=reg.inputs.actual_fa_date)
        disb = a3.date_input("Advance disbursed on (A15; default LOA)",
                             value=reg.inputs.advance_disbursed_date or reg.inputs.loa_date)
        reg.inputs.actual_mc_date, reg.inputs.actual_fa_date, reg.inputs.advance_disbursed_date = mc, fa, disb

        st.subheader("Key dates")
        kd = dates.key_dates(reg)
        st.dataframe(pd.DataFrame([{"Key date": k.name, "Date": k.display, "Formula": k.formula,
                                    "Source": ", ".join(dict.fromkeys(k.source_clauses)),
                                    "Basis": BASIS[k.basis_status]} for k in kd]),
                     hide_index=True, width="stretch")
        for a in sorted({a for k in kd for a in k.assumptions}):
            st.caption("Assumption: " + a)

        st.subheader("Liquidated damages scenarios (illustrative exposure)")
        l1, l2 = st.columns(2)
        with l1:
            d1 = st.number_input("Days late: completion", 0, 1000, 42)
            calc_block(money.ld_completion(reg, int(d1)))
        with l2:
            d2 = st.number_input("Days late: mechanical completion milestone", 0, 1000, 52)
            calc_block(money.ld_milestone(reg, int(d2)))

        st.subheader("Mobilisation advance: recovery and interest")
        st.caption("Billing profile: illustrative. Edit the table to model a different profile.")
        bills_df = st.data_editor(pd.DataFrame([{"date": d, "gross_cr": round(g, 4)}
                                                for d, g in money.default_bills(reg)]),
                                  num_rows="dynamic", key="bills", width="stretch")
        bills = [(pd.to_datetime(r["date"]).date(), float(r["gross_cr"])) for _, r in bills_df.dropna().iterrows()]
        adv = money.advance_schedule(reg, bills)
        calc_block(adv, show_assumptions=False)
        for a in adv.assumptions:
            (st.warning if a.startswith(("A3", "A10")) else st.caption)("Assumption: " + a)
        if adv.value:
            st.dataframe(pd.DataFrame(adv.value), hide_index=True, width="stretch")
            st.caption(f"Total interest: on outstanding balance (A10) "
                       f"₹{adv.inputs['total_interest_on_outstanding_cr']:.3f} Cr · alternative on full advance "
                       f"₹{adv.inputs['total_interest_on_full_advance_cr']:.3f} Cr.")
        calc_block(money.retention(reg, bills))

        st.subheader("Other checks")
        o1, o2, o3 = st.columns(3)
        with o1:
            ev = st.date_input("Claim event date", value=date(2027, 5, 10))
            calc_block(dates.claim_notice_deadline(reg, ev))
        with o2:
            iss = st.number_input("Pipe issued (m)", 0.0, 1e7, 1000.0)
            acc = st.number_input("Accounted for: installed + returned (m)", 0.0, 1e7, 960.0)
            rate = st.number_input("Issue rate (₹/m)", 0.0, 1e7, 2000.0)
            calc_block(money.wastage_recovery(reg, iss, acc, rate))
        with o3:
            ch = st.number_input("Proposed variation (₹ Cr, + or −)", -1000.0, 1000.0, 30.0)
            calc_block(money.variation_check(reg, ch))

# ------------------------------------------------------------------ 5. risks
with tabs[4]:
    reg = ss.reg
    if not reg:
        st.info("Load documents first.")
    else:
        st.caption("Risks come from a transparent rule library (R01–R17), not an AI score. Each one names its "
                   "rule, clauses, why it has this severity, and who it is routed to.")
        for r in reg.risks:
            with st.container(border=True):
                st.markdown(f"{SEV_ICON[r.severity]} · **{r.rule_code}** · {r.title}  \n"
                            f"*Why {r.severity}:* {r.why_severity}")
                st.write(r.rationale)
                st.caption(f"Clauses: {', '.join(r.clauses)} · Route to: {', '.join(r.route_to)} · "
                           f"Decision owner: {ROLE_LABELS[r.requires_role]} · Status: **{r.status}**")
                if r.status == "open" and st.button("Acknowledge", key=f"ack_{r.risk_id}"):
                    try:
                        review.acknowledge_risk(reg, r.risk_id, *reviewer())
                        st.rerun()
                    except ReviewError as exc:
                        st.error(str(exc))

# ------------------------------------------------------------------ 6. audit & export
with tabs[5]:
    reg = ss.reg
    if not reg:
        st.info("Load documents first.")
    else:
        st.subheader("What this run could not do")
        cant = list(reg.warnings)
        cant += [f"{a.amend_id} ({a.source_label} → {a.target_clause_id}): {a.status}. {a.note}"
                 for a in reg.amendments if a.status not in ("applied", "rejected")]
        cant += [f"{x.clause_id}: {x.message}" for x in reg.extraction if x.status in ("failed", "not_available_in_demo")]
        cant += [f"{o.obligation_id}: blocked. " + "; ".join(f.message for f in o.flags if f.blocking)
                 for o in reg.obligations if o.blocked]
        cant += [f"{o.obligation_id}: {m} missing from the document set" for o in reg.obligations
                 for m in o.validation.missing_refs]
        if not reg.mode == "demo":
            cant.append("Implied obligations the model did not extract cannot be detected automatically; "
                        "the reviewer must read each clause against its obligations.")
        else:
            cant.append("Demo mode shows the pipeline on the sample only. It does not show model accuracy.")
        for c in cant:
            st.warning(c)

        st.subheader("Export (approved obligations only)")
        n = sum(1 for o in reg.obligations if o.review.status == "approved")
        st.write(f"{n} of {len(reg.obligations)} obligations approved.")
        e1, e2 = st.columns(2)
        e1.download_button("Download JSON", store.export_json(reg), file_name=f"{reg.contract_id}_approved.json",
                           mime="application/json", disabled=n == 0)
        e2.download_button("Download CSV", store.export_csv(reg), file_name=f"{reg.contract_id}_approved.csv",
                           mime="text/csv", disabled=n == 0)

        st.subheader("Audit log")
        if reg.audit:
            st.dataframe(pd.DataFrame([{"At": e.at, "Actor": e.actor, "Role": e.role, "Action": e.action,
                                        "Target": e.target_id, "Before": str(e.before)[:80],
                                        "After": str(e.after)[:80], "Comment": e.comment} for e in reg.audit]),
                         hide_index=True, width="stretch")
        else:
            st.caption("No actions yet.")
        st.subheader("Interpretations recorded by reviewers")
        if reg.interpretations:
            st.dataframe(pd.DataFrame([i.model_dump() for i in reg.interpretations]), hide_index=True)
        else:
            st.caption("None yet. SCC 12.3 part-week counting is open until a reviewer records it.")
