"""Build the project overview PDF for an external reader.

    cd project_tensor_network
    uv run python docs/overview/make_overview.py docs/project_overview.pdf

Design choices (see the decision log):
- Palette: pypalettes "X33" (dark teal, teal, light teal, stone, sand, copper).
- Type: Avenir Next for headings and labels, Charter for body text (sans/serif pairing; serif reads
  well in long printed text). Both ship with macOS; the script falls back to Helvetica/Times elsewhere.
- Writing: lead with the point, one idea per paragraph, define each technical term where it first
  appears, active voice, no Latin abbreviations.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt
from pypalettes import load_cmap
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "project_overview.pdf"

# ---------------------------------------------------------------- palette
DARK, TEAL, LTEAL, STONE, SAND, COPPER = (c[:7] for c in load_cmap("X33").colors)
STONE_LIGHT = "#EEF0E8"  # STONE mixed with white, for zebra rows and tiles
INK = "#1E2B30"          # body text: near-black with a hint of DARK


def C(hex_):
    return colors.HexColor(hex_)


# ---------------------------------------------------------------- fonts
def register_fonts():
    avenir = "/System/Library/Fonts/Avenir Next.ttc"
    charter = "/System/Library/Fonts/Supplemental/Charter.ttc"
    try:
        pdfmetrics.registerFont(TTFont("Sans", avenir, subfontIndex=7))       # Regular
        pdfmetrics.registerFont(TTFont("Sans-Medium", avenir, subfontIndex=5))
        pdfmetrics.registerFont(TTFont("Sans-Demi", avenir, subfontIndex=2))
        pdfmetrics.registerFont(TTFont("Sans-Bold", avenir, subfontIndex=0))
        pdfmetrics.registerFont(TTFont("Serif", charter, subfontIndex=0))
        pdfmetrics.registerFont(TTFont("Serif-Italic", charter, subfontIndex=1))
        pdfmetrics.registerFont(TTFont("Serif-Bold", charter, subfontIndex=3))
        pdfmetrics.registerFont(TTFont("Serif-BoldItalic", charter, subfontIndex=2))
        pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold",
                                      italic="Serif-Italic", boldItalic="Serif-BoldItalic")
        pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Demi",
                                      italic="Sans", boldItalic="Sans-Demi")
        return {"sans": "Sans", "sans_med": "Sans-Medium", "sans_demi": "Sans-Demi",
                "sans_bold": "Sans-Bold", "serif": "Serif"}
    except Exception:  # not on macOS: standard PDF fonts
        return {"sans": "Helvetica", "sans_med": "Helvetica", "sans_demi": "Helvetica-Bold",
                "sans_bold": "Helvetica-Bold", "serif": "Times-Roman"}


F = register_fonts()

# ---------------------------------------------------------------- styles
PAGE_W, PAGE_H = A4
MARGIN = 2.0 * cm
TEXT_W = PAGE_W - 2 * MARGIN
BAND_H = 6.2 * cm

body = ParagraphStyle("body", fontName=F["serif"], fontSize=10.2, leading=14.6, textColor=C(INK),
                      spaceAfter=6, alignment=TA_LEFT)
lead = ParagraphStyle("lead", parent=body, fontSize=12.2, leading=17.5, textColor=C(DARK), spaceAfter=10)
h2 = ParagraphStyle("h2", fontName=F["sans_demi"], fontSize=13.5, leading=17, textColor=C(DARK),
                    spaceBefore=12, spaceAfter=1, keepWithNext=1)
kicker = ParagraphStyle("kicker", fontName=F["sans_demi"], fontSize=7.6, leading=10, textColor=C(COPPER),
                        spaceBefore=12, spaceAfter=0, keepWithNext=1)
intro = ParagraphStyle("intro", parent=body, keepWithNext=1)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=13, bulletIndent=0, spaceAfter=3.5,
                        bulletFontName=F["sans_bold"], bulletColor=C(TEAL))
cell = ParagraphStyle("cell", fontName=F["serif"], fontSize=8.9, leading=11.6, textColor=C(INK))
cell_head = ParagraphStyle("cellh", fontName=F["sans_demi"], fontSize=8.2, leading=10.5,
                           textColor=colors.white)
cell_key = ParagraphStyle("cellk", parent=cell, fontName=F["sans_med"], textColor=C(DARK))
caption = ParagraphStyle("cap", fontName=F["sans"], fontSize=8, leading=10.5, textColor=C("#5A6A70"),
                         spaceBefore=3, spaceAfter=4)
stat_num = ParagraphStyle("statn", fontName=F["sans_bold"], fontSize=21, leading=24, textColor=C(TEAL))
stat_txt = ParagraphStyle("statt", fontName=F["sans"], fontSize=8.4, leading=11, textColor=C(DARK))
callout_style = ParagraphStyle("callout", parent=body, fontSize=10.4, leading=15, textColor=C(DARK),
                               spaceAfter=0)


def P(text, style=body):
    return Paragraph(text, style)


def bullets(*items):
    return [Paragraph(t, bullet, bulletText="•") for t in items]


def section(label, title):
    """Small copper kicker above a dark heading, then a short sand rule."""
    rule = Table([[""]], colWidths=[1.6 * cm], rowHeights=[2.2])
    rule.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(SAND)),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    rule.hAlign = "LEFT"
    rule.keepWithNext = 1
    gap = Spacer(1, 6)
    gap.keepWithNext = 1
    return [P(label.upper(), kicker), P(title, h2), rule, gap]


def callout(text):
    t = Table([[P(text, callout_style)]], colWidths=[TEXT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C(STONE_LIGHT)),
        ("LINEBEFORE", (0, 0), (0, -1), 3.2, C(COPPER)),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return t


def stat_tiles(items):
    gap = 0.35 * cm
    w = (TEXT_W - 2 * gap) / 3
    row = []
    for number, text in items:
        inner = Table([[P(number, stat_num)], [P(text, stat_txt)]], colWidths=[w - 0.5 * cm])
        inner.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                   ("TOPPADDING", (0, 0), (-1, -1), 0),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        row += [inner, ""]
    row = row[:-1]
    t = Table([row], colWidths=[w, gap, w, gap, w])
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
             ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]
    for col in (0, 2, 4):
        style += [("BACKGROUND", (col, 0), (col, 0), C(STONE_LIGHT)),
                  ("LINEABOVE", (col, 0), (col, 0), 2.4, C(TEAL))]
    t.setStyle(TableStyle(style))
    return t


def data_table(rows, widths, key_col=True):
    data = [[P(c, cell_head) for c in rows[0]]]
    for r in rows[1:]:
        data.append([P(c, cell_key if (key_col and i == 0) else cell) for i, c in enumerate(r)])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C(DARK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C(STONE_LIGHT)]),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, C(SAND)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    return t


# ---------------------------------------------------------------- figure
def figure(path: Path) -> None:
    plt.rcParams["font.family"] = ["Avenir Next", "DejaVu Sans"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.4, 2.9), gridspec_kw={"width_ratios": [1.45, 1]})
    xs = [0, 1.5, 3]
    for x0, x1 in [(-0.9, -0.3), (0.3, 1.2), (1.8, 2.7), (3.3, 3.9)]:
        a.plot([x0, x1], [0, 0], color=DARK, lw=1.6, solid_capstyle="round")
    for x, name in zip(xs, "ABC"):
        a.add_patch(plt.Circle((x, 0), 0.3, color=TEAL, zorder=3))
        a.text(x, -0.01, name, color="white", ha="center", va="center", fontsize=13, weight="bold", zorder=4)
    for x, d in [(-0.6, "10"), (0.75, "1000"), (2.25, "10"), (3.6, "1000")]:
        a.text(x, 0.11, d, ha="center", fontsize=8.5, color=DARK)
    a.text(-0.95, -0.72, "(AB)C", fontsize=10, color=DARK, weight="bold", va="center")
    a.text(-0.95, -1.12, "A(BC)", fontsize=10, color=DARK, weight="bold", va="center")
    for y, val, col in [(-0.72, 0.2, LTEAL), (-1.12, 20.0, COPPER)]:
        a.add_patch(plt.Rectangle((0.0, y - 0.13), max(val / 20.0 * 3.9, 0.06), 0.26, color=col))
    a.text(0.15, -0.72, "  0.2 million multiplications", fontsize=8.8, color=DARK, va="center")
    a.text(0.12, -1.12, "20 million multiplications", fontsize=8.8, color="white", va="center", weight="bold")
    a.set_xlim(-1.1, 4.1); a.set_ylim(-1.4, 0.6); a.set_aspect("equal"); a.axis("off")
    a.set_title("(a) Same product, 100× different cost", fontsize=9.5, color=DARK, loc="left")
    n = 4
    for i in range(n):
        for j in range(n):
            if i + 1 < n: b.plot([i, i + 1], [j, j], color=DARK, lw=1.3, zorder=1)
            if j + 1 < n: b.plot([i, i], [j, j + 1], color=DARK, lw=1.3, zorder=1)
            b.add_patch(plt.Circle((i, j), 0.16, color=TEAL if (i + j) % 2 else LTEAL, zorder=3))
    b.set_xlim(-0.4, n - 0.6); b.set_ylim(-0.4, n - 0.6); b.set_aspect("equal"); b.axis("off")
    b.set_title("(b) 2D Ising model as a network", fontsize=9.5, color=DARK, loc="left")
    fig.tight_layout(w_pad=2.5)
    fig.savefig(path, dpi=220, transparent=True)
    plt.close(fig)


# ---------------------------------------------------------------- page decoration
def first_page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(C(DARK))
    canvas.rect(0, PAGE_H - BAND_H, PAGE_W, BAND_H, stroke=0, fill=1)
    canvas.setFillColor(C(TEAL))
    canvas.rect(0, PAGE_H - BAND_H, PAGE_W, 0.18 * cm, stroke=0, fill=1)
    canvas.setFillColor(C(SAND))
    canvas.rect(0, PAGE_H - BAND_H - 0.08 * cm, PAGE_W * 0.33, 0.08 * cm, stroke=0, fill=1)
    # network motif in the band
    canvas.setStrokeColor(C(TEAL)); canvas.setLineWidth(1.1)
    pts = [(PAGE_W - 5.2 * cm + dx * 1.15 * cm, PAGE_H - 1.6 * cm - dy * 1.15 * cm)
           for dy in range(3) for dx in range(4)]
    for k, (x, y) in enumerate(pts):
        if k % 4 < 3: canvas.line(x, y, pts[k + 1][0], pts[k + 1][1])
        if k + 4 < len(pts): canvas.line(x, y, pts[k + 4][0], pts[k + 4][1])
    for k, (x, y) in enumerate(pts):
        canvas.setFillColor(C(SAND) if k == 5 else C(LTEAL))
        canvas.circle(x, y, 0.13 * cm, stroke=0, fill=1)
    # text
    x = MARGIN
    canvas.setFillColor(C(SAND))
    canvas.setFont(F["sans_demi"], 8.5)
    canvas.drawString(x, PAGE_H - 1.75 * cm, "STRUTTURE DATI E ALGORITMI  ·  PROJECT PROPOSAL")
    canvas.setFillColor(colors.white)
    canvas.setFont(F["sans_bold"], 27)
    canvas.drawString(x, PAGE_H - 3.05 * cm, "Fast Tensor Network")
    canvas.drawString(x, PAGE_H - 4.1 * cm, "Contraction")
    canvas.setFillColor(C(STONE))
    canvas.setFont(F["sans"], 10.5)
    canvas.drawString(x, PAGE_H - 5.05 * cm, "Polynomial-time algorithms for a problem that is NP-hard to solve exactly")
    canvas.setFont(F["sans_med"], 9)
    canvas.setFillColor(C(SAND))
    canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 5.05 * cm, "Mattia Ballico")
    footer(canvas, doc)
    canvas.restoreState()


def later_pages(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(C(DARK))
    canvas.rect(0, PAGE_H - 0.35 * cm, PAGE_W, 0.35 * cm, stroke=0, fill=1)
    footer(canvas, doc)
    canvas.restoreState()


def footer(canvas, doc):
    y = 1.05 * cm
    canvas.setStrokeColor(C(SAND)); canvas.setLineWidth(0.6)
    canvas.line(MARGIN, y + 0.35 * cm, PAGE_W - MARGIN, y + 0.35 * cm)
    canvas.setFont(F["sans"], 7.5); canvas.setFillColor(C("#5A6A70"))
    canvas.drawString(MARGIN, y, "Fast Tensor Network Contraction  ·  SDeA project proposal")
    canvas.setFillColor(C(TEAL)); canvas.setFont(F["sans_demi"], 7.5)
    canvas.drawRightString(PAGE_W - MARGIN, y, f"{doc.page}")


# ---------------------------------------------------------------- content
def build():
    fig_path = HERE / "figure.png"
    figure(fig_path)

    story = [
        Spacer(1, BAND_H - MARGIN + 0.5 * cm),
        P("We are building a C++ engine that computes with <b>tensor networks</b> as fast as possible. "
          "Its core is a set of <b>fast algorithms that choose the order of the work</b>: the same "
          "computation can cost millions of times less, or fit in memory at all, depending on that order.",
          lead),
        stat_tiles([
            ("100×", "cost difference between two orders of the same product of three matrices"),
            ("NP-hard", "finding the best order exactly; so we design fast heuristics instead"),
            ("8.8 TB", "to store a 40-qubit state directly; a few kB as a tensor network when entanglement is low"),
        ]),

        *section("The idea", "What is a tensor network?"),
        P("A <b>tensor</b> is an array of numbers with any number of indices: a vector has one, a matrix "
          "two. A <b>tensor network</b> is a graph where every node is a tensor and every edge is an "
          "index shared by two tensors. <b>Contracting</b> the network means summing over all shared "
          "indices until one number, or one small tensor, is left."),
        P("Contraction happens one pair at a time, and the order is free. Panel (a) shows the smallest "
          "example: multiplying three matrices left-to-right or right-to-left gives the same result, "
          "with 100 times more work one way. In large networks the gap reaches many orders of magnitude."),
        Image(str(fig_path), width=TEXT_W, height=TEXT_W * 2.9 / 9.4),
        P("Figure 1. (a) A chain of three matrices; numbers on edges are index sizes. "
          "(b) The 2D Ising model, one of our test problems: one tensor per lattice site.", caption),

        *section("Motivation", "Why does it matter?"),
        *bullets(
            "<b>It is how physicists and quantum engineers compute.</b> Tensor networks describe quantum "
            "many-body systems, give the partition functions of statistical mechanics, and simulate quantum "
            "circuits on ordinary computers. They are also used in machine learning and data compression.",
            "<b>It beats brute force when the structure is simple.</b> Storing the state of 40 qubits directly "
            "takes 2<super>40</super> numbers, about 8.8 TB. When the qubits are only weakly entangled "
            "(correlated in the quantum sense), a tensor network stores the same state in kilobytes.",
            "<b>Every application hits the same bottleneck.</b> All of them end with a contraction, and its "
            "cost depends on the order. Finding the best order is NP-hard, so good fast heuristics decide "
            "whether a problem takes seconds, days, or does not fit in memory at all.",
        ),
        KeepTogether([
            *section("The plan", "What we will build"),
            *bullets(
                "<b>A planner.</b> Several polynomial-time algorithms that choose the contraction order by "
                "looking only at the graph, never at the numbers. No exponential-time algorithm is allowed.",
                "<b>An executor.</b> Cache-friendly tensor transposes and matrix multiplication (BLAS where "
                "it helps), a memory pool, and <i>slicing</i>: splitting a contraction that is too large for "
                "memory into smaller ones.",
                "<b>Engineering for speed.</b> Three builds of the same code (checked, profiled, fast), "
                "profiling reports that point at the bottlenecks automatically, and a memory budget so the same "
                "program runs on an 8 GB laptop or a large server, with GPUs as an option.",
            ),
        ]),
        KeepTogether([
            *section("Validation", "The simulations"),
            P("Each simulation has an <b>exact answer</b>, so every result is checked, and a size we can grow "
              "until the machine runs out of time or memory.", intro),
            data_table([
                ["Simulation", "Network", "Checked against", "What it shows"],
                ["1D Ising chain", "chain (easy)", "closed-form transfer-matrix solution",
                 "a naive order explodes; a good order is linear in the length"],
                ["2D Ising model", "grid (hard)", "Kaufman's exact formula for finite lattices",
                 "cost grows exponentially with the width: how far each algorithm and machine can go"],
                ["Grover search", "quantum circuit", "exact formula for the success probability",
                 "with little entanglement, tensor networks beat the 2<super>n</super> state vector "
                 "by orders of magnitude"],
            ], [3.0 * cm, 2.5 * cm, 4.6 * cm, TEXT_W - 10.1 * cm]),
        ]),

        *section("Outcome", "What the project will deliver"),
        *bullets(
            "A comparison of the planning algorithms: quality of the order (work and peak memory) and the "
            "time needed to find it, as networks grow.",
            "Profiles showing where the time goes and what limits each part: memory speed or arithmetic speed.",
            "For each simulation, the largest instance that fits on a laptop, the algorithm that reaches it, "
            "and the check against the exact answer.",
        ),
            *section("Course connection", "How it connects to the course"),
            P("The project draws on most of the programme. Its central problem, choosing the contraction "
              "order, is an optimisation problem attacked with exactly the design techniques of the course.", intro),
            data_table([
                ["Lecture", "Course topic", "Where it appears in the project"],
                ["13–14", "Tensors, reshaping, contraction, graphical notation, MPS, entanglement",
                 "The objects the engine works on; entanglement explains when tensor networks win"],
                ["4", "Matrix product, Strassen, sparse storage",
                 "Each pairwise contraction becomes a matrix product; memory layout decides the speed"],
                ["5", "Dynamic programming",
                 "Exact best order for chains (the matrix-chain problem), used to judge the heuristics"],
                ["3–5", "Divide et impera, Master theorem",
                 "Recursive graph-bisection planner and its cost analysis"],
                ["6, 8", "Abstract data types, priority queue, heap",
                 "Greedy planner: candidate contractions kept in a heap with lazy deletion"],
                ["8–10", "Graphs, adjacency lists, trees, BFS and DFS",
                 "The network is a graph; the plan is a binary contraction tree"],
                ["10–11", "Greedy algorithms, matroids, Rado's theorem",
                 "Greedy ordering, and why greedy is not guaranteed optimal here, unlike on matroids"],
                ["15", "Complexity classes P, NP, BQP",
                 "Optimal ordering is NP-hard, which justifies heuristics; simulating quantum circuits classically"],
                ["20", "Heuristic algorithms and their guarantees",
                 "Every planner is a heuristic: quality measured against the optimum on small cases"],
                ["18–19", "Parallel computing, GPUs, Amdahl's law, race conditions",
                 "Multithreaded backend, independent slices in parallel, optional GPU backend"],
                ["2–3", "Cost analysis and scaling with instance size",
                 "Every algorithm is benchmarked against its predicted complexity"],
            ], [1.5 * cm, 6.0 * cm, TEXT_W - 7.5 * cm]),

        Spacer(1, 6),
        callout("<b>In short:</b> tensor networks turn hard simulations into graph problems, and the "
                "project is about solving those graph problems fast, with the data structures and "
                "algorithm design techniques of this course."),
    ]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=MARGIN, bottomMargin=1.9 * cm,
                            title="Fast Tensor Network Contraction: project proposal",
                            author="Mattia Ballico", subject="SDeA course project")
    doc.build(story, onFirstPage=first_page, onLaterPages=later_pages)
    fig_path.unlink(missing_ok=True)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
