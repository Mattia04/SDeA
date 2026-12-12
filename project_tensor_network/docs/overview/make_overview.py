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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "dev" / "style"))
import tn_style as S  # noqa: E402  (palette, fonts, styles, building blocks)
from tn_style import (BAND_H, COPPER, DARK, LTEAL, MARGIN, PAGE_H, PAGE_W, SAND, STONE, TEAL,  # noqa: E402
                      TEXT_W, P, bullets, callout, caption, data_table, intro, lead, section, stat_tiles)
from reportlab.lib.units import cm  # noqa: E402
from reportlab.platypus import Image, KeepTogether, SimpleDocTemplate, Spacer  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "project_overview.pdf"


# ---------------------------------------------------------------- figure
def figure(path: Path) -> None:
    plt = S.use_chart_style()
    plt.rcParams["axes.grid"] = False
    plt.rcParams["savefig.bbox"] = "standard"  # keep the 9.4 x 2.9 aspect the layout assumes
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
FOOTER = "Fast Tensor Network Contraction  ·  SDeA project proposal"


def first_page(canvas, doc):
    S.draw_header_band(canvas, "Strutture Dati e Algoritmi  ·  Project proposal",
                       ["Fast Tensor Network", "Contraction"],
                       "Polynomial-time algorithms for a problem that is NP-hard to solve exactly", "Mattia Ballico")
    S.draw_footer(canvas, doc, FOOTER)


def later_pages(canvas, doc):
    S.draw_top_strip(canvas)
    S.draw_footer(canvas, doc, FOOTER)


# ---------------------------------------------------------------- content
def build():
    fig_path = HERE / "figure.png"
    figure(fig_path)

    story = [
        S.band_spacer(),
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

    doc = SimpleDocTemplate(str(OUT), pagesize=(PAGE_W, PAGE_H), leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=MARGIN, bottomMargin=1.9 * cm,
                            title="Fast Tensor Network Contraction: project proposal",
                            author="Mattia Ballico", subject="SDeA course project")
    doc.build(story, onFirstPage=first_page, onLaterPages=later_pages)
    fig_path.unlink(missing_ok=True)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
