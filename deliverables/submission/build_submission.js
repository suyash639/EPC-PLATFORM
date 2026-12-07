// Builds deliverables/submission/EPC_PM_Submission.docx (the official <= 4-page submission).
// All volatile numbers and status strings come from facts.json; edit that file and rebuild.
// Run:  node deliverables/submission/build_submission.js
// Then: soffice --headless --convert-to pdf --outdir deliverables/submission deliverables/submission/EPC_PM_Submission.docx
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, Footer,
  AlignmentType, PageNumber, ImageRun, WidthType, ShadingType, BorderStyle, LevelFormat, HeadingLevel,
} = require(path.join(__dirname, "..", "source", "node_modules", "docx"));

const F = JSON.parse(fs.readFileSync(path.join(__dirname, "facts.json"), "utf8"));
const OUT = path.join(__dirname, "EPC_PM_Submission.docx");

// ---------- palette & type (same family as the decision rationale report) ----------
const C = { navy: "1F3A5F", teal: "2E7D7A", slate: "333F4D", muted: "6B7785", light: "F3F5F8",
  border: "C9D1DC", amber: "8A5A0E", amberFill: "FBF1DF", green: "2F7D4F", greenFill: "E5F2EA",
  red: "A23B3B", redFill: "F8E8E8", purple: "5B4B8A", purpleFill: "ECE8F5", blue: "3F5F86",
  blueFill: "E6EDF5", white: "FFFFFF" };
const BODY = "Arial", HEAD = "Georgia";
const SZ = 20;   // body 10pt
const TSZ = 18;  // tables 9pt
const MARGIN = 864;               // 0.6 in
const W = 11906 - 2 * MARGIN;     // A4 content width = 10178 twips

// Status chips: [[IMPL]] etc. inside any text string
const CHIPS = {
  IMPL: ["Implemented", C.teal, "E3F1F0"], TEST: ["Tested", C.green, C.greenFill],
  SIM: ["Simulated", C.amber, C.amberFill], PROP: ["Proposed", C.blue, C.blueFill],
  ASSUME: ["Assumption", C.purple, C.purpleFill], UNVER: ["Not measured", C.red, C.redFill], PEND: ["Pending", C.amber, C.amberFill], PROG: ["In progress", C.amber, C.amberFill], MEAS: ["Measured once", C.amber, C.amberFill],
  AI: ["AI", C.purple, C.purpleFill], CALC: ["Calc", C.teal, "E3F1F0"], HUMAN: ["Human", C.green, C.greenFill],
};

// "**bold**", "[[CHIP]]" and "{fact}" are parsed inside strings
function fill(s) { return String(s).replace(/\{(\w+)\}/g, (m, k) => (k in F ? String(F[k]) : m)); }
function runs(text, o = {}) {
  const size = o.size || SZ;
  const parts = fill(text).split(/(\*\*[^*]+\*\*|\[\[[A-Z]+\]\])/g).filter(Boolean);
  return parts.map((p) => {
    if (p.startsWith("[[")) {
      const [t, col, bg] = CHIPS[p.slice(2, -2)];
      return new TextRun({ text: ` ${t} `, bold: true, size: size - 3, color: col, font: BODY,
        shading: { type: ShadingType.CLEAR, fill: bg, color: "auto" } });
    }
    const bold = p.startsWith("**") && p.endsWith("**");
    return new TextRun({ text: bold ? p.slice(2, -2) : p, bold: bold || o.bold, italics: o.italics,
      color: o.color || C.slate, size, font: o.font || BODY });
  });
}
const P = (text, o = {}) => new Paragraph({ children: runs(text, o),
  spacing: { before: o.before ?? 0, after: o.after ?? 70, line: o.line ?? 250 }, alignment: o.align, keepNext: o.keepNext });
const bullet = (text, o = {}) => new Paragraph({ children: runs(text, o), numbering: { reference: "bullets", level: 0 },
  spacing: { before: 0, after: o.after ?? 30, line: 245 }, keepNext: o.keepNext });
const H1 = (num, text, note) => new Paragraph({ heading: HeadingLevel.HEADING_1, keepNext: true,
  border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: C.teal, space: 2 } },
  spacing: { before: 150, after: 70 }, children: [
    new TextRun({ text: `${num}  `, font: HEAD, size: 25, color: C.teal, bold: true }),
    new TextRun({ text, font: HEAD, size: 25, color: C.navy, bold: true }),
    ...(note ? [new TextRun({ text: `   ${note}`, font: BODY, size: 16, color: C.muted, italics: true })] : [])] });
const H2 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_2, keepNext: true, spacing: { before: 90, after: 40 },
  children: runs(text, { bold: true, color: C.navy, size: 21 }) });

// ---------- tables ----------
const thin = { style: BorderStyle.SINGLE, size: 4, color: C.border };
const borders = { top: thin, bottom: thin, left: thin, right: thin };
function cellParas(content, o) {
  const items = Array.isArray(content) ? content : [content];
  return items.map((it) => {
    const isB = typeof it === "string" && it.startsWith("- ");
    return new Paragraph({ children: runs(isB ? it.slice(2) : it, { size: o.size || TSZ, color: o.color, bold: o.bold }),
      numbering: isB ? { reference: "cellbullets", level: 0 } : undefined,
      spacing: { after: 10, line: 228 }, alignment: o.align });
  });
}
function cell(content, width, o = {}) {
  return new TableCell({ width: { size: width, type: WidthType.DXA }, borders,
    shading: o.fill ? { type: ShadingType.CLEAR, fill: o.fill, color: "auto" } : undefined,
    margins: { top: 30, bottom: 30, left: 70, right: 70 }, columnSpan: o.span, children: cellParas(content, o) });
}
function table(widths, header, rows, o = {}) {
  const trs = [];
  if (header) trs.push(new TableRow({ tableHeader: true, cantSplit: true,
    children: header.map((h, i) => cell(h, widths[i], { fill: C.navy, color: C.white, bold: true })) }));
  rows.forEach((r, ri) => trs.push(new TableRow({ cantSplit: true, children: r.map((c, i) =>
    cell(c, widths[i], { fill: i === 0 && o.firstCol ? C.light : (ri % 2 === 1 ? "FAFBFC" : undefined),
      bold: i === 0 && o.firstCol, color: i === 0 && o.firstCol ? C.navy : undefined })) })));
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: widths, rows: trs });
}
const gap = (after = 60) => new Paragraph({ children: [], spacing: { after, before: 0, line: 120 } });
function callout(paras, col = C.teal, bg = "F1F7F7") {
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ cantSplit: true, children: [
    new TableCell({ width: { size: W, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, fill: bg, color: "auto" },
      borders: { top: thin, bottom: thin, right: thin, left: { style: BorderStyle.SINGLE, size: 30, color: col } },
      margins: { top: 50, bottom: 50, left: 140, right: 110 },
      children: paras.map((t) => new Paragraph({ children: runs(t, { size: 19 }), spacing: { after: 30, line: 240 } })) })] })] });
}

// =====================================================================================
// Status chip for a live-evaluation string: only a string that does not start with NOT / IN PROGRESS / PENDING counts as measured
const liveChip = (v) => /^\s*(NOT|PENDING)/i.test(v) ? "[[UNVER]]" : /^\s*IN PROGRESS/i.test(v) ? "[[PROG]]" : /^\s*Measured/i.test(v) ? "[[MEAS]]" : "[[TEST]]";
function screenshot(file, wpt, caption) {
  const buf = fs.readFileSync(path.join(__dirname, "assets", file));
  const pw = buf.readUInt32BE(16), ph = buf.readUInt32BE(20);
  return [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 40, after: 20 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: buf, transformation: { width: wpt, height: Math.round(wpt * ph / pw) },
      altText: { title: caption, description: caption, name: file } })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: runs(caption, { italics: true, size: 16, color: C.muted }) })];
}
const c = [];

// ---------- Title block ----------
c.push(new Paragraph({ spacing: { after: 30 }, children: [
  new TextRun({ text: "Contract Intelligence for the EPC Platform", font: HEAD, size: 34, bold: true, color: C.navy })] }));
c.push(P("Take-home submission · Product Manager, EPC Platform · {date}", { color: C.muted, size: 18, after: 60 }));
c.push(callout([
  "**Status labels.** [[IMPL]] built in the prototype · [[TEST]] covered by automated tests · [[SIM]] a stand-in, not the real control · " +
  "[[PROP]] future work, not built · [[ASSUME]] an unverified guess (A-numbers in ASSUMPTIONS.md). " +
  "**Output tags.** [[AI]] model draft, never final · [[CALC]] deterministic Python · [[HUMAN]] decision by a named reviewer.",
  "All clause text is the fictional Appendix B sample. **₹ figures use an illustrative Contract Price of ₹100 Cr** [[ASSUME]] (A1) **and are exposure arithmetic, not amounts payable.** " +
  "Value estimates are hypotheses to validate, not measured savings. This is an assignment MVP, not production software.",
]));

// ---------- PART 1 ----------
c.push(H1("Part 1", "The whole process: eight stages"));
const p1w = [1500, 1540, 2300, 2380, 2458];
c.push(table(p1w, ["Stage", "Who does the work", "In → Out", "Biggest expected pain", "Where AI helps · where it shouldn't"], [
  ["1 Tender & bid", "Bid manager, estimators, engineers, contracts / legal, management",
    "In: ITB, GCC/SCC, specs, BOQ, **corrigenda**, vendor quotes. Out: bid/no-bid, estimate, risk and deviation lists, offer",
    "Thousands of pages read in weeks by a team that won't run the job; a late corrigendum (Corr. 2 came 10 days before bid due) misses the estimate",
    "Helps: clause extraction with citations, corrigendum diff, compliance matrix. **Not:** bid/no-bid or final price (commercial judgement someone must own)"],
  ["2 Contract award", "Contracts manager, project manager, legal, treasury, planners",
    "In: LOA, signed contract + corrigenda, bid assumptions. Out: PBG in 21 days, advance BG, milestones, **obligation register** (often a spreadsheet, or none)",
    "Obligations stay in PDFs and bid-team heads; the 21-day PBG and 14-day claim time-bar become nobody's task",
    "Helps: typed obligations with clause + page, dates and ₹ computed in code, routed to owners. **Not:** interpreting conflicting clauses (flag to legal)"],
  ["3 Engineering", "Engineering manager, engineers, document control; client reviewer",
    "In: specs, FEED, codes, vendor data. Out: P&IDs, datasheets, drawings, MTOs, requisitions, client review codes, AFC drawings",
    "Repeated client comment cycles delay AFC; late MTO changes force re-buys; shop or site works from a superseded revision",
    "Helps: comment/turnaround tracking, revision consistency (register ↔ requisition ↔ PO). **Not:** design calcs or pressure-equipment code sign-off"],
  ["4 Procurement", "Procurement manager, buyers, expediters, inspectors; vendors",
    "In: requisitions, approved vendors, specs, **contract restrictions** (SCC 16.2, 14.2). Out: bid evaluations, POs, inspection releases, site receipts",
    "Buying owner-supplied ≥ 8\" pipe; ordering on unapproved revisions; late slips; no evidence kept for the narrow SCC 14.2 plate price variation",
    "Helps: bid-comparison drafts, vendor-document reading, requisition vs contract-restriction checks. **Not:** choosing vendors or awarding POs"],
  ["5 Shop fabrication", "Shop manager, welders, QA/QC and NDT staff, client inspectors",
    "In: AFC drawings, plates + material certificates, weld procedures, inspection plan. Out: bullets/vessels, NDT and hydrotest reports, data record (MDR), dispatch release",
    "Waiting for inspectors at hold points; rework from revision mismatch; MDR built at the end, so one missing certificate delays dispatch",
    "Helps: MDR completeness vs inspection plan, hold-point notices. **Not:** accepting welds or reading NDT results (certified, safety-critical)"],
  ["6 Site construction", "Construction manager, site engineers, subcontractors, HSE, stores",
    "In: AFC drawings, materials incl. owner pipe, work fronts (SCC 1.4), permits. Out: installed works, daily progress reports, **hindrance register**, measurements, material reconciliation",
    "Hindrances logged but not notified within 14 days, so the claim or EOT may be deemed waived (SCC 18.1); wastage over 2.5% recovered at 1.5×",
    "Helps: spotting claim events in reports and starting notice clocks; material reconciliation. **Not:** permit-to-work, lifting or other safety go/no-go"],
  ["7 Commissioning", "Commissioning team, vendor specialists, client operations",
    "In: mechanically complete systems, punch lists, procedures. Out: **MC certificate**, punch closure, performance tests, handover dossier, **final acceptance**",
    "Incomplete dossier delays final acceptance → DLP end → retention and PBG release; actual MC/FA dates never reach commercial",
    "Helps: dossier completeness, punch-list ageing, feeding actual MC/FA dates to the date engine. **Not:** deciding the plant is safe to receive LPG"],
  ["8 Billing & closeout", "Billing engineer / QS, claims, finance; client Engineer-in-Charge",
    "In: measurements, certificates, rates, variations, notices, LD. Out: RA bills, certified payments, claims/EOT, final bill, retention and BG release",
    "Certified deductions not checked (retention, advance recovery + interest, wastage, LD, cross-contract set-off SCC 25.1); retention and BGs released late",
    "Helps: claim drafts from logged evidence [[AI]]; recomputing every deduction [[CALC]]. **Not:** an LLM producing payable amounts"],
], { firstCol: true }));
c.push(gap(40));
c.push(H2("The handoff that loses most: Tender & bid → Contract award"));
c.push(P("The bid team reads every clause and corrigendum, then moves to the next tender. The project team receives the signed PDF, the estimate and a kick-off deck; nothing turns clauses into owned, dated obligations. What breaks downstream (Appendix B):", { after: 30 }));
c.push(bullet("**Schedule and LD:** Corrigendum No. 2 doubles SCC 12.1 LD to 1% per week, so the 10% cap arrives at week 10, not 20. Six weeks late is ₹6 Cr of exposure, not ₹3 Cr; a plan built on 0.5% under-values every week of float."));
c.push(bullet("**What billing can claim:** SCC 18.1 needs written notice within 14 days or the claim \"shall be deemed waived\". If site engineers don't know, owner-caused delays (late work fronts, SCC 1.4) go un-notified and the basis for EOT may be lost (the legal outcome depends on the facts)."));
c.push(bullet("**What procurement can buy:** SCC 16.2 makes ≥ 8\" pipe owner-supplied, so a requisition without that flag buys it twice. SCC 14.2 price variation covers only bullet plates and owner delay, so the evidence must be kept on those POs."));
c.push(bullet("**Treasury and closeout:** PBG validity = DLP end + 90 days, and DLP = later of FA + 12 months or MC + 18 months. Unmanaged, BGs are extended in a panic or paid for too long, and retention is released late.", { after: 40 }));

// ---------- PART 2 ----------
c.push(H1("Part 2", "Where to start: three picks, one system"));
c.push(P("Pick 1 creates the **approved obligation register**; Picks 2 and 3 read it. One foundation and two consumers, deliberately ranging from AI-heavy to almost fully deterministic.", { after: 50 }));
const p2w = [1270, 2970, 2969, 2969];
c.push(table(p2w, ["", "1  Contract Obligation Register  [[IMPL]]", "2  Claim Notice Guard  [[PROP]]", "3  Running-Bill Deduction Check  [[PROP]]"], [
  ["Problem · who",
    "Contracts manager and PM have no owned, amendment-correct list of what the contract requires; planners, buyers, site and billing act without the clause",
    "Site and planning engineers log hindrances but don't know which create an EOT/claim right, or that notice is due in 14 days (SCC 18.1)",
    "Billing engineer and finance receive certified RA bills whose deductions are hard to verify by hand"],
  ["Value (hypothesis) and how derived",
    "Risk: missing Corr. 2 understates SCC 12.1 exposure by ₹0.5 Cr per week of delay, up to ₹5 Cr at week 10 [[CALC]] on clause text. Time: a cited register by hand takes several days per contract [[ASSUME]] (A5); target ≥ 50% faster",
    "Each week of owner delay that is notified **and** granted as EOT removes up to ₹1 Cr of SCC 12.1 exposure (1% of CP). Events per project unknown [[ASSUME]] (A7)",
    "Cash at stake: ₹5 Cr retention (5%); ₹10 Cr advance recovered over ₹10–80 Cr billed (pro-rata [[ASSUME]] A3) + interest. Error rate unknown (A8), so value = confirmed discrepancies × ₹"],
  ["How we'd validate the value",
    "Pilot on 2–3 past contracts: time manual vs tool-assisted register (review included); score both against a lawyer-built gold register",
    "Replay hindrance registers of 1–2 closed projects: qualifying events vs notices sent in time; ₹ of claims lost as time-barred",
    "Re-check 12 months of certified bills on one project; finance confirms each discrepancy before it counts"],
  ["Effort · main risk",
    "Medium: ~2 engineers × 6–8 weeks to pilot [[ASSUME]] (A6). Risk: a confident wrong extraction someone relies on. Control: citations, grounding checks, named approval",
    "Medium-low once the register exists. Risk: a missed event in messy free-text reports; alert fatigue. Tune for recall; clock is code; a human sends the notice",
    "Low-medium: mostly deterministic, AI only reads certificate PDFs. Risk: our reading (e.g. recovery method) is wrong, so a discrepancy is a question, not a dispute"],
  ["How we'd know it worked",
    "Zero missed financial or time-bar obligations vs gold; 100% cited to clause + page; days from LOA to approved register; teams using register items",
    "% of qualifying events notified within 14 days (target 100%); claims rejected as time-barred (target 0); false alerts per week",
    "₹ of confirmed discrepancies; reviewer minutes per bill; % of bills checked before the 30-day payment clock"],
], { firstCol: true }));
c.push(gap(40));
c.push(H2("Left for later, on purpose"));
c.push(bullet("**Procurement compliance checker:** needs PO, vendor and spec data we don't have, and its rules (SCC 16.2, 14.2) come from the register; it is the next consumer."));
c.push(bullet("**Engineering revision ↔ requisition ↔ PO checks:** high value, but needs document-control and ERP integration first. **MDR and handover-dossier compilers:** good AI fit, less money at risk per build-week."));
c.push(bullet("**Cross-contract set-off view (SCC 25.1):** needs company-wide data; flagged per contract now. **AI bid/no-bid scoring: not planned** (judgement-heavy, little data, an AI score would be over-trusted).", { after: 40 }));
c.push(H2("Shared data that makes it one system, and what to set up first"));
c.push(table([1900, 4378, 3900], ["Shared record", "Key fields", "Written by → read by"], [
  ["Clause and document version", "clause_id (e.g. SCC 12.1), text, document, **page**, amended_by, supersedes", "Stages 1–2 → every stage"],
  ["Obligation / rule", "type, responsible party, trigger, parameters (rate, cap, days), source clause + page, status draft → approved, approver, flags", "Register + reviewer → Picks 2–3, procurement, treasury"],
  ["Key date", "LOA, MC, FA, DLP end (computed): planned vs **actual**", "Planning, commissioning → rule engine, Picks 2–3"],
  ["Event · ledger · item flags", "hindrance/variation events with evidence; RA bills, deductions, BGs; owner-supplied and PV-eligible item flags", "Site, billing, treasury, procurement"],
]));
c.push(P("**Set up first:** the versioned clause/obligation register with approval status, plus the key-date calendar (LOA, MC, FA). LD, DLP, BG validity, retention, advance recovery and notice clocks all key off these two. Shared IDs (contract_id, clause_id, milestone_id) are fixed on day one so later products link instead of copying.", { before: 50, after: 40 }));

// ---------- PART 3 ----------
c.push(H1("Part 3", "Making it real: the Contract Intelligence Engine"));
c.push(P("A working Streamlit prototype of Pick 1 [[IMPL]] [[TEST]]: contract PDF + corrigendum in, a cited, amendment-correct obligation register out. **Rule: the AI only drafts; code checks and calculates; a named person decides.**", { after: 50 }));
c.push(table([2050, 1500, 6628], ["Step", "Done by", "What it guarantees"], [
  ["1 PDF → clauses", "Python", "Clause ids and pages from the text layer; pages with no text are reported, not guessed"],
  ["2 Corrigendum applied", "Python", "Exact words, once, in the named clause only; old version kept; not-found or conflicting amendments fail loudly"],
  ["3 Obligations drafted", "LLM [[AI]]", "Typed obligations (deadline, LD, guarantee, notice…) each with source clause, page and verbatim quote; always a draft"],
  ["4 Grounding validation", "Python", "Quote must be verbatim; each number must sit next to its role wording with the right unit; the party must be named by the text"],
  ["5 Human review", "Reviewer [[HUMAN]]", "Approve, edit, reject (reason required) or send to Legal; every action audited; roles typed in the sidebar [[SIM]]"],
  ["6 Dates and ₹", "Python [[CALC]]", "Parameters come from obligations, so amendments flow through; \"preview\" until all inputs are approved; formula and assumptions shown"],
  ["7 Export", "Python", "JSON/CSV of approved obligations only, with source, amendment, approver and audit trail"],
], { firstCol: true }));
c.push(gap(40));
c.push(H2("Working on the Appendix B sample (Demo mode)"));
c.push(table([3000, 5678, 1500], ["Example", "Output", "Tag"], [
  ["Corrigendum No. 2 → SCC 12.1", "LD rate amended 0.5% → 1% per week; the rate cites Corrigendum No. 2 (p.1); v1 kept. **SCC 12.3 left unchanged** although it also says 0.5%", "Python (exact match)"],
  ["LD, 42 days late (SCC 12.1)", "**₹6.00 Cr** (₹3.00 Cr under the superseded text); cap reached at week 10, not 20. \"Preview\" until the obligation is approved", "[[CALC]]"],
  ["Milestone LD, 52 days (SCC 12.3)", "Clause lacks \"or part thereof\": shows **both readings, ₹3.50–4.00 Cr**, until a reviewer records a choice. No default", "[[CALC]] → [[HUMAN]]"],
  ["SCC 12.3 × SCC 26.1", "Does the 100% liability cap bound milestone LD? **Routed to Legal**; no cap applied or asserted; only the Legal role can approve", "[[HUMAN]]"],
  ["Key dates (LOA 1 Jan 2027)", "PBG due 22 Jan 2027; DLP end 1 Sep 2029; PBG validity 30 Nov 2029 (planned dates, A16)", "[[CALC]]"],
  ["Gaps flagged", "Annexure P-3 missing, so SCC 14.2 price variation can't be calculated; Corrigendum No. 1 **possibly** missing (numbering gap, not proof)", "Risk rules"],
]));
c.push(gap(40));
c.push(H2("Where it fails, and what I changed or would change"));
c.push(table([2650, 4400, 3128], ["Failure found", "What happens now", "What I would change next"], [
  ["**Swapped LD rate and cap** (Phase 5): every check passed; LD for 42 days showed ₹1.00 Cr instead of ₹6.00 Cr, a ₹5 Cr understatement",
    "Fixed in Phase 6A [[TEST]]: a number counts only if it sits next to its role wording with the right unit. Both fields are contradicted, approval is blocked and **LD shows no figure at all**",
    "Role wording is a finite vocabulary [[ASSUME]] (A22): unusual drafting is \"unverified\" and needs a person. Grow it from real tenders"],
  ["**Same clause number in two documents**: LD silently used the superseded 0.5%", "Critical risk raised; amendment not applied; LD blocked until a person says which copy is current [[TEST]]", "Document-control metadata to resolve versions automatically"],
  ["**Wrong responsible party / omitted obligation** (Phase 5): a seeded-error run let both through",
    "Phase 6A [[TEST]]: a party the text contradicts is blocked; duty sentences no obligation quotes are flagged; all 7 seeded errors are now handled. But the text names the party for only 5 of 18 obligations, so 13 need a reviewer's confirmation",
    "Human review stays mandatory; measure omissions against a larger, independently built gold set"],
  ["**Live model misread SCC 12.1** (Groq run): LD tagged as a DLP clause, no rate or cap, party Owner",
    "The party check contradicted it from the text and blocked it; LD shows **no figure** rather than a wrong one. The wrong category itself was not detected separately",
    "Check that each LD/guarantee clause yields an obligation of its kind; enforce a JSON schema at the provider"],
  ["**Scanned page, reworded or mis-aimed corrigendum, live API error**", "Reported, clause unchanged, critical risk raised, calculations say \"cannot calculate\"; a live error never falls back to demo data [[TEST]]", "OCR with confidence flags; a reviewed AI draft for reworded amendments"],
]));
c.push(gap(40));
c.push(H2("How a person checks the output before anyone relies on it"));
c.push(bullet("Every obligation shows its clause, page, verbatim quote and per-field evidence (\"1 is next to 'for each week', which marks the LD rate\"), so a reviewer checks against the source, not against the AI."));
c.push(bullet("Nothing is contractual until a named reviewer approves it. Legal-flagged items need the Legal role; rejections need a reason; edits re-validate; every action is audited. Interpretation choices are never pre-selected."));
c.push(bullet("**A failed source check can never be cleared by a reviewer's reason (D53).** The only ways forward are an edit that cites supporting source text and passes re-validation, or rejection. A reason is accepted only where the text is silent (e.g. confirming an unnamed party)."));
c.push(bullet("Calculations stay \"preview\" until every input is approved, show no figure if an input fails validation, and are labelled illustrative exposure, not approved liability. Export contains approved items only.", { after: 40 }));

c.push(...screenshot("ld_screenshot.png", 600, "Prototype, Demo mode: SCC 12.1 LD as amended (₹6.00 Cr preview, [Calc]) and SCC 12.3 showing both readings until a reviewer chooses."));
c.push(H2("Evidence and its limits"));
c.push(table([2600, 1500, 6078], ["What", "Status", "Detail"], [
  ["Automated tests", "[[TEST]]", "{tests_cases} test cases from {tests_functions} test functions; {tests_passed} passed; no network. Includes {hand_calcs} hand-worked financial checks and {adversarial_scenarios} adversarial failure scenarios"],
  ["Demo-mode results", "[[SIM]]", "Hand-authored reference extractions, not model output. Demo scores validate the pipeline, **not model accuracy**"],
  ["Live Groq accuracy", liveChip(F.live_groq), "{live_groq}"],
  ["Live Gemini accuracy", liveChip(F.live_gemini), "{live_gemini}"],
  ["Gold set", /PENDING/i.test(F.gold_signoff) ? "[[PEND]]" : "[[TEST]]", "{gold_obligations} obligations on 14 fictional clauses; {gold_questions} reviewer questions. Independent sign-off: **{gold_signoff}**. Far too small for production-grade accuracy claims"],
  ["Reviewer roles", "[[SIM]]", "Typed in the sidebar: a prototype simulation, not authentication"],
  ["Pilot, Picks 2–3, value claims", "[[PROP]]", "Not built or measured. No production-readiness or savings claim is made"],
]));
c.push(gap(40));
c.push(P("**Key assumptions** [[ASSUME]]: A1 Contract Price ₹100 Cr; A3 pro-rata advance recovery (SCC 7.2 is silent); A5–A8 baselines for value and effort, to be measured in a pilot; A16 planned MC/FA dates until actuals are entered; A22 the role-wording vocabulary. All 22 are in ASSUMPTIONS.md and shown in the app next to the outputs they affect.", { size: 19, after: 40 }));
c.push(P("**Prototype access.** {prototype_access}", { size: 19, after: 40 }));
c.push(P("**Tools used.** Claude Code (Anthropic) as coding and drafting assistant; Python with PyMuPDF, pydantic, Streamlit and pytest; optional Groq/Gemini providers behind one interface. **Supplementary (optional):** a 23-page decision rationale report (deliverables/) and phase documents, decision log and assumptions register (docs/, DECISIONS.md, ASSUMPTIONS.md).", { size: 19, after: 0 }));

// =====================================================================================
const doc = new Document({
  creator: "PM candidate", title: "EPC Platform PM take-home submission",
  styles: { default: { document: { run: { font: BODY, size: SZ, color: C.slate } } } },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 260, hanging: 180 } } } }] },
    { reference: "cellbullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 180, hanging: 130 } } } }] },
  ] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN, footer: 400 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
      new TextRun({ text: "EPC Platform PM take-home · fictional sample data · ", size: 15, color: C.muted, font: BODY }),
      new TextRun({ children: ["Page ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], size: 15, color: C.muted, font: BODY })] })] }) },
    children: c,
  }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log("wrote", OUT); });
