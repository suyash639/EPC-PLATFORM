// Builds deliverables/EPC_Product_Decision_Rationale_Report.docx
// Run: node build_report.js   (then convert to PDF with LibreOffice)
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer,
  AlignmentType, PageNumber, WidthType, ShadingType, BorderStyle, LevelFormat, PageBreak,
  TabStopType, VerticalAlign, HeadingLevel,
} = require("docx");

const OUT = path.join(__dirname, "..", "EPC_Product_Decision_Rationale_Report.docx");
const DIA = path.join(__dirname, "diagrams");

// ---------- palette & type ----------
const C = { navy: "1F3A5F", teal: "2E7D7A", slate: "3E4A59", muted: "6B7785", light: "F3F5F8",
  border: "D3DAE3", headFill: "E8EEF5", amber: "9A6412", amberFill: "FBF1DF", green: "2F7D4F",
  greenFill: "E5F2EA", red: "A23B3B", redFill: "F8E8E8", purple: "5B4B8A", purpleFill: "ECE8F5",
  blue: "3F5F86", blueFill: "E6EDF5", white: "FFFFFF" };
const BODY = "Arial", HEAD = "Georgia";
const SZ = 20;          // body 10pt
const TSZ = 17;         // table 8.5pt
const W = 9746;         // content width (A4, 0.75in margins)

// ---------- text helpers ----------
function runs(text, o = {}) {
  const parts = String(text).split(/(\*\*[^*]+\*\*)/g).filter(Boolean);
  return parts.map((p) => {
    const bold = p.startsWith("**") && p.endsWith("**");
    return new TextRun({ text: bold ? p.slice(2, -2) : p, bold: bold || o.bold, italics: o.italics,
      color: o.color || C.slate, size: o.size || SZ, font: o.font || BODY });
  });
}
const P = (text, o = {}) => new Paragraph({ children: Array.isArray(text) ? text : runs(text, o),
  spacing: { before: o.before ?? 0, after: o.after ?? 120, line: o.line ?? 276 }, alignment: o.align,
  keepNext: o.keepNext, indent: o.indent });
const bullet = (text, o = {}) => new Paragraph({ children: runs(text, o), numbering: { reference: "bullets", level: o.level || 0 },
  spacing: { before: 0, after: o.after ?? 60, line: 264 } });
const numbered = (text, ref = "nums") => new Paragraph({ children: runs(text), numbering: { reference: ref, level: 0 },
  spacing: { after: 60, line: 264 } });

function H1(num, text) {
  return [new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [
      new TextRun({ text: `${num}  `, font: HEAD, size: 34, color: C.teal, bold: true }),
      new TextRun({ text, font: HEAD, size: 34, color: C.navy, bold: true })],
      border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: C.teal, space: 6 } },
      spacing: { before: 0, after: 200 }, keepNext: true })];
}
const H2 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text, font: HEAD, size: 25, bold: true, color: C.navy })],
  spacing: { before: 260, after: 100 }, keepNext: true });
const H3 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text, font: BODY, size: 21, bold: true, color: C.teal })],
  spacing: { before: 180, after: 80 }, keepNext: true });

// ---------- status tags ----------
const TAGS = {
  approved: ["APPROVED", C.green, C.greenFill], awaiting: ["AWAITING APPROVAL", C.amber, C.amberFill],
  assumption: ["ASSUMPTION", C.purple, C.purpleFill], planned: ["PLANNED", C.blue, C.blueFill],
  notbuilt: ["NOT YET IMPLEMENTED", C.red, C.redFill], illustrative: ["ILLUSTRATIVE", C.muted, C.light],
  design: ["DESIGN", C.blue, C.blueFill], built: ["IMPLEMENTED & TESTED", C.teal, C.light],
};
const tag = (k, size = 15) => { const [t, col, fill] = TAGS[k];
  return new TextRun({ text: ` ${t} `, bold: true, size, color: col, font: BODY, shading: { type: ShadingType.CLEAR, fill, color: "auto" } }); };
const sp = (n = 1) => new TextRun({ text: " ".repeat(n), size: 15 });
const tagLine = (keys, prefix) => { const ch = []; if (prefix) ch.push(...runs(prefix, { size: 16, color: C.muted }), sp());
  keys.forEach((k, i) => { ch.push(tag(k)); if (i < keys.length - 1) ch.push(sp(2)); }); return ch; };

// ---------- tables ----------
const thin = { style: BorderStyle.SINGLE, size: 4, color: C.border };
const borders = { top: thin, bottom: thin, left: thin, right: thin };
const noB = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const noBorders = { top: noB, bottom: noB, left: noB, right: noB };

function cellParas(content, o) {
  let items = Array.isArray(content) ? content : [content];
  // an array made only of runs (TextRun etc.) is one paragraph, not several
  if (items.length && items.every((x) => typeof x === "object" && !(x instanceof Paragraph) && !Array.isArray(x))) items = [items];
  return items.map((it) => {
    if (it instanceof Paragraph) return it;
    if (typeof it === "string" && it.startsWith("- ")) return new Paragraph({ children: runs(it.slice(2), { size: o.size || TSZ, color: o.color, bold: o.bold }),
      numbering: { reference: "cellbullets", level: 0 }, spacing: { after: 30, line: 252 } });
    return new Paragraph({ children: Array.isArray(it) ? it : runs(it, { size: o.size || TSZ, color: o.color, bold: o.bold }),
      spacing: { after: 30, line: 252 }, alignment: o.align });
  });
}
function cell(content, width, o = {}) {
  return new TableCell({ width: { size: width, type: WidthType.DXA }, borders: o.borders || borders,
    shading: o.fill ? { type: ShadingType.CLEAR, fill: o.fill, color: "auto" } : undefined,
    margins: { top: 70, bottom: 70, left: 110, right: 110 }, columnSpan: o.span, verticalAlign: o.valign,
    children: cellParas(content, o) });
}
function table(widths, header, rows, o = {}) {
  const trs = [];
  if (header) trs.push(new TableRow({ tableHeader: true, cantSplit: true,
    children: header.map((h, i) => cell(h, widths[i], { fill: o.headFill || C.navy, color: C.white, bold: true })) }));
  rows.forEach((r, ri) => trs.push(new TableRow({ cantSplit: true, children: r.map((c, i) =>
    cell(c, widths[i], { fill: (o.firstColFill && i === 0) ? C.light : (ri % 2 === 1 && o.zebra !== false ? "FAFBFC" : undefined),
      bold: o.firstColBold && i === 0, color: (o.firstColBold && i === 0) ? C.navy : undefined })) })));
  return new Table({ width: { size: widths.reduce((a, b) => a + b, 0), type: WidthType.DXA }, columnWidths: widths, rows: trs });
}
const gap = (after = 120) => new Paragraph({ children: [], spacing: { after, before: 0 } });

// Decision / product card: header row with title + tags, then label | text rows
function card(title, tagKeys, refs, rows, accent = C.navy) {
  const LW = 1750, RW = W - LW;
  const head = new TableRow({ cantSplit: true, children: [new TableCell({ columnSpan: 2, width: { size: W, type: WidthType.DXA },
    shading: { type: ShadingType.CLEAR, fill: C.headFill, color: "auto" },
    borders: { top: { style: BorderStyle.SINGLE, size: 18, color: accent }, bottom: thin, left: thin, right: thin },
    margins: { top: 90, bottom: 80, left: 120, right: 120 },
    children: [new Paragraph({ children: [new TextRun({ text: title, bold: true, size: 21, color: C.navy, font: BODY })], spacing: { after: 40 } }),
      new Paragraph({ children: tagLine(tagKeys, refs), spacing: { after: 0 } })] })] });
  const body = rows.map(([l, t]) => new TableRow({ cantSplit: true, children: [
    cell(l, LW, { fill: C.light, bold: true, color: C.navy }), cell(t, RW)] }));
  return [new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [LW, RW], rows: [head, ...body] }), gap(200)];
}

// Callout box with coloured left rule
function callout(title, paras, col = C.teal, fill = "F1F7F7") {
  const kids = [];
  if (title) kids.push(new Paragraph({ children: [new TextRun({ text: title, bold: true, size: 20, color: col, font: BODY })], spacing: { after: 60 } }));
  paras.forEach((p) => kids.push(...cellParas(p, { size: 19 })));
  return [new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ cantSplit: true, children: [
    new TableCell({ width: { size: W, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, fill, color: "auto" },
      borders: { top: noB, bottom: noB, right: noB, left: { style: BorderStyle.SINGLE, size: 36, color: col } },
      margins: { top: 120, bottom: 120, left: 200, right: 160 }, children: kids })] })] }), gap(160)];
}

function figure(file, wpx, hpx, caption) {
  return [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 40 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(DIA, file)), transformation: { width: wpx, height: hpx },
      altText: { title: caption, description: caption, name: file } })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 180 }, children: [new TextRun({ text: caption, italics: true, size: 16, color: C.muted, font: BODY })] })];
}

// =====================================================================================
// CONTENT
// =====================================================================================
const content = [];

// ---------- COVER ----------
content.push(new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ children: [new TableCell({
  width: { size: W, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, fill: C.navy, color: "auto" }, borders: noBorders,
  margins: { top: 700, bottom: 700, left: 500, right: 500 }, children: [
    new Paragraph({ children: [new TextRun({ text: "SUPPLEMENTARY DECISION RATIONALE REPORT", bold: true, size: 18, color: "9FC7C5", font: BODY, characterSpacing: 40 })], spacing: { after: 300 } }),
    new Paragraph({ children: [new TextRun({ text: "Product Manager – EPC Platform", font: HEAD, size: 52, bold: true, color: C.white })], spacing: { after: 120 } }),
    new Paragraph({ children: [new TextRun({ text: "Product Decisions, Strategic Reasoning & Solution Design", font: HEAD, size: 32, color: "DCE6F0" })], spacing: { after: 360 } }),
    new Paragraph({ border: { top: { style: BorderStyle.SINGLE, size: 8, color: "9FC7C5", space: 12 } }, children: [new TextRun({ text: "EPC Intelligence Platform: from contract documents to actionable project intelligence", size: 22, color: C.white, font: BODY, italics: true })], spacing: { after: 0 } }),
  ] })] })] }));
content.push(gap(200));
content.push(table([2600, W - 2600], null, [
  ["Prepared for", "Assignment evaluator"],
  ["Prepared by", "Candidate, Product Manager take-home assignment"],
  ["Date", "8 December 2026"],
  ["Version", "1.3 (updated after Phase 6A hardening, decision D53 and the live Groq run)"],
  ["Status of the work", "Phases 1–4 approved · Phase 5 accepted as a testing milestone only, not production readiness · Phase 6A accepted as an implementation milestone with safeguards (8 Dec 2026) · Official four-page submission written (8 Dec 2026)"],
  ["Source records", "Assignment brief · Phase 1–6A documents · DECISIONS.md (D1–D54) · ASSUMPTIONS.md (A1–A22) · Phase 6A test results · Live Groq evaluation (docs/eval/)"],
], { firstColFill: true, firstColBold: true, zebra: false }));
content.push(gap(160));
content.push(...callout("Read this first", [
  "This report is **supplementary**. It is **not** the official take-home submission, which is the separate four-page document deliverables/submission/EPC_PM_Submission.pdf (8 December 2026). Where they differ, the submission governs. This report explains **why** we made the decisions in the decision log, for a review discussion.",
  "**What exists now.** The Contract Intelligence Engine is an **assignment MVP, not production software**. It runs locally (README.md, \"Run it\"); there is no hosted version. After Phase 6A, **433 automated test cases from 201 unique test functions pass**, including 27 hand-worked financial checks and 13 adversarial scenarios. Everything not labelled IMPLEMENTED & TESTED is a design or a plan.",
  "**What is not claimed.** No savings, no production readiness and no validated accuracy. Groq was measured live **once** (19 gold obligations, indicative only; Section 5.6). Gemini is **not measured** (no credentials). The gold set's independent sign-off is **pending**. Demo mode uses hand-written reference extractions, so it shows that the pipeline works, not that a model is accurate. Typed reviewer roles are a prototype simulation, not authentication.",
], C.red, C.redFill));
content.push(new Paragraph({ children: [new TextRun({ text: "How to read the status labels", bold: true, size: 19, color: C.navy, font: BODY })], spacing: { before: 60, after: 80 } }));
content.push(table([2700, W - 2700], null, [
  [[tag("approved")], "Approved or decided by the user in DECISIONS.md (D1–D54, A1–A22; D49 and D51 approved with conditions, listed in the Appendix)."],
  [[tag("awaiting")], "Pending user action: independent gold-set sign-off; Groq key rotation; public deployment (not authorised yet)."],
  [[tag("built")], "Implemented in the repository and covered by passing automated tests."],
  [[tag("assumption")], "Labelled guess where the brief or contract is silent (A1–A22). Not a contractual fact."],
  [[tag("illustrative")], "On an assumed Contract Price of ₹100 Cr. Exposure, not amounts payable."],
  [[tag("planned"), sp(), tag("notbuilt")], "Designed or scheduled functionality that has not been built."],
], { zebra: false }));

// ---------- 1. EXECUTIVE SUMMARY ----------
content.push(...H1("1", "Executive Summary and Product Vision"));
content.push(H2("1.1  Executive summary"));
content.push(P("The brief asks for **one internal system that runs an EPC contract from tender to closeout**. We read that as a test of three things: whether we can see where value leaks across the whole lifecycle, whether we choose where to start for defensible reasons, and whether we can make one piece real without overstating it."));
content.push(P("Our central finding is that the costliest information loss happens at the **first handoff**, when the bid team, who read every clause and corrigendum, passes the signed contract to the project team. The fictional clauses in Appendix B show how that single loss surfaces months later in procurement, on site, in treasury and in billing."));
content.push(P("We therefore propose an **EPC Intelligence Platform** built around one shared, human-approved record of what the contract requires: the **Contract Obligation Register**, together with a **Key-Dates Calendar**. The first product, the **Contract Intelligence Engine**, creates that record. Two further products, **Claim Notice Guard** and **Running-Bill Deduction Check**, consume it."));
content.push(...callout(null, [[new TextRun({ text: "Operating principle:  ", bold: true, size: 21, color: C.teal, font: BODY }),
  new TextRun({ text: "AI reads the contract. Code does the arithmetic. People make the decisions.", size: 21, color: C.navy, font: HEAD, italics: true })]]));

content.push(H2("1.2  The problem the EPC company is trying to solve"));
content.push(P("Each EPC stage has its own team, documents and usually its own tool. Contract obligations are **created** in stages 1–2 but **enforced** in stages 4–8, often a year or more later, by people who never read the tender. When the knowledge does not travel with the obligation, three things happen:"));
content.push(bullet("**Money leaks:** liquidated damages (LD) under-estimated, claims lost to notice time-bars, owner-supplied material bought twice, bank-guarantee (BG) commission paid for longer than needed."));
content.push(bullet("**Time is lost:** every team re-reads and re-keys the same contract, and disputes about \"what the contract says\" are settled by hunting through PDFs."));
content.push(bullet("**Mistakes slip through:** a corrigendum reaches some copies of the contract but not others.", { after: 140 }));

content.push(H2("1.3  The eight-stage EPC lifecycle"));
content.push(...figure("01_lifecycle_handoff.png", 650, 244, "Figure 1. The eight stages (Appendix A), the critical handoff, and four downstream breakages traced to Appendix B clauses."));
content.push(table([2000, 3500, W - 5500], ["Stage", "What happens (Appendix A)", "What the contract demands of it (Appendix B examples)"], [
  ["1. Tender & bid", "Read tender, estimate scope and cost, decide to bid, submit", "Corrigendum No. 2 changes the SCC 12.1 LD rate 10 days before bid due"],
  ["2. Contract award", "Sign; set up BGs, milestones and obligations", "Performance BG within 21 days of LOA (SCC 4.1)"],
  ["3. Engineering", "Designs and drawings approved by the client", "Feeds the 14-month mechanical-completion milestone (SCC 12.3)"],
  ["4. Procurement", "Buy, inspect and deliver equipment and materials", "Owner supplies pipes ≥ 8\" (SCC 16.2); plate price variation only in narrow cases (SCC 14.2)"],
  ["5. Shop fabrication", "Build pressure vessels with staged quality checks", "Plates for the mounded bullets are the only price-variation item (SCC 14.2)"],
  ["6. Site construction", "Build and install with subcontractors", "Progressive site handover (SCC 1.4); 14-day claim notice (SCC 18.1)"],
  ["7. Commissioning", "Test, close snags, hand over with documents", "MC and final-acceptance dates set the DLP (SCC 22.1)"],
  ["8. Billing & closeout", "Bill, handle changes and claims, release guarantees and retention", "5% retention (SCC 9.1); advance recovery (SCC 7.2); cross-contract set-off (SCC 25.1)"],
], { firstColBold: true }));
content.push(gap());

content.push(H2("1.4  The main handoff problem"));
content.push(P("**Tender & bid → Contract award** (bid team → project team)  ", { after: 60 }));
content.push(P("The people who know the contract best leave it at the moment it starts to matter. What is handed over is typically the signed PDF, the estimate and a kick-off presentation; nothing turns clauses into owned, dated obligations."));
content.push(P("**Why we chose this handoff over others.** We also considered engineering → procurement (orders placed against superseded drawing revisions) and commissioning → billing (actual completion dates not fed back to commercial). Both are real, but each mainly damages one downstream stage. The bid → award handoff damages **every** later stage, and Appendix B alone shows four separate breakages from it (Figure 1). It is also fixable with documents every project already has, without first integrating ERP or document-control systems. **Decision D13** ", { after: 60 }));
content.push(new Paragraph({ children: [tag("approved")], spacing: { after: 140 } }));

content.push(H2("1.5  Eight independent tools versus one connected system"));
content.push(...figure("02_tools_vs_system.png", 650, 260, "Figure 2. The same eight stages, organised as separate tools (left) or around one shared record (right)."));
content.push(table([2300, 3700, W - 6000], ["Dimension", "Eight independent tools", "One connected system"], [
  ["Contract terms", "Each team's own reading of the PDF", "One register, each item cited to clause and page and approved by a named reviewer"],
  ["Amendments", "Reach some copies, not all", "Applied once, versioned, and reflected in every number that depends on them"],
  ["Key dates (MC, FA, DLP, BG expiry)", "Separate spreadsheets, often stale", "One calendar; an actual date entered once recomputes every dependent date"],
  ["Accountability", "Unclear who decided an interpretation", "Approver, timestamp and before/after recorded for each decision"],
  ["Cost of the next product", "Must re-read the contract itself", "Reads the existing approved register"],
  ["Measuring value", "Per tool, in isolation", "Across stages, e.g. site event → notice → claim → bill"],
], { firstColBold: true }));
content.push(gap());
content.push(P("The difference is not cosmetic. Eight tools can each be good and the company still loses money, because the failures happen **between** them. A connected system is justified only if the stages genuinely share data; we show which data in Section 6."));

content.push(H2("1.6  Product vision"));
content.push(...callout("Vision", ["Every team on an EPC project works from the same approved understanding of the contract, and is told what the contract requires of them **before** a deadline passes, not after."], C.navy, C.headFill));
content.push(bullet("**One record, many consumers.** Build the shared record first; let each later product read from it."));
content.push(bullet("**Cite everything.** No obligation exists in the system without its source clause, document and page."));
content.push(bullet("**AI reads, code calculates, people decide.** Each output is tagged [AI] draft, [Calc] or [Human]; nothing is contractual until it is [Human] (D17)."));
content.push(bullet("**Make failure visible.** What the system could not read, parse or calculate is listed, not hidden."));

// ---------- 2. PRIORITISATION ----------
content.push(...H1("2", "Product Prioritisation and Business Reasoning"));
content.push(H2("2.1  How we chose"));
content.push(P("We started from a hypothesis of three products (Contract Intelligence Engine, Procurement Compliance Checker, Billing & Claims Intelligence) and tested it against six criteria. The criteria come from the brief's rubric and from one constraint we set ourselves: **no value claim that cannot be traced to contract text or measured in a pilot** (D11)."));
content.push(table([3000, W - 3000], ["Criterion", "Why it matters"], [
  ["Money at stake traceable to contract text", "Without company data, the only defensible value is what the clauses put at risk, stated as exposure, not savings."],
  ["Fixes the named handoff", "Keeps the strategy coherent: Part 1's diagnosis should drive Part 2's choices."],
  ["Data exists today", "A product blocked on integrations cannot be piloted quickly."],
  ["Builds or uses the shared foundation", "This is what turns three products into one system."],
  ["Clear AI role, clear human accountability", "AI where language is the problem; people where accountability is."],
  ["Measurable in a pilot", "Each product needs a metric that can prove or disprove it."],
], { firstColBold: true }));
content.push(gap());
content.push(...figure("03_platform.png", 580, 203, "Figure 3. One foundation and two consumers. The deferred procurement checker would be a further consumer."));

content.push(H2("2.2  The three selected products"));
content.push(P("Selection approved as **D1** ", { after: 40 }));
content.push(new Paragraph({ children: [tag("approved"), sp(2), tag("illustrative"), new TextRun({ text: "  ₹ figures assume a Contract Price (CP) of ₹100 Cr and describe exposure, not amounts payable.", size: 16, color: C.muted, font: BODY })], spacing: { after: 140 } }));

content.push(...card("Product 1 — Contract Intelligence Engine (Contract Obligation Register)", ["approved", "built"], "First MVP · the prototype ·", [
  ["Business problem", "There is no reliable, owned list of what the contract requires with amendments applied. Obligations live in PDFs and in the bid team's memory."],
  ["Who has it", "Contracts manager and project manager at award; downstream, planners, buyers, site engineers and billing engineers who act without knowing the relevant clause."],
  ["Why it matters", "A single missed corrigendum changes exposure materially. Corrigendum No. 2 raises SCC 12.1 LD from 0.5% to 1% of CP per week. Missing it under-states exposure by ₹0.5 Cr per week of delay, peaking at **₹5 Cr at week 10** (amended 10% cap reached) and narrowing to zero at week 20 (original cap reached)."],
  ["Proposed solution", "Reads the contract and corrigenda; produces typed obligations, each with a verbatim quote, document and page; applies amendments with history; computes key dates and amounts from approved parameters; flags risks; a named reviewer approves each item."],
  ["Expected value", ["**Risk reduced:** as above, computed from clause text.", "**Time saved:** we assume (A5) a cited register takes a contracts manager several days to build by hand. Target: at least halve time-to-approved-register. **No saving is claimed until a pilot measures it.**"]],
  ["Effort", "Medium: about 2 engineers for 6–8 weeks to pilot grade (A6, a planning estimate, not a quote)."],
  ["Main risks", "A confidently wrong extraction that someone relies on (for example, applying Corrigendum No. 2 to SCC 12.3). Mitigated by citations, deterministic amendment, grounding checks and mandatory approval."],
  ["Success metrics", ["Recall and precision against a lawyer-built gold register (target: no missed financial or time-bar obligations)", "100% of obligations cited to clause and page", "Corrigendum handling correct on the Appendix B tests", "Time from LOA to approved register; number of downstream teams using register items"]],
], C.teal));

content.push(...card("Product 2 — Claim Notice Guard", ["approved", "planned"], "Prioritised; built after the register ·", [
  ["Business problem", "Hindrances are recorded in daily progress reports, but not recognised as events that need a contractual notice within 14 days."],
  ["Who has it", "Site and planning engineers, who record events; the contracts manager, who finds out when a claim is rejected."],
  ["Why it matters", ["**Contractual requirement:** SCC 18.1 requires written notice within 14 days; a claim not so notified \"shall be deemed waived\".", "**Possible consequence:** the contractor may lose the contractual basis for an extension of time (EOT) or extra payment. Whether a time-bar is enforced, and what follows, depends on facts and law; **we do not assume a missed notice means LD is paid** (D16).", "**Illustrative exposure:** each week of owner-caused delay that is notified and granted as EOT removes up to 1% of CP (₹1 Cr) per week of SCC 12.1 exposure at the amended rate."]],
  ["Proposed solution", "Screens site entries (DPR, hindrance register) for potential claim events; starts a deterministic 14-day clock from the approved SCC 18.1 rule; pre-fills a notice draft. A person decides and sends."],
  ["Expected value", "The number of notifiable events per project is unknown (A7); baseline from historic hindrance registers before claiming value."],
  ["Effort", "Medium-low once the register exists (A6): it reuses the approved notice rule."],
  ["Main risks", "Missed events (false negatives) and alert fatigue (false positives) from messy free-text reports. Tuned to flag when unsure, with one-click dismissal."],
  ["Success metrics", ["% of qualifying events notified within 14 days (target 100%)", "Median days from event to notice", "Claims rejected as time-barred (target 0)", "False positives per week (adoption guardrail)"]],
], C.navy));

content.push(...card("Product 3 — Running-Bill Deduction Check", ["approved", "planned"], "Prioritised; built after the register ·", [
  ["Business problem", "Running-account (RA) bills come back certified with deductions that are hard to verify by hand."],
  ["Who has it", "Billing engineer or quantity surveyor, and finance (receivables, treasury)."],
  ["Why it matters", ["Retention at 5% of each bill (SCC 9.1): up to ₹5 Cr held until the defect liability period (DLP) ends.", "Mobilisation advance up to ₹10 Cr (SCC 7.2), recovered while cumulative billing moves from ₹10 Cr to ₹80 Cr: about 14.3% of each rupee billed in that band, **if recovery is pro-rata, which the clause does not state** (A3).", "Also interest on the advance, wastage recovery (SCC 16.2), LD and cross-contract set-off (SCC 25.1)."]],
  ["Proposed solution", "Recomputes each deduction deterministically from approved register rules. AI only reads certificate PDFs into fields. A person raises any discrepancy."],
  ["Expected value", "The error rate in certified deductions is unknown (A8). Value = confirmed discrepancies × amount, measured in a pilot. Secondary: tracking the 30-day payment clock (SCC 9.1)."],
  ["Effort", "Low-medium: mostly deterministic code over rules that Product 1 already holds."],
  ["Main risks", "Our own interpretation is wrong (e.g. the recovery method) and we dispute a correct deduction. Every assumption is labelled; a discrepancy is a question for a person, not an automatic dispute."],
  ["Success metrics", ["₹ value of confirmed discrepancies", "Reviewer minutes per bill", "% of bills checked before the payment deadline", "Days from certification to payment, against 30"]],
], C.navy));

content.push(H2("2.3  Why the Contract Intelligence Engine is the first MVP"));
content.push(numbered("**It is a dependency.** Products 2 and 3 need approved rules (the 14-day notice, 5% retention, the 10–80% recovery band). Building them first would mean hard-coding contract terms, which is the very problem we are solving."));
content.push(numbered("**It attacks the named handoff directly.** The register is the artefact that should pass from the bid team to the project team."));
content.push(numbered("**Its data already exists.** Every project has a tender and corrigenda; no ERP or site-system integration is needed."));
content.push(numbered("**It can be tested now.** Appendix B contains deliberate traps (corrigendum scope, a cap interaction, a missing annexure, a silent recovery method) that show whether the product handles judgement honestly."));
content.push(numbered("**It uses AI where AI is genuinely needed.** Turning varied contractual language into structured fields is a language problem; the other two products are mostly arithmetic."));

content.push(H2("2.4  Alternatives considered"));
content.push(table([3000, 1700, W - 4700], ["Option", "Outcome", "Reasoning"], [
  ["Procurement Compliance Checker (original hypothesis #2)", [[tag("approved")], "Deferred (D2)"], "Needs purchase-order, vendor and specification data we do not have. Its contract rules (owner-supplied items, price-variation scope) come from the register anyway."],
  ["Billing & Claims Intelligence as one product (original #3)", [[tag("approved")], "Split in two (D1)"], "Claims are event-driven, time-critical and owned by site; billing is periodic arithmetic owned by finance. One product would blur users, data and metrics."],
  ["Engineering revision ↔ requisition ↔ PO consistency", "Later", "High value, but needs document-control and ERP integration first."],
  ["Fabrication MDR / commissioning dossier compilers", "Later", "Good AI fit, but less money at risk per build-week than claims and LD."],
  ["Cross-contract set-off view (SCC 25.1)", "Later; flagged now", "Needs company-wide data across contracts. The register flags the clause today."],
  ["AI bid/no-bid scoring", "Not planned", "Judgement-heavy, little reliable data, and a model score would be over-trusted. Accountability must stay with management (D15)."],
], { firstColBold: true }));
content.push(gap());
content.push(H2("2.5  Why the Procurement Compliance Checker was deliberately deferred"));
content.push(P("Deferral is not dismissal. Procurement errors are real: buying pipe the owner supplies (SCC 16.2), or failing to record evidence for the narrow plate price-variation exception (SCC 14.2). But a checker needs purchase-order, vendor and specification data, which is where messy-data risk concentrates. By building the register first, with owner-supplied and price-variation-eligible flags in the shared item data, the later procurement checker becomes a **thin consumer** of rules that are already approved. Deferring it removes the largest data risk from the first release without losing the opportunity."));

// ---------- 3. ARCHITECTURE ----------
content.push(...H1("3", "Architecture and Technical Decisions"));
content.push(new Paragraph({ children: [tag("approved"), sp(2), tag("built"), new TextRun({ text: "  D18–D23 approved with safeguards D25–D31; built in Phase 4; grounding hardened in Phase 6A (docs/phase6a_trustworthiness_hardening.md).", size: 16, color: C.muted, font: BODY })], spacing: { after: 140 } }));
content.push(...figure("04_architecture.png", 650, 244, "Figure 4. Processing flow (as built). Steps sit in the lane of whoever is responsible: deterministic code, the language model, or a person. Step 5 checks quotes, number roles and parties (Phase 6A)."));
content.push(P("The architecture follows from one product judgement: **contract work contains three different kinds of task, and each fails differently.** Reading varied language is where a language model adds value. Splitting documents, applying amendments, checking evidence and computing money must be exact and repeatable, so they are code. Deciding what the contract means is an accountable act, so it belongs to a named person."));

content.push(H2("3.1  Technical decisions and their reasoning"));
content.push(table([1900, 3700, 2600, 1546], ["Choice", "Why we chose it", "What we rejected", "Status"], [
  ["Python for document processing and business logic", "One language covers PDF text extraction, data handling, date arithmetic and tests. Calculations become small pure functions that are easy to unit-test and to read in review.", "A mixed stack (JavaScript front end plus a Python service): more moving parts for an MVP.", [[tag("built")]]],
  ["Streamlit for the MVP interface", "A working review screen in hours, runnable locally with one command, so evaluators can click through the real flow. Our effort goes into product logic, not front-end plumbing.", "A custom React app: better UX control, but days of work that test front-end skill, not product judgement.", [[tag("built")]]],
  ["LLM for contractual language", "Clauses vary in wording; a model turns them into typed fields. One call per clause keeps errors local, makes outputs citeable, and lets a changed clause be re-run alone.", "Regex-only extraction (brittle beyond the sample); whole-document prompting (harder to trace, more cross-clause mistakes).", [[tag("approved"), sp(), tag("built")], "D18"]],
  ["Deterministic Python for money and dates", "Same inputs, same answer, every time. Each result shows its formula and clause, so finance can re-perform it on a calculator.", "Letting the model compute amounts (see 3.2).", [[tag("approved")], "D15, D17, D20"]],
  ["Provider-agnostic LLM (Groq, Gemini)", "No lock-in, no paid dependency; switching provider is an environment variable. The same validation applies whichever model answers.", "A single vendor SDK wired through the code.", [[tag("approved")], "D3"]],
  ["Demo mode without an API key", "Any evaluator can run the full pipeline free and reproducibly. Output is clearly labelled as reference extractions, not model output.", "Requiring a key; or replaying recorded outputs as if live.", [[tag("approved")], "D3, D22, D31"]],
  ["Structured obligation register", "Downstream teams act on records (dates, amounts, owners), not on paragraphs. It is the shared foundation of the platform.", "PDF summaries or a chat assistant over the contract.", [[tag("approved")], "D1, D14"]],
  ["Document versioning and amendment tracking", "Corrigenda change money. The system must show before and after, and which document made the change.", "Overwriting clause text; asking the model to merge amendments.", [[tag("approved")], "D8, D18, D26"]],
  ["Source-level traceability", "Each obligation carries a verbatim quote, document and page, checked by code. Since Phase 6A each financially significant field also carries its own evidence: the sentence, the role wording next to the number, and the words naming the responsible party. Review becomes \"confirm this quote\", not \"re-read the contract\".", "Trusting model output with spot checks.", [[tag("approved"), sp(), tag("built")], "D19, D53; D46–D48 pending"]],
  ["Human-in-the-loop approval", "Approving an interpretation commits the company legally and financially, so a named person must do it. Legal-flagged items need the Legal role.", "Auto-approving \"high-confidence\" items.", [[tag("approved")], "D9, D15, D23"]],
], { firstColBold: true }));
content.push(gap());

content.push(H2("3.2  Why the LLM must not calculate exposure or approve obligations"));
content.push(P("This is the most important technical boundary in the design, and we drew it for business reasons rather than technical taste."));
content.push(table([2500, W - 2500], null, [
  ["Reproducibility", "Finance, auditors and the client's engineer must be able to re-perform every number. A deterministic function gives the same result for the same inputs; a language model may not."],
  ["Precise rules", "\"Each week of delay **or part thereof**\" means rounding up (8 days = 2 weeks). \"Subject to a maximum of 10%\" is a hard cap. A function applies these identically every time and is unit-tested; a model may apply them inconsistently."],
  ["Traceability to the right version", "Every figure must point to the approved clause version: the amended 1% in SCC 12.1, not the original 0.5%. Parameters therefore come from approved register records, not from the model's memory of the text."],
  ["Accountability", "Approving an obligation or an interpretation is a commitment with legal and financial consequences. Software cannot be accountable for it; a named reviewer can."],
  ["Asymmetric cost of error", "A wrong figure in a billing dispute, or a missed time-bar, costs far more than the few minutes a reviewer spends confirming a quote."],
], { firstColFill: true, firstColBold: true, zebra: false }));
content.push(gap());
content.push(P("**Worked example** (illustrative; CP ₹100 Cr; exposure under SCC 12.1, not an amount payable):", { keepNext: true }));
content.push(table([3300, 2150, 2150, 2146], ["Six-week delay to completion", "Original text", "After Corrigendum No. 2", "Difference"], [
  ["Rate per week × 6 weeks", "0.5% × 6 = 3%", "1% × 6 = 6%", "3% of CP"],
  ["Exposure", "₹3 Cr", "₹6 Cr", "₹3 Cr"],
  ["Week at which the 10% cap is reached", "Week 20", "Week 10", "10 weeks earlier"],
], { firstColBold: true }));
content.push(gap());
content.push(P("If the model, rather than the rule engine, produced these figures, a reader could not tell whether the corrigendum had been applied. With the rate read from the approved SCC 12.1 version, the answer is visible and testable."));

// ---------- 4. DECISIONS ----------
content.push(...H1("4", "Important Product Decisions and Their Rationale"));
content.push(P("Each decision below follows the same structure: **Decision → Problem → Alternatives → Reasoning → Expected benefit → Risk**. References are to the decision log; status labels are taken from it as it stands on 8 December 2026, after Phase 6A and decision D53. Sections 4.13 and 4.14 were added in this version."));

const D = (title, tags, refs, d, p, a, r, b, k, accent) => content.push(...card(title, tags, refs, [
  ["Decision", d], ["Problem", p], ["Alternatives", a], ["Reasoning", r], ["Expected benefit", b], ["Risk", k]], accent));

D("4.1  A central Contract Obligation Register", ["approved"], "D1, D14 ·",
  "Make a versioned, cited, human-approved register of obligations the platform's core record. Every product reads from it.",
  "Each team re-reads and re-keys the contract; interpretations diverge; amendments reach some copies and not others.",
  "A PDF summary per contract; a chat assistant over the PDF; each product parsing the contract for itself.",
  "Summaries and chat give answers, but not records that can be owned, dated, approved and audited. If each product parsed the contract itself, three products would produce three interpretations. A register means one interpretation, approved once, used everywhere.",
  "Later products are cheaper because they consume rather than re-read; cross-stage metrics become possible.",
  "An error in the register propagates everywhere. That is why grounding checks and approval come before anything is consumed.", C.navy);

D("4.2  A shared Key-Dates Calendar", ["approved", "illustrative"], "D14 ·",
  "Treat LOA, mechanical completion (MC) and final acceptance (FA) as shared key dates with planned and actual values, and derive every dependent date from them.",
  "Dates chain across years and teams: DLP end = later of FA + 12 months or MC + 18 months (SCC 22.1); the Performance BG must stay valid until DLP end + 90 days (SCC 4.1); retention is released after the DLP (SCC 9.1).",
  "Dates kept in each team's tracker; dates computed once at award and never updated.",
  "Static dates go wrong the moment an actual date differs from plan. With one calendar, commissioning entering an actual MC date updates treasury's BG expiry with no re-keying.",
  ["Illustration (LOA 1 Jan 2027, planned dates, FA assumed at completion due): DLP end **1 Sep 2029** (the MC-based option is later than FA + 12 months = 1 Jul 2029); BG validity needed to **30 Nov 2029**.", "Fewer emergency BG extensions; retention claimed on time."],
  "Actual dates not entered leave outputs stale. Every result based on planned dates is labelled \"planned\".", C.navy);

D("4.3  The bid-to-contract handoff as the problem to solve first", ["approved"], "D13 ·",
  "Name Tender & bid → Contract award as the handoff where most information is lost.",
  "The bid team reads every clause and corrigendum, then moves to the next tender. The handover is a PDF, an estimate and a kick-off deck.",
  "Engineering → procurement (revision mismatches); commissioning → billing (completion dates not fed back).",
  "Those handoffs are real but mainly affect one downstream stage. Bid → award affects all of them; Appendix B shows four breakages (procurement, site, treasury, billing) with one root cause.",
  "One fix, the approved register at award, addresses several downstream failures. That is why it is the MVP.",
  "We may under-weight other handoffs. The register's date and event records are designed so later products can address them.", C.navy);

D("4.4  Corrigendum handling", ["approved", "built"], "D8, D18, D26 ·",
  "A corrigendum changes only the clause and the words it names. Standard wording (\"the words A are replaced by B\") is applied by code, and only if A occurs exactly once in the target clause. Non-standard wording is not applied: in live mode it becomes a model-parsed proposal awaiting approval; in any mode a person can record the change by hand. The order of corrigenda comes from explicit references first, then dates. If two corrigenda change the same clause and only their numbering orders them, neither is applied until a person confirms the order (D26).",
  "Corrigendum No. 2 changes SCC 12.1 from 0.5% to 1% per week. SCC 12.3 also contains a 0.5% weekly rate, in different words (\"per week\" rather than \"for each week\"). A global find-and-replace, or a model generalising, would wrongly change SCC 12.3.",
  "Ask the model to produce the amended contract; let the contracts team update copies by hand.",
  "This is where silent error is most expensive and also most checkable. Exact-match replacement can be proven by a test; a model's merge cannot. Manual updating is what fails today.",
  "A claim we can now state and test: \"Corrigendum No. 2 changes SCC 12.1 only; SCC 12.3 is unchanged.\" (Automated test passes.)",
  "Unusual drafting will not parse and falls to human review. Slower, but safe.", C.teal);

D("4.5  Preserving original and amended clause versions", ["approved", "built"], "D18 ·",
  "Keep every clause version (v1 as issued, v2 after amendment) with the amending document and page. Obligations cite both.",
  "Disputes turn on what the contract said, when, and which document changed it.",
  "Overwrite the clause with the latest text.",
  "Overwriting destroys the audit trail. Reviewers cannot check the change, and nobody can reconstruct whether the bid was priced on v1 or v2.",
  "Reviewers see a before/after view; auditors see provenance; the gap between bid assumptions and the signed contract becomes visible.",
  "A slightly more complex data model; acceptable because the number of versions per clause is small.", C.teal);

D("4.6  Separating AI interpretation, deterministic calculation and human approval", ["approved", "built"], "D15, D17, D18 ·",
  "Tag every output as [AI] draft, [Calc] or [Human]. Nothing is contractual until it is [Human].",
  "Users cannot tell a model's reading from a calculated figure from an approved decision, which leads to over-trust or blanket distrust.",
  "A single \"confidence score\"; AI end-to-end with spot checks.",
  "The three kinds of output fail differently and need different checks. A label tells the reviewer which check to apply. Model-reported confidence is not a reliable gate.",
  "Clear accountability; easier adoption by legal and finance, who need to know what they are signing.",
  "More review effort. Mitigated by keeping each review card small and specific.", C.navy);

D("4.7  Evidence-based extraction", ["approved", "built"], "D19 ·",
  "Every obligation carries a verbatim quote, document and page. Code checks that the quote appears in the clause, that every number appears in the source, and that every reference resolves. Failures block approval.",
  "Language models can produce plausible text or numbers the source does not support.",
  "Trust and spot-check; use a second model as a judge.",
  "A second model shares the same failure mode. A string-and-number check is cheap, deterministic and catches the most dangerous error class: invented numbers. It also turns the reviewer's job into confirming a quote rather than re-reading the contract.",
  "Faster, more reliable review; missing references (e.g. Annexure P-3) surface automatically.",
  "Valid wording such as \"18 (eighteen) months\" could be falsely flagged; number parsing handles it (tested). Phase 5 showed that checking a number's **presence** is not enough: a swapped rate and cap passed. Phase 6A adds role and party checks (4.13).", C.navy);

D("4.8  Calculations use approved inputs only", ["approved", "built"], "D20 ·",
  "The rule engine reads parameters from the obligations in the register. Any result that depends on an unapproved item is labelled \"Preview\". Export contains approved obligations only.",
  "With hard-coded constants, an approved corrigendum may never reach the numbers; with unlabelled drafts, an unreviewed guess may.",
  "Constants per contract; calculations on drafts without labels.",
  "This ties numbers to decisions: approve the amended SCC 12.1 once and every LD figure updates. The preview label lets people explore before approval without mistaking it for a final figure.",
  "Consistent numbers across teams; an auditable link from each figure to an approved clause.",
  "Users may ignore the preview label; previews are therefore never exported.", C.navy);

D("4.9  Rule-based risk identification", ["approved", "built"], "D21, D33, D40, D50 ·",
  "Identify risks with named rules (R01–R12; R13–R14 added during the build; R15 in Phase 5; R16 unnamed party and R17 possible omission in Phase 6A), each with a severity band and a routed owner, rather than an AI risk score.",
  "A risk list is only useful if specific people act on it.",
  "A model-written risk narrative; a single numeric risk score.",
  "An opaque score invites blind trust or dismissal. A named rule with clause citations answers \"why is this high?\", routes to the right owner (legal, treasury, site), and can be tested against Appendix B.",
  "Explainable, testable, actionable risk lists.",
  "Rules catch only patterns we anticipated. Model suggestions could be added later, labelled [AI].", C.navy);

D("4.10  Legal review for sensitive clauses", ["approved", "built"], "D9, D23 ·",
  "Route clause interactions with legal consequence to Legal; only a Legal-role reviewer can approve them. The tool asserts no interpretation.",
  "SCC 12.3 applies milestone LD \"in addition to\" SCC 12.1 and says the SCC 12.1 ceiling \"shall not apply\". SCC 26.1 caps the contractor's total liability at 100% of CP. Whether SCC 26.1 bounds SCC 12.3 is a legal question.",
  "Let the tool pick the \"most likely\" reading; let the contracts manager decide alone.",
  "Either reading changes how much exposure the company should plan for. A tool that silently picks one transfers a legal judgement to software, and the person relying on it may never know a choice was made.",
  "Interpretations are made, and recorded, by the people accountable for them.",
  "Legal becomes a bottleneck. Mitigated by routing only flagged items.", C.red);

D("4.11  An honest demo mode", ["approved", "built"], "D3, D22, D31 ·",
  "Without an API key, the app runs on hand-written reference extractions for the Appendix B clauses, clearly labelled. Unknown text gets no output; live mode never silently falls back to demo; demo accuracy is never reported.",
  "Evaluators need to run the prototype for free, but a demo can easily overstate what a model does.",
  "Require a key; replay recorded outputs as if live; fall back silently when the API fails.",
  "The demo exercises the parts that do not depend on the model (segmentation, amendment, validation, calculation, review). Accuracy figures come only from scored live runs (one Groq run so far, Section 5.6). Because the reference extractions and the test gold set are written by the same author, demo-mode \"accuracy\" would be meaningless.",
  "Free, reproducible and trustworthy.",
  "The demo may look less \"intelligent\". We accept that: claims must match the implementation.", C.navy);

D("4.12  Deferring enterprise features", ["approved"], "D4, D30 ·",
  "Exclude from the MVP: OCR for scanned PDFs, multi-contract portfolio, GCC parsing, single sign-on and role-based access, ERP integration, vector databases and agent frameworks. Host only after the local MVP is stable.",
  "The brief allows about 3–4 hours (stop at 5). Breadth would dilute depth.",
  "Build a broad platform shell with many thin features.",
  "Reviewers weigh judgement and a tested, honest prototype. Depth on the trap cases demonstrates more than breadth. Each deferred item has a clear trigger for adding it.",
  "A small core that works and is tested.",
  "The prototype looks smaller. We state what is deferred and why, so the omission reads as a choice.", C.navy);

D("4.13  Grounding a number's role and the responsible party", ["approved", "built"], "D46–D49, A21, A22 ·",
  ["A number supports a field only if it carries the field's unit and the nearest role wording in the same sentence belongs to that field (\"for each week\" marks an LD rate; \"maximum\" a cap). A party is accepted only if the text names it (\"the Contractor shall\", \"supplied by the Owner\", \"recovered from the Contractor\").", "Outcomes: **supported**; **unverified** (blocks approval until a Contracts Manager or Legal reviewer confirms with a reason); **contradicted** (blocks approval and every calculation)."],
  "Phase 5 found two silent failures: (L1) with SCC 12.1's rate and cap swapped, every check passed and LD for 42 days showed **₹1.00 Cr instead of ₹6.00 Cr**; (L2) a wrong responsible party passed validation.",
  "Keep checking presence only and rely on review; ask a second model to judge; infer the party from who holds the right.",
  "Presence checks cannot tell 1% from 10% when both are in the clause. A generic role vocabulary (A22) is deterministic and testable, and contains no clause ids or values. Inferring the party from a right (\"the Owner may…\") would be a guess presented as fact, so it is shown as inference and left to a person (A21).",
  "The swapped SCC 12.1 rate and cap is now **contradicted**, approval is blocked and LD shows **no figure**. The correct amended 1% still flows through to ₹6.00 Cr. A party the text contradicts is blocked (PARTY_MISMATCH).",
  "The text names the party for only **5 of 18** sample obligations; the other 13 need a reviewer's confirmation, a step that can be rubber-stamped. Drafting outside the vocabulary is shown as unverified (more review), and occasionally a false contradiction.", C.teal);

D("4.14  No reviewer override of a failed source check", ["approved", "built"], "D53 (User, 8 Dec 2026) ·",
  "A contradicted value is never cleared by a reviewer's reason. The only routes are: edit the value **with supporting source evidence** (clause, page, wording), after which validation re-runs and the item is approved normally only if it passes; or reject it and route it for further review.",
  "The Phase 6A draft allowed an audited override of a contradicted field (D48), intended as an escape hatch for validator errors. A typed reason would then be enough to put a figure the source contradicts into a calculation.",
  "An audited override with a reason (the Phase 6A draft); no override and no edit path.",
  "The user's decision on review: a reason field must never bypass a failed source-grounding check. Roles are typed, not authenticated, so an override could not even be attributed to a verified person. Where the text is merely **silent** (unverified, e.g. an unnamed party), confirmation with a reason remains, because that is human review, not the bypass of a failed check.",
  "No route exists from a contradicted number to a ₹ figure except new evidence that passes the same check. Overrides saved before the change are ignored.",
  "If the validator itself is wrong, the item stays blocked until the vocabulary is fixed. An exceptional override is recorded only as a **possible future governance feature** (real authentication, an independent second approver, a separate audit trail, its own approval). It is **not implemented**.", C.red);

// ---------- 5. RISKS ----------
content.push(...H1("5", "Business Risks, Limitations and Validation Strategy"));
content.push(H2("5.1  Why contractual interpretation needs human verification"));
content.push(P("A contract is not a dataset with one correct reading. Clauses interact (\"notwithstanding\", \"in addition to\", \"shall not apply\"), cite documents that may be missing, and leave methods unstated. A wrong reading has financial and legal consequences that land on people, not software. So the product makes human verification **fast and focused** rather than removing it: it does the reading, arithmetic and cross-referencing, and asks a person to confirm a short, cited card."));

content.push(H2("5.2  How the design controls the main risks"));
content.push(table([2300, 5600, 1846], ["Risk", "How it is controlled", "Status"], [
  ["Hallucinated text or numbers", "Quote must appear verbatim in the clause; every number must sit next to its own role wording with the right unit (Phase 6A); a contradicted value blocks approval and every calculation, with no override (D53).", [[tag("built")]]],
  ["Wrong responsible party", "The party must be named by the text; a contradicted party is blocked; where the text names nobody, a reviewer confirms with a reason before approval.", [[tag("built")], [tag("awaiting")]]],
  ["Missing documents", "Reference resolution flags anything cited but not supplied (Annexure P-3). Dependent calculations refuse to run rather than guess.", [[tag("built")]]],
  ["Ambiguous deadlines", "Each rule needs explicit parameters. SCC 12.3 lacks \"or part thereof\", so **no default is applied**: both readings are shown until a reviewer records a choice (D25). Dates on planned rather than actual events are labelled \"planned\". Calendar-month arithmetic is a shown assumption (A11).", [[tag("built")], [tag("assumption")]]],
  ["Conflicting clauses", "Relationships (overrides, disapplies, in addition to) are recorded as typed links and flagged; never resolved by the tool.", [[tag("built")]]],
  ["Scanned or unreadable pages", "Detected and listed under \"what this run could not do\". OCR is out of MVP scope.", [[tag("built")]]],
  ["Provider outage or invalid output", "Wait for the rate-limit reset the provider names, then mark that clause as failed; other clauses continue; a run with provider failures is marked INCOMPLETE and its metrics are not accuracy (D54); no fallback to demo data.", [[tag("built")], "mocked HTTP in tests; one live run"]],
  ["Wrong corrigendum order", "Explicit references, then dates; if two corrigenda change the same clause and only numbering orders them, nothing is applied until a person confirms the order (D26). Precedence rules are labelled as contract-based or as assumptions (D27).", [[tag("built")]]],
], { firstColBold: true }));
content.push(gap());

content.push(H2("5.3  Three clauses that show why judgement stays with people"));
content.push(...callout("SCC 12.3 and SCC 26.1: liability interaction, flagged for legal review", [
  "**Facts from the clauses.** SCC 12.3 imposes milestone LD of 0.5% of CP per week for late mechanical completion (14 months from LOA), \"in addition to\" SCC 12.1, and states that the SCC 12.1 ceiling \"shall not apply\". SCC 26.1 caps the contractor's total liability at 100% of CP, except for fraud or wilful misconduct.",
  "**Why legal review.** Whether the aggregate cap in SCC 26.1 bounds milestone LD under SCC 12.3 depends on how the clauses are construed together, which is a legal judgement. **The tool states no interpretation**: it computes SCC 12.3 exposure without applying any cap, shows the legal flag on every such figure, and routes the item to a Legal-role reviewer (D9, D23).",
], C.red, C.redFill));
content.push(...callout("SCC 7.2: advance recovery needs an explicit assumption", [
  "**Facts from the clause.** A mobilisation advance of up to 10% of CP at 10% simple interest per year, recovered from running bills starting when 10% of CP has been billed and ending when 80% has been billed.",
  "**What is missing.** The clause does not say how much is recovered from each bill. We assume **pro-rata recovery across the 10–80% band (A3)**: illustratively, ₹10 Cr recovered over a ₹70 Cr band, about 14.3% of each rupee billed in it. Equal instalments or front-loaded recovery would give the same total but different per-bill amounts. The clause also gives the interest rate but not the base. The tool assumes **interest on the outstanding (unrecovered) balance**, actual/365 (A10), shows the balance for every period, and shows the full-advance reading beside it (D28). On an illustrative profile of 18 equal monthly bills, the two readings give about ₹0.72 Cr and ₹1.25 Cr of interest.",
  "**Why it must be explicit.** A billing engineer checking the client's deduction must know the expected figure rests on an assumption. Otherwise the company might dispute a correct deduction. Every output using it carries the A3 label (D10).",
], C.purple, C.purpleFill));
content.push(...callout("Annexure P-3: why plate price variation cannot be calculated", [
  "**Facts from the clause.** SCC 14.2 allows price variation, notwithstanding the firm price in SCC 14.1, for steel plates for the mounded bullets only, using the formula in Annexure P-3, and only for delays solely attributable to the Owner.",
  "**What is missing.** Annexure P-3 is not in the documents. Without its formula, indices and base dates, any number would be invented. The tool flags MISSING_REFERENCE and refuses to calculate. It still records the conditions (plates for the bullets only; Owner-attributable delay only), so procurement knows to keep dates and evidence on the plate orders.",
], C.amber, C.amberFill));

content.push(H2("5.4  Validation strategy using Appendix B"));
content.push(new Paragraph({ children: [tag("built"), new TextRun({ text: "  All rows below are automated tests that pass (433 test cases from 201 functions after Phase 6A, 8 December 2026).", size: 16, color: C.muted, font: BODY })], spacing: { after: 120 } }));
content.push(P("Appendix B is our primary test set (D7): fictional, publishable and full of deliberate traps. Expected results come from the clause text; dates assume an illustrative LOA of 1 January 2027."));
content.push(table([2100, 4100, W - 6200], ["Area", "Test", "Expected result (from clause text), confirmed by the test"], [
  ["Segmentation", "Find every clause with its page", "14 SCC clauses plus Corrigendum No. 2, each with document and page"],
  ["Corrigendum scope", "Apply Corrigendum No. 2", "SCC 12.1 v2 reads \"1% of the Contract Price for each week\"; **SCC 12.3 text unchanged**; v1 retained"],
  ["Amendment failure", "Replaced words not found, or found twice", "Amendment fails visibly; original text kept"],
  ["LD (SCC 12.1, amended)", "1, 7 and 8 days late; 6 and 12 weeks late", "1, 1 and 2 weeks (\"or part thereof\"); 6% of CP; capped at 10% of CP"],
  ["Milestone LD (SCC 12.3)", "Compute exposure", "No SCC 12.1 cap applied; legal flag present; for part weeks, both readings shown until a reviewer chooses"],
  ["Corrigendum order", "Dated, undated and cross-referencing corrigenda", "Order by reference, then date; same-clause changes ordered only by number wait for a person"],
  ["Advance interest (A10)", "Interest over a billing plan", "Outstanding balance shown per period; alternative full-advance reading shown"],
  ["Key dates", "Planned dates from LOA", "PBG due 22 Jan 2027; MC 1 Mar 2028; completion 1 Jul 2028; DLP end 1 Sep 2029; PBG valid to 30 Nov 2029"],
  ["Advance recovery (A3)", "Recovery over a billing plan", "Starts at 10% billed, completes at 80%, totals the advance; assumption label present"],
  ["Grounding", "Invented quote or number; missing annexure", "Approval blocked; Annexure P-3 flagged"],
  ["Number roles (L1)", "SCC 12.1 rate and cap swapped (10% rate, 1% cap)", "Both fields contradicted; approval blocked; LD shows no figure"],
  ["Responsible party (L2)", "Wrong party where the text names one; party where it names nobody", "PARTY_MISMATCH blocks; unnamed party needs a reviewer's confirmation with a reason"],
  ["No override (D53)", "A reason given for a contradicted value", "Refused; only an edit with source evidence that re-validates, or rejection"],
  ["Review rules", "Contracts manager approves a legal-flagged item", "Refused; only approved items exported"],
  ["Demo mode", "Unknown clause text", "No output; \"not available in demo mode\""],
  ["Live providers", "Mocked Groq/Gemini responses", "Request format; on 429, wait for the reset the provider names; clause marked failed; run marked INCOMPLETE; no demo fallback"],
], { firstColBold: true }));
content.push(gap());
content.push(...callout("Actual test results", ["**412 test cases from 190 unique test functions, all passing** (pytest, no network; docs/phase6a_test_results.md). They cover the workflow from PDF bytes to export, every clause the brief names, **13 adversarial scenarios**, **27 hand-worked financial checks** (expected values unchanged since Phase 5), review safety, and the Phase 6A role and party checks (30 functions, 48 cases).", "**Seeded errors.** All 7 errors injected into an extraction are now handled by the app without the gold set. One of them, a wrong party where the text names nobody, is held for a person's confirmation: a forced review, not recognition of the error.", "**Not established:** accuracy. Calculation correctness is tested; extraction quality has one indicative live run (5.6). Phase 5 was accepted as a testing milestone only, not as production readiness."], C.red, C.redFill));

content.push(H2("5.5  Failure analysis: what testing found and how it was resolved"));
content.push(P("Bugs B1–B11 were found in Phase 5, B12–B18 in Phase 6A and B19–B21 in the live runs; each has a regression test (docs/phase5_testing_and_failure_analysis.md, docs/phase6a_trustworthiness_hardening.md). Those that changed a decision:"));
content.push(table([2300, 3900, W - 6200], ["Failure", "What happened", "Resolution and what remains"], [
  ["B11 (Phase 5, critical)", "The same clause number in two documents: the corrigendum changed one copy while LD read the other, at the superseded 0.5%", "Risk R15; obligations blocked and amendment not applied until a person picks the current copy (D40, approved). Document-control metadata would resolve it automatically"],
  ["L1 (Phase 5 limitation)", "Swapped SCC 12.1 rate and cap passed every check; LD for 42 days showed **₹1.00 Cr instead of ₹6.00 Cr**", "**Resolved in Phase 6A:** both fields contradicted, approval blocked, LD shows no figure. Remains: the role vocabulary is finite (A22)"],
  ["L2 (Phase 5 limitation)", "A wrong responsible party passed validation", "**Resolved where the text names a party** (5 of 18 obligations): PARTY_MISMATCH. The other 13 rely on a reviewer's confirmation"],
  ["Override path (review of 6A)", "The 6A draft let a reviewer override a contradicted field with a reason", "Removed by D53 (user decision): edit with source evidence and re-validate, or reject"],
  ["B19 (live run 1)", "Reported 0/19 and \"0 blocked\" with no warning while 13 of 14 clauses had failed (11 rate-limited, 2 invalid output)", "Wait for the provider's reset; per-clause status; run marked INCOMPLETE (D54, pending). The run is not counted"],
  ["B21 (live run 2)", "All 14 responses arrived, but 13 failed the schema check: prompt extract-v1 never named the required fields (our defect, not the model's)", "Prompt extract-v2 names every field; missing fields are reported by name (D54). The run is not counted. JSON mode still enforces no schema"],
  ["B20", "A \"no key\" test silently used the developer's real .env key", "The test suite never reads the local .env (D54)"],
  ["Live SCC 12.1 misread (run 3)", "Groq tagged the LD clause as a DLP clause, with no rate or cap and the party as Owner", "PARTY_MISMATCH blocked it and LD shows no figure, so the error never became a wrong ₹ amount. The wrong category was **not** detected by a check of its own"],
], { firstColBold: true }));
content.push(gap());

content.push(H2("5.6  Live model evaluation (Groq, indicative only)"));
content.push(P("One valid live run: Groq, model openai/gpt-oss-120b, prompt extract-v2, temperature 0, against the same 19 gold obligations on 14 fictional clauses (docs/eval/groq.md). The two earlier runs were invalid (B19, B21) and are not counted. **Gemini was not measured** (no credentials). The gold set's independent sign-off (17 reviewer questions) is **pending**, so it is not a validated benchmark."));
content.push(table([4200, 2000, W - 6200], ["Metric (extraction quality only)", "Result", "Note"], [
  ["Gold obligations found", "12 / 19", "7 missing, including SCC 12.1 completion LD"],
  ["Extracted items matching gold", "11 / 21", "10 extracted items match no gold item"],
  ["Fields correct", "45 / 76", "Every wrong field is listed in the report"],
  ["Numbers correct", "16 / 22", ""],
  ["Responsible party correct", "7 / 11", "Validator: 2 parties contradicted and blocked, 13 left for a person to confirm"],
], { firstColBold: true }));
content.push(gap());
content.push(...callout("How to read these numbers", ["One run on 19 obligations is **far too small** to establish production-grade accuracy; one error moves a rate by several points. The figures measure extraction only. Calculation correctness is deterministic and tested separately (27 hand-worked checks). What matters for safety is that the worst error in the run, the misread SCC 12.1, produced **no figure** rather than a wrong one."], C.amber, C.amberFill));

content.push(H2("5.7  Business risks and limitations"));
content.push(bullet("**Unproven value.** Every value statement is exposure arithmetic or a target; no savings have been measured. Savings must be measured in a pilot (D11)."));
content.push(bullet("**Not production software.** An assignment MVP: single-user JSON storage, no OCR, rule library tuned to Appendix B, no load testing, run locally only. Scanned PDFs, odd numbering and non-Indian contract forms (A2) will defeat MVP parsing; the app shows these as failures."));
content.push(bullet("**Simulated roles.** Reviewer roles are typed in the sidebar, a prototype simulation, not authentication (A14). A confirmation is not attributable to a verified person."));
content.push(bullet("**Review can be rubber-stamped.** 13 of 18 sample parties, and any unverified field, clear on a reviewer's reason. D53 removes this route only for contradicted values."));
content.push(bullet("**Finite vocabulary (A22).** Unusual drafting, tables and numbers written as words show as unverified or not found; with no override, a false contradiction blocks the item until the vocabulary is fixed."));
content.push(bullet("**Omissions and categories.** R17 flags possible omitted duties heuristically; a wrong category (LD read as DLP) has no check of its own."));
content.push(bullet("**Over-trust** of a tidy register; countered by approval gating, provenance tags and the \"could not do\" list. **Alert fatigue** is a guardrail metric for Claim Notice Guard."));


// ---------- 6. ROADMAP ----------
content.push(...H1("6", "Roadmap and Conclusion"));
content.push(...figure("05_roadmap.png", 650, 191, "Figure 5. Assignment phases with current status (top) and the proposed product sequence (bottom)."));
content.push(H2("6.1  Development roadmap"));
content.push(table([2300, 4400, 3046], ["Phase", "Purpose and output", "Status (8 Dec 2026)"], [
  ["1. Requirements and strategy", "Requirements checklist; analysis of the Appendix B traps; revised three-product strategy", [[tag("approved")]]],
  ["2. Process mapping and prioritisation", "Eight-stage map; critical handoff; three products with value, effort, risk and metrics; deferrals; shared-data plan", [[tag("approved")]]],
  ["3. Prototype architecture and design", "Schema, amendment rules, rule engine, risk library, review workflow, screens, error handling, test plan", [[tag("approved")], "Approved with safeguards D25–D31"]],
  ["4. Working implementation", "Streamlit app, extraction pipeline, rule engine, demo and live providers, pytest suite", [[tag("approved")], "Approved with safeguards D36–D38"]],
  ["5. Testing and validation", "Run tests on Appendix B; demonstrate failure cases; record what changes would fix them", [[tag("approved")], "Accepted as a testing milestone only, not production readiness; D40–D44 approved 7 Dec"]],
  ["6A. Trustworthiness hardening", "Fix Phase 5 limitations L1 (number roles) and L2 (responsible party); no new features", [[tag("approved"), sp(), tag("built")], "Accepted as an implementation milestone with safeguards (8 Dec), incl. D53; D46–D52, D54 pending"]],
  ["6. Final submission", "Official four-page document (PDF + DOCX); every claim checked against code, tests and the decision log", "Written 8 Dec 2026 (deliverables/submission/)"],
], { firstColBold: true }));
content.push(gap());

content.push(H2("6.2  How three products become one connected system"));
content.push(P("The products are sequenced so that each adds one shared record and reuses the others. Shared identifiers (contract, clause and milestone IDs) are fixed from day one, so later products link to records rather than copying them (D14)."));
content.push(table([2600, 3600, W - 6200], ["Step", "Adds to the shared data", "Reads from it"], [
  ["1. Contract Intelligence Engine", "Clauses and versions, obligations and rules, key dates", "Contract documents and corrigenda"],
  ["2. Claim Notice Guard", "Events (site hindrances, owner delays) with notice status", "SCC 18.1 notice rule; key dates"],
  ["3. Running-Bill Deduction Check", "Commercial ledger: bills, certified amounts, deductions, BGs", "Retention, recovery, LD and payment rules; key dates"],
  ["Later: Procurement Compliance Checker", "Purchase orders linked to item flags", "Owner-supplied (SCC 16.2) and price-variation-eligible (SCC 14.2) flags"],
], { firstColBold: true }));
content.push(gap());
content.push(P("**What \"one system\" means in practice** (a planned flow, not a built one): an owner-caused hindrance is logged on site → the SCC 18.1 rule starts a 14-day clock → a person sends the notice → if an extension of time is granted, the completion date moves in the calendar → LD exposure is recomputed → the bill check knows which LD deduction is valid. No step re-reads the contract or re-keys a date."));

content.push(H2("6.3  Expected value by audience"));
content.push(new Paragraph({ children: [tag("planned"), new TextRun({ text: "  Expected value to be measured in a pilot; nothing has been measured yet.", size: 16, color: C.muted, font: BODY })], spacing: { after: 100 } }));
content.push(table([2200, 4100, W - 6300], ["Audience", "What they gain", "How we would measure it"], [
  ["Project managers", "One view of what the contract requires and when; earlier warning of time-bars and dependent dates", "% of obligations with a named owner; notices sent within 14 days"],
  ["Contracts teams", "A cited, amendment-correct register; legal questions routed rather than buried", "Time from LOA to approved register; obligations missed in audit (target 0)"],
  ["Finance and treasury", "Reproducible deduction checks; BG validity and retention-release dates tracked", "₹ of confirmed discrepancies; BG extensions avoided; retention claimed on time"],
  ["The organisation", "Contract knowledge survives the bid-team handover; a shared data foundation for future products", "Number of teams and products using the register"],
], { firstColBold: true }));
content.push(gap());

content.push(H2("6.4  Conclusion"));
content.push(P("We chose to start where information is lost first and where its loss costs most: the handover of the contract from the bid team to the project team. Instead of eight tools that each read the contract differently, we propose one approved record that every stage can trust, and two products that turn that record into protected claims and verified bills."));
content.push(P("The design deliberately limits what AI does. A language model reads clauses into structured drafts; deterministic code applies amendments and calculates every date and amount; named people approve interpretations, with legal questions routed to Legal. Assumptions are labelled, missing documents are flagged instead of filled, and value is expressed as contract-derived exposure plus a plan to measure it, not as invented savings."));
content.push(P("At the time of writing, Phases 1–4 are approved. Phase 5 was accepted as a testing milestone, not as production readiness, and Phase 6A as an implementation milestone with safeguards. 433 automated test cases from 201 functions pass. Phase 6A closed the two silent failures Phase 5 found: a swapped LD rate and cap now produces no figure instead of a ₹5 Cr understatement, and a party the text contradicts is blocked. By the user's decision (D53), no reviewer can override a failed source check. One indicative live Groq run misread SCC 12.1, and the checks stopped it from becoming a wrong figure. The user approved the Phase 6A decisions (D46–D52, D54) and assumptions A21–A22 on 8 December 2026, D49 and D51 with conditions that are now implemented and tested; the gold set awaits independent sign-off, Gemini is not measured, and no accuracy, savings or production-readiness claim is made."));

content.push(H2("About this report"));
content.push(P("Version 1.3, 8 December 2026. Prepared from the project's own records: the assignment brief, the Phase 1–6A documents, the decision log (D1–D54), the assumptions register (A1–A22), the Phase 6A test run and the live Groq evaluation. It was drafted with an AI assistant (Claude Code) and reviewed against those records; decisions are the user's, as recorded in the decision log. It is supplementary to, and checked for consistency with, the official four-page submission (deliverables/submission/EPC_PM_Submission.pdf). The prototype runs locally (README.md, \"Run it\"); there is no hosted version.", { size: 18, color: C.muted }));

// ---------- APPENDIX ----------
content.push(...H1("A", "Appendix: Decision Log Status"));
content.push(P("Summarised from DECISIONS.md as of 8 December 2026. D18–D23 were approved with safeguards D25–D31; D33–D35 with safeguards D36–D38; D40–D44 in the Phase 5 review (7 December 2026). D45 and D53 are the user's decisions. D46–D52 and D54, proposed by Claude, have **not** been approved; nor have assumptions A21 (counterparty inference shown, never used as proof) and A22 (role-wording vocabulary)."));
const logRows = [
  ["D1", "Three products: Contract Obligation Register (prototype), Claim Notice Guard, Running-Bill Deduction Check", "approved"],
  ["D2", "Defer Procurement Compliance Checker", "approved"],
  ["D3", "Provider-agnostic LLM (Groq/Gemini via environment variables); demo mode without a key; no paid-API dependency", "approved"],
  ["D4", "Local-first repository, README, reproducible setup; hosting only after the MVP is stable", "approved"],
  ["D5", "No deadline assumed until the receipt date is confirmed", "approved"],
  ["D6", "Final submission as PDF with editable DOCX; ≤ 4 pages", "approved"],
  ["D7", "Appendix B is the primary test dataset", "approved"],
  ["D8", "Corrigendum No. 2 modifies SCC 12.1 only, never SCC 12.3", "approved"],
  ["D9", "SCC 12.3 × 26.1 interaction flagged for legal review, not resolved", "approved"],
  ["D10", "Pro-rata advance recovery is a labelled assumption (A3) wherever used", "approved"],
  ["D11", "No invented savings or test results; value shown as contract-derived exposure plus a measurement plan", "approved"],
  ["D12", "Parts 1 and 2 combined in Phase 2; then design, build, test, document", "approved"],
  ["D13", "Critical handoff: Tender & bid → Contract award", "approved"],
  ["D14", "Set up first: versioned clause/obligation register and key-dates calendar", "approved"],
  ["D15", "AI excluded from bid/no-bid and price, design sign-off, PO award, weld/NDT acceptance, safety go/no-go, payable amounts", "approved"],
  ["D16", "Claim-notice examples separate the contractual requirement from the possible legal consequence", "approved"],
  ["D17", "₹ figures labelled as illustrative exposure; outputs tagged [AI] / [Calc] / [Human]", "approved"],
  ["D18", "Deterministic segmentation and corrigendum application; LLM only for clause interpretation (always draft)", "approved"],
  ["D19", "Grounding validation (quote, numbers, references); failures block approval", "approved"],
  ["D20", "Rule engine reads approved parameters only; otherwise \"preview\"", "approved"],
  ["D21", "Risks from a transparent rule library (R01–R12), not an AI score", "approved"],
  ["D22", "Demo mode from reference extractions keyed to clause text; no fabrication; no silent fallback; no demo accuracy claims", "approved"],
  ["D23", "Legal-flagged items need the Legal role; SCC 12.3 rounding left to the reviewer", "approved"],
  ["D24", "Produce this supplementary report, separate from the official four-page submission", "approved"],
  ["D25", "SCC 12.3 part-week rounding: reviewer chooses; no default; both readings shown until then", "approved"],
  ["D26", "Corrigendum order: explicit references, then dates, then numbering (labelled); numbering-only same-clause changes wait for a person", "approved"],
  ["D27", "Precedence rules labelled as contract-based or as assumptions", "approved"],
  ["D28", "Advance interest shows the outstanding-balance assumption and the alternative reading", "approved"],
  ["D29", "Two fictional sample PDFs generated from Appendix B; the original assignment PDF is not published", "approved"],
  ["D30", "All Must features before optional live LLM integrations", "approved"],
  ["D31", "Live and demo modes separate; no silent fallback", "approved"],
  ["D32", "Phase 4: build the working MVP", "approved"],
  ["D33", "Added during the build: risk rules R13 and R14; assumptions A15–A18", "approved"],
  ["D34", "SCC 12.3 whole-week delays show one figure (both readings agree)", "approved"],
  ["D35", "A person can record an amendment manually for wording the parser cannot read", "approved"],
  ["D36", "A corrigendum-numbering gap is shown as a possibility, never as proof", "approved"],
  ["D37", "SCC 12.3 shows one figure only when both computed readings are equal", "approved"],
  ["D38", "Manual amendments keep document reference, before/after text, reviewer, time and audit", "approved"],
  ["D39", "Phase 5: comprehensive testing, validation and failure analysis", "approved"],
  ["D40", "Risk rule R15: same clause number in two documents blocks its obligations and amendments", "approved"],
  ["D41", "INVALID_PARAMETER flag; calculations from failed evidence give no figure (blocked)", "approved"],
  ["D42", "Review permissions tightened to match the design (name always; role per action)", "approved"],
  ["D43", "Key dates only from a named trigger; DLP 'later of' only when every option is dated", "approved"],
  ["D44", "Gold-set evaluation: demo scores are pipeline validation; live reported as not run without keys (gold-set sign-off still pending)", "approved"],
  ["D45", "Phase 5 accepted as a testing milestone (not production readiness); Phase 6A limited to L1/L2 hardening", "approved"],
  ["D46", "Semantic numeric grounding (L1): a number supports a field only next to its role wording, with the right unit", "approved"],
  ["D47", "Responsible-party grounding (L2): the party is accepted only if the text names it", "approved"],
  ["D48", "Outcomes supported / unverified / contradicted; decisions tied to the value and audited (override clause superseded by D53)", "approved"],
  ["D49", "An unconfirmed party allows a labelled preview, not approval; approved with safeguard: never in the approved register or export, even from a saved file (re-validated on load)", "approved"],
  ["D50", "Risk rules R16 (party not named) and R17 (possible omission)", "approved"],
  ["D51", "Keys from the environment or a git-ignored .env; names-only config check; live evaluation format; approved subject to tests for missing/invalid credentials (added) and keys never in Git, docs, logs or reports", "approved"],
  ["D52", "Labels: \"illustrative exposure, not an approved liability\"; typed roles are a simulation", "approved"],
  ["D53", "No reviewer override of a contradicted value: edit with source evidence and re-validate, or reject", "approved"],
  ["D54", "Live-run reliability: rate-limit-aware retries, INCOMPLETE runs, tests isolated from .env, prompt extract-v2", "approved"],
];
content.push(table([800, 6700, 2246], ["ID", "Decision", "Status"], logRows.map(([id, d, s]) => [id, d, [[tag(s)]]]), { firstColBold: true }));

// =====================================================================================
const doc = new Document({
  creator: "Candidate", title: "Product Manager – EPC Platform: Product Decisions, Strategic Reasoning & Solution Design",
  description: "Supplementary decision rationale report",
  styles: {
    default: { document: { run: { font: BODY, size: SZ, color: C.slate } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: HEAD, size: 34, bold: true, color: C.navy }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: HEAD, size: 25, bold: true, color: C.navy }, paragraph: { spacing: { before: 260, after: 100 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: BODY, size: 21, bold: true, color: C.teal }, paragraph: { spacing: { before: 180, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 240 } }, run: { color: C.teal } } }] },
    { reference: "cellbullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 260, hanging: 180 } }, run: { color: C.teal } } }] },
    { reference: "nums", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 300 } }, run: { color: C.teal, bold: true } } }] },
  ] },
  sections: [{
    properties: { titlePage: true, page: { size: { width: 11906, height: 16838 }, margin: { top: 1080, bottom: 1000, left: 1080, right: 1080, header: 500, footer: 500 } } },
    headers: {
      first: new Header({ children: [new Paragraph({ children: [] })] }),
      default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: C.border, space: 4 } },
        children: [new TextRun({ text: "EPC Platform  ·  Product Decisions & Rationale", size: 15, color: C.muted, font: BODY })] })] }),
    },
    footers: {
      first: new Footer({ children: [new Paragraph({ children: [] })] }),
      default: new Footer({ children: [new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: W }],
        border: { top: { style: BorderStyle.SINGLE, size: 4, color: C.border, space: 4 } },
        children: [new TextRun({ text: "Supplementary decision rationale report — not the official four-page submission", size: 15, color: C.muted, font: BODY }),
          new TextRun({ children: ["\tPage ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], size: 15, color: C.muted, font: BODY })] })] }),
    },
    children: content,
  }],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("Wrote", OUT); });
