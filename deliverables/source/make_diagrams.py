"""Generate the report's diagrams as SVG source files (rendered to PNG separately).

Run:  python3 make_diagrams.py   -> writes diagrams/*.svg
"""
from pathlib import Path
from html import escape

OUT = Path(__file__).parent / "diagrams"
OUT.mkdir(exist_ok=True)

NAVY, TEAL, SLATE, LIGHT, BORDER = "#1F3A5F", "#2E7D7A", "#4A5568", "#F3F5F8", "#C9D1DB"
AMBER, RED, GREEN, MUTED, WHITE = "#B7791F", "#A23B3B", "#2F7D4F", "#6B7785", "#FFFFFF"
FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"


class SVG:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []
        self.parts.append(f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>')

    def rect(self, x, y, w, h, fill=WHITE, stroke=BORDER, sw=1.5, rx=8, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def text(self, x, y, s, size=16, weight="normal", color=SLATE, anchor="middle", italic=False):
        st = ' font-style="italic"' if italic else ""
        self.parts.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}"{st}>{escape(s)}</text>')

    def lines(self, x, y, items, size=16, weight="normal", color=SLATE, anchor="middle", lh=1.3):
        for i, s in enumerate(items):
            self.text(x, y + i * size * lh, s, size, weight, color, anchor)

    def arrow(self, x1, y1, x2, y2, color=SLATE, sw=2, dash=None, head=True):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        mid = f"m{abs(hash(color)) % 9999}"
        if head:
            self.parts.append(f'<defs><marker id="{mid}" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker></defs>')
        mk = f' marker-end="url(#{mid})"' if head else ""
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{d}{mk}/>')

    def path(self, d, color=SLATE, sw=2, dash=None, head=True):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        mid = f"p{abs(hash(color)) % 9999}"
        self.parts.append(f'<defs><marker id="{mid}" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker></defs>')
        mk = f' marker-end="url(#{mid})"' if head else ""
        self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da}{mk}/>')

    def circle(self, cx, cy, r, fill, stroke="none"):
        self.parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}"/>')

    def save(self, name):
        body = "\n".join(self.parts)
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">\n{body}\n</svg>\n'
        (OUT / f"{name}.svg").write_text(svg)


# 1. Lifecycle with the critical handoff -------------------------------------------------
def lifecycle():
    s = SVG(1600, 600)
    stages = [("Tender", "& bid"), ("Contract", "award"), ("Engineering", ""), ("Procurement", ""),
              ("Shop", "fabrication"), ("Site", "construction"), ("Commissioning", ""), ("Billing &", "closeout")]
    x0, gap, bw, bh, y = 30, 18, 176, 104, 150
    centers = []
    for i, (a, b) in enumerate(stages):
        x = x0 + i * (bw + gap)
        hot = i < 2
        s.rect(x, y, bw, bh, fill=NAVY if hot else LIGHT, stroke=NAVY if hot else BORDER)
        s.circle(x + 24, y + 24, 14, TEAL if hot else NAVY)
        s.text(x + 24, y + 29, str(i + 1), 14, "bold", WHITE)
        col = WHITE if hot else NAVY
        if b:
            s.lines(x + bw / 2, y + 60, [a, b], 17, "bold", col)
        else:
            s.text(x + bw / 2, y + 68, a, 17, "bold", col)
        if i < 7:
            s.arrow(x + bw + 2, y + bh / 2, x + bw + gap - 2, y + bh / 2, MUTED, 2)
        centers.append(x + bw / 2)
    # handoff marker between stage 1 and 2
    hx = x0 + bw + gap / 2
    s.rect(hx - 16, y - 16, 32, bh + 32, fill="none", stroke=RED, sw=3, rx=10, dash="7,5")
    s.text(30, 58, "Critical handoff: bid team → project team (Stage 1 → Stage 2)", 20, "bold", RED, "start")
    s.text(30, 84, "Clause and corrigendum knowledge leaves with the bid team; nothing turns clauses into owned, dated obligations", 15, "normal", SLATE, "start")
    s.arrow(hx, 92, hx, y - 18, RED, 2)
    # downstream breakages
    callouts = [
        (3, "Procurement", ["SCC 16.2: owner supplies ≥ 8\" pipe;", "buying it again duplicates cost"]),
        (5, "Site", ["SCC 18.1: 14-day claim notice;", "if missed, claim may be deemed waived"]),
        (6, "Commissioning → treasury", ["SCC 22.1 / 4.1: DLP end and PBG", "validity depend on actual MC/FA dates"]),
        (7, "Billing / planning", ["Corrigendum 2: SCC 12.1 LD now 1%/week;", "10% cap reached at week 10, not 20"]),
    ]
    cw, cy = 360, 390
    for k, (idx, title, body) in enumerate(callouts):
        cx = 30 + k * (cw + 20)
        s.rect(cx, cy, cw, 120, fill=WHITE, stroke=RED, sw=1.5)
        s.rect(cx, cy, 8, 120, fill=RED, stroke=RED, rx=2)
        s.text(cx + 24, cy + 32, title, 17, "bold", NAVY, "start")
        s.lines(cx + 24, cy + 62, body, 15, "normal", SLATE, "start")
        s.path(f"M{centers[idx]},{y + bh + 4} L{centers[idx]},{y + bh + 40} L{cx + cw / 2},{cy - 30} L{cx + cw / 2},{cy - 4}", RED, 1.5, "5,4")
    s.text(800, 560, "Clause effects shown are taken from Appendix B (fictional sample). LD figures describe exposure, not amounts payable.", 14, "normal", MUTED, italic=True)
    s.save("01_lifecycle_handoff")


# 2. Eight tools vs one system -----------------------------------------------------------
def tools_vs_system():
    s = SVG(1600, 640)
    names = ["Tender", "Award", "Engineering", "Procurement", "Fabrication", "Site", "Commissioning", "Billing"]
    # left panel
    s.rect(20, 20, 760, 600, fill=LIGHT, stroke=BORDER, rx=14)
    s.text(400, 66, "Eight separate tools", 24, "bold", NAVY)
    s.text(400, 96, "Each team keeps its own copy of the contract and its own dates", 15, "normal", SLATE)
    for i, n in enumerate(names):
        col, row = i % 4, i // 4
        x, y = 60 + col * 175, 150 + row * 220
        s.rect(x, y, 150, 120, fill=WHITE, stroke=BORDER)
        s.text(x + 75, y + 36, n, 17, "bold", NAVY)
        s.rect(x + 22, y + 56, 106, 44, fill="#FBF3E4", stroke=AMBER, sw=1, rx=4)
        s.lines(x + 75, y + 74, ["own copy of", "clauses & dates"], 12, "normal", AMBER)
    for a in (0, 1, 2, 4, 5, 6):
        ax = 60 + (a % 4) * 175 + 150
        ay = 150 + (a // 4) * 220 + 36
        s.arrow(ax + 2, ay, ax + 23, ay, RED, 1.5)
    s.path("M590,272 C590,320 135,310 135,366", RED, 1.5, "5,4")
    s.text(400, 588, "Email, spreadsheets and re-keying between teams; amendments reach some copies, not all", 15, "normal", RED, italic=True)
    # right panel
    s.rect(820, 20, 760, 600, fill=WHITE, stroke=NAVY, sw=2, rx=14)
    s.text(1200, 66, "One connected system", 24, "bold", NAVY)
    s.text(1200, 96, "One approved record of what the contract says and what actually happened", 15, "normal", SLATE)
    s.rect(1010, 270, 380, 130, fill=NAVY, stroke=NAVY, rx=12)
    s.lines(1200, 316, ["Contract Obligation Register", "+ Key-Dates Calendar"], 20, "bold", WHITE)
    s.text(1200, 378, "versioned · cited · human-approved", 14, "normal", "#CFE3E2")
    for i, n in enumerate(names):
        col, row = i % 4, i // 4
        x, y = 860 + col * 178, 130 + row * 330
        s.rect(x, y, 150, 70, fill=LIGHT, stroke=BORDER)
        s.text(x + 75, y + 42, n, 17, "bold", NAVY)
        tx, ty = x + 75, (y + 70) if row == 0 else y
        s.arrow(tx, ty, 1200 + (tx - 1200) * 0.35, 270 if row == 0 else 400, TEAL, 2, head=False)
    s.text(1200, 588, "Each team reads and writes the same records; an approved amendment updates every downstream number", 15, "normal", TEAL, italic=True)
    s.save("02_tools_vs_system")


# 3. Platform: one foundation, two consumers --------------------------------------------
def platform():
    s = SVG(1600, 560)
    s.rect(30, 190, 230, 120, fill=LIGHT, stroke=BORDER)
    s.lines(145, 240, ["Contract PDFs", "+ corrigenda"], 18, "bold", NAVY)
    s.arrow(262, 250, 352, 250, SLATE, 2.5)
    s.rect(355, 150, 470, 200, fill=NAVY, stroke=NAVY, rx=14)
    s.text(590, 196, "1 · Contract Intelligence Engine", 22, "bold", WHITE)
    s.text(590, 226, "Contract Obligation Register", 18, "normal", "#CFE3E2")
    s.lines(590, 266, ["obligations · rules · key dates", "each cited to clause and page", "approved by a named reviewer"], 15, "normal", WHITE)
    s.rect(500, 118, 180, 34, fill=TEAL, stroke=TEAL, rx=17)
    s.text(590, 141, "FIRST MVP · PROTOTYPE", 13, "bold", WHITE)
    # consumers
    s.rect(1010, 60, 560, 150, fill=WHITE, stroke=TEAL, sw=2)
    s.text(1290, 100, "2 · Claim Notice Guard", 20, "bold", NAVY)
    s.lines(1290, 132, ["site events (DPR, hindrance register) start", "the SCC 18.1 14-day notice clock;", "a person sends the notice"], 15, "normal", SLATE)
    s.rect(1010, 290, 560, 150, fill=WHITE, stroke=TEAL, sw=2)
    s.text(1290, 330, "3 · Running-Bill Deduction Check", 20, "bold", NAVY)
    s.lines(1290, 362, ["certified RA bills re-checked against approved rules:", "retention, advance recovery, wastage, LD;", "discrepancies raised by a person"], 15, "normal", SLATE)
    s.path("M827,210 C920,210 920,135 1006,135", TEAL, 2.5)
    s.path("M827,290 C920,290 920,365 1006,365", TEAL, 2.5)
    s.text(915, 250, "reads approved", 13, "normal", TEAL)
    s.text(915, 268, "obligations", 13, "normal", TEAL)
    # deferred
    s.rect(355, 420, 470, 100, fill=WHITE, stroke=MUTED, sw=1.5, dash="7,5")
    s.text(590, 458, "Procurement Compliance Checker", 18, "bold", MUTED)
    s.text(590, 486, "deferred: needs PO, vendor and spec data", 15, "normal", MUTED)
    s.arrow(590, 352, 590, 416, MUTED, 1.5, "5,4")
    s.save("03_platform")


# 4. Architecture: lanes for Calc / AI / Human ------------------------------------------
def architecture():
    s = SVG(1600, 600)
    lanes = [("Deterministic", "Python [Calc]", NAVY, 80), ("LLM provider", "[AI] draft only", AMBER, 250), ("Human", "reviewer [Human]", GREEN, 420)]
    for name, tag, col, y in lanes:
        s.rect(20, y, 1560, 150, fill=LIGHT if col != AMBER else "#FBF3E4", stroke=BORDER, rx=10)
        s.rect(20, y, 12, 150, fill=col, stroke=col, rx=4)
        s.text(50, y + 34, name, 17, "bold", col, "start")
        s.text(50, y + 58, tag, 14, "normal", col, "start")
    s.text(800, 50, "Contract Intelligence Engine: processing flow (as built; grounding hardened in Phase 6A)", 20, "bold", NAVY)
    steps = [  # (label lines, lane index, x)
        (["1 Ingest PDF", "text + page no."], 0, 290), (["2 Split into", "clauses (regex)"], 0, 460),
        (["3 Apply", "corrigenda"], 0, 630), (["4 Extract typed", "obligations"], 1, 800),
        (["5 Validate: quote,", "number roles, party"], 0, 970), (["6 Risk rules", "R01–R17"], 0, 1140),
        (["7 Approve · edit ·", "reject · to legal"], 2, 1310), (["8 Dates & money", "approved inputs"], 0, 1480),
    ]
    ys = {0: 150, 1: 320, 2: 490}
    bw, bh = 155, 74
    prev = None
    for lines_, lane, x in steps:
        col = [NAVY, AMBER, GREEN][lane]
        y = ys[lane]
        s.rect(x - bw / 2, y - bh / 2 + 8, bw, bh, fill=WHITE, stroke=col, sw=2)
        s.lines(x, y + 2, lines_, 14, "bold", col)
        if prev:
            px, py = prev
            if py == y:
                s.arrow(px + bw / 2, py + 8, x - bw / 2 - 2, y + 8, SLATE, 2)
            else:
                s.path(f"M{px + bw / 2},{py + 8} L{(px + x) / 2},{py + 8} L{(px + x) / 2},{y + 8} L{x - bw / 2 - 2},{y + 8}", SLATE, 2)
        prev = (x, y)
    s.text(800, 388, "Groq · Gemini · Demo (reference extractions) behind one interface", 13, "normal", AMBER)
    s.text(1310, 558, "Legal role for legal flags · no override of a failed check", 13, "normal", GREEN)
    s.text(800, 592, "Export contains approved items only, each with source clause, page, reviewer and timestamp.", 14, "normal", MUTED, italic=True)
    s.save("04_architecture")


# 5. Roadmap ------------------------------------------------------------------------------
def roadmap():
    s = SVG(1600, 470)
    s.text(30, 40, "Assignment phases (status as of 8 December 2026)", 18, "bold", NAVY, "start")
    phases = [("1", "Requirements", "& strategy", "Complete · approved", GREEN),
              ("2", "Process map", "& prioritisation", "Complete · approved", GREEN),
              ("3", "Prototype", "design", "Complete · approved", GREEN),
              ("4", "Working", "implementation", "Complete · approved", GREEN),
              ("5", "Testing &", "validation", "Accepted · test milestone", GREEN),
              ("6A", "Trustworthiness", "hardening", "Accepted · build milestone", GREEN),
              ("6", "Four-page", "submission", "Written · 8 Dec 2026", AMBER)]
    w, h, x0, y = 214, 110, 30, 70
    for i, (n, a, b, st, col) in enumerate(phases):
        x = x0 + i * (w + 8)
        pts = f"{x},{y} {x + w - 28},{y} {x + w},{y + h / 2} {x + w - 28},{y + h} {x},{y + h} {x + 28 if i else x},{y + h / 2}"
        fill = (NAVY if col == GREEN else "#4A6A8F") if col != MUTED else LIGHT
        self_col = WHITE if col != MUTED else NAVY
        s.parts.append(f'<polygon points="{pts}" fill="{fill}" stroke="{NAVY if col != MUTED else BORDER}" stroke-width="1.5"/>')
        s.text(x + w / 2, y + 40, f"Phase {n}", 14, "bold", "#CFE3E2" if col != MUTED else MUTED)
        s.lines(x + w / 2, y + 64, [a, b], 16, "bold", self_col)
        s.rect(x + 10, y + h + 14, w - 20, 30, fill=WHITE, stroke=col, sw=1.5, rx=15)
        s.text(x + w / 2, y + h + 34, st, 12, "bold", col)
    s.text(30, 290, "Product sequence after the assignment (proposed)", 18, "bold", NAVY, "start")
    prods = [("Contract Intelligence", "Engine (MVP)", TEAL, False), ("Claim Notice", "Guard", NAVY, False),
             ("Running-Bill", "Deduction Check", NAVY, False), ("Procurement", "Compliance Checker", MUTED, True),
             ("Portfolio view", "(SCC 25.1 set-off)", MUTED, True)]
    w2 = 290
    for i, (a, b, col, dashed) in enumerate(prods):
        x = 30 + i * (w2 + 22)
        s.rect(x, 315, w2, 90, fill=WHITE if dashed else LIGHT, stroke=col, sw=2, dash="7,5" if dashed else None)
        s.lines(x + w2 / 2, 352, [a, b], 17, "bold", col)
        if i < 4:
            s.arrow(x + w2 + 2, 360, x + w2 + 20, 360, SLATE, 2)
    s.text(800, 445, "Solid = prioritised now · Dashed = deliberately deferred · all products read the same approved register", 14, "normal", MUTED, italic=True)
    s.save("05_roadmap")


if __name__ == "__main__":
    for f in (lifecycle, tools_vs_system, platform, architecture, roadmap):
        f()
    print("SVGs written to", OUT)
