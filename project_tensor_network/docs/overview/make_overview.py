"""Build the project overview PDF for an external reader.

Usage, from project_tensor_network/::

    uv run python docs/overview/make_overview.py docs/project_overview.pdf

Writing choices: lead with the point, one idea per paragraph, define each technical term where it
first appears, active voice, no Latin abbreviations. Visual choices live in dev/style/tn_style.py.
"""

import sys
from pathlib import Path

from reportlab.lib.units import cm
from reportlab.platypus import Flowable, Image, KeepTogether, SimpleDocTemplate, Spacer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "dev" / "style"))
import tn_style as style  # noqa: E402  (found through the path above)

FIGURE_SIZE = (9.4, 2.9)  # inches; the PDF keeps this aspect ratio
FOOTER = "Fast Tensor Network Contraction  ·  SDeA project proposal"


# ---------------------------------------------------------------- figure


def _circle(center: tuple[float, float], radius: float, fill: str):
    """Return a filled circle patch drawn above the edges."""
    from matplotlib.patches import Circle

    return Circle(center, radius, color=fill, zorder=3)


def _rectangle(corner: tuple[float, float], width: float, height: float, fill: str):
    """Return a filled rectangle patch."""
    from matplotlib.patches import Rectangle

    return Rectangle(corner, width, height, color=fill)


def _draw_matrix_chain(axes) -> None:
    """Panel (a): A·B·C as a tensor network, and the cost of the two contraction orders."""
    for x_start, x_end in [(-0.9, -0.3), (0.3, 1.2), (1.8, 2.7), (3.3, 3.9)]:
        axes.plot([x_start, x_end], [0, 0], color=style.DARK, lw=1.6, solid_capstyle="round")
    for x, name in [(0, "A"), (1.5, "B"), (3, "C")]:
        axes.add_patch(_circle((x, 0), 0.3, style.TEAL))
        axes.text(
            x,
            -0.01,
            name,
            color="white",
            ha="center",
            va="center",
            fontsize=13,
            weight="bold",
            zorder=4,
        )
    for x, dimension in [(-0.6, "10"), (0.75, "1000"), (2.25, "10"), (3.6, "1000")]:
        axes.text(x, 0.11, dimension, ha="center", fontsize=8.5, color=style.DARK)

    # Cost bars: 0.2 million multiplications for (AB)C, 20 million for A(BC).
    full_width = 3.9
    for y, order, millions, bar_color in [
        (-0.72, "(AB)C", 0.2, style.LIGHT_TEAL),
        (-1.12, "A(BC)", 20.0, style.COPPER),
    ]:
        axes.text(-0.95, y, order, fontsize=10, color=style.DARK, weight="bold", va="center")
        bar_width = max(millions / 20.0 * full_width, 0.06)
        axes.add_patch(_rectangle((0.0, y - 0.13), bar_width, 0.26, bar_color))
    axes.text(
        0.15, -0.72, "  0.2 million multiplications", fontsize=8.8, color=style.DARK, va="center"
    )
    axes.text(
        0.12,
        -1.12,
        "20 million multiplications",
        fontsize=8.8,
        color="white",
        va="center",
        weight="bold",
    )

    axes.set_xlim(-1.1, 4.1)
    axes.set_ylim(-1.4, 0.6)
    axes.set_aspect("equal")
    axes.axis("off")
    axes.set_title("(a) Same product, 100× different cost", fontsize=9.5, color=style.DARK)


def _draw_ising_grid(axes, size: int = 4) -> None:
    """Panel (b): the 2D Ising model as a grid of tensors."""
    for i in range(size):
        for j in range(size):
            if i + 1 < size:
                axes.plot([i, i + 1], [j, j], color=style.DARK, lw=1.3, zorder=1)
            if j + 1 < size:
                axes.plot([i, i], [j, j + 1], color=style.DARK, lw=1.3, zorder=1)
            node_color = style.TEAL if (i + j) % 2 else style.LIGHT_TEAL
            axes.add_patch(_circle((i, j), 0.16, node_color))
    axes.set_xlim(-0.4, size - 0.6)
    axes.set_ylim(-0.4, size - 0.6)
    axes.set_aspect("equal")
    axes.axis("off")
    axes.set_title("(b) 2D Ising model as a network", fontsize=9.5, color=style.DARK)


def draw_figure(path: Path) -> None:
    """Draw Figure 1 (matrix chain and Ising grid) to `path`."""
    plt = style.use_chart_style()
    plt.rcParams["axes.grid"] = False
    plt.rcParams["savefig.bbox"] = "standard"  # keep FIGURE_SIZE's aspect ratio exactly
    figure, (left, right) = plt.subplots(
        1, 2, figsize=FIGURE_SIZE, gridspec_kw={"width_ratios": [1.45, 1]}
    )
    _draw_matrix_chain(left)
    _draw_ising_grid(right)
    figure.tight_layout(w_pad=2.5)
    figure.savefig(path)
    plt.close(figure)


# ---------------------------------------------------------------- document sections


def _opening() -> list[Flowable]:
    lead = (
        "We are building a C++ engine that computes with <b>tensor networks</b> as fast as "
        "possible. Its core is a set of <b>fast algorithms that choose the order of the work</b>: "
        "the same computation can cost millions of times less, or fit in memory at all, depending "
        "on that order."
    )
    tiles = [
        ("100×", "cost difference between two orders of the same product of three matrices"),
        ("NP-hard", "finding the best order exactly; so we design fast heuristics instead"),
        (
            "8.8 TB",
            "to store a 40-qubit state directly; a few kB as a tensor network when entanglement "
            "is low",
        ),
    ]
    return [style.header_spacer(), style.paragraph(lead, style.TEXT.lead), style.stat_tiles(tiles)]


def _the_idea(figure_path: Path) -> list[Flowable]:
    width, height = FIGURE_SIZE
    return [
        *style.section("The idea", "What is a tensor network?"),
        style.paragraph(
            "A <b>tensor</b> is an array of numbers with any number of indices: a vector has one, "
            "a matrix two. A <b>tensor network</b> is a graph where every node is a tensor and "
            "every edge is an index shared by two tensors. <b>Contracting</b> the network means "
            "summing over all shared indices until one number, or one small tensor, is left."
        ),
        style.paragraph(
            "Contraction happens one pair at a time, and the order is free. Panel (a) shows the "
            "smallest example: multiplying three matrices left-to-right or right-to-left gives "
            "the same result, with 100 times more work one way. In large networks the gap reaches "
            "many orders of magnitude."
        ),
        Image(str(figure_path), width=style.TEXT_WIDTH, height=style.TEXT_WIDTH * height / width),
        style.paragraph(
            "Figure 1. (a) A chain of three matrices; numbers on edges are index sizes. "
            "(b) The 2D Ising model, one of our test problems: one tensor per lattice site.",
            style.TEXT.caption,
        ),
    ]


def _motivation() -> list[Flowable]:
    return [
        *style.section("Motivation", "Why does it matter?"),
        *style.bullets(
            "<b>It is how physicists and quantum engineers compute.</b> Tensor networks describe "
            "quantum many-body systems, give the partition functions of statistical mechanics, "
            "and simulate quantum circuits on ordinary computers. They are also used in machine "
            "learning and data compression.",
            "<b>It beats brute force when the structure is simple.</b> Storing the state of 40 "
            "qubits directly takes 2<super>40</super> numbers, about 8.8 TB. When the qubits are "
            "only weakly entangled (correlated in the quantum sense), a tensor network stores the "
            "same state in kilobytes.",
            "<b>Every application hits the same bottleneck.</b> All of them end with a "
            "contraction, and its cost depends on the order. Finding the best order is NP-hard, "
            "so good fast heuristics decide whether a problem takes seconds, days, or does not "
            "fit in memory at all.",
        ),
    ]


def _the_plan() -> Flowable:
    return KeepTogether(
        [
            *style.section("The plan", "What we will build"),
            *style.bullets(
                "<b>A planner.</b> Several polynomial-time algorithms that choose the contraction "
                "order by looking only at the graph, never at the numbers. No exponential-time "
                "algorithm is allowed.",
                "<b>An executor.</b> Cache-friendly tensor transposes and matrix multiplication "
                "(BLAS where it helps), a memory pool, and <i>slicing</i>: splitting a "
                "contraction that is too large for memory into smaller ones.",
                "<b>Engineering for speed.</b> Three builds of the same code (checked, profiled, "
                "fast), profiling reports that point at the bottlenecks automatically, and a "
                "memory budget so the same program runs on an 8 GB laptop or a large server, with "
                "GPUs as an option.",
            ),
        ]
    )


def _simulations() -> Flowable:
    rows = [
        ["Simulation", "Network", "Checked against", "What it shows"],
        [
            "1D Ising chain",
            "chain (easy)",
            "closed-form transfer-matrix solution",
            "a naive order explodes; a good order is linear in the length",
        ],
        [
            "2D Ising model",
            "grid (hard)",
            "Kaufman's exact formula for finite lattices",
            "cost grows exponentially with the width: how far each algorithm and machine can go",
        ],
        [
            "Grover search",
            "quantum circuit",
            "exact formula for the success probability",
            "with little entanglement, tensor networks beat the 2<super>n</super> state vector by "
            "orders of magnitude",
        ],
    ]
    widths = [3.0 * cm, 2.5 * cm, 4.6 * cm, style.TEXT_WIDTH - 10.1 * cm]
    return KeepTogether(
        [
            *style.section("Validation", "The simulations"),
            style.paragraph(
                "Each simulation has an <b>exact answer</b>, so every result is checked, and a "
                "size we can grow until the machine runs out of time or memory.",
                style.TEXT.intro,
            ),
            style.data_table(rows, widths),
        ]
    )


def _outcome() -> list[Flowable]:
    return [
        *style.section("Outcome", "What the project will deliver"),
        *style.bullets(
            "A comparison of the planning algorithms: quality of the order (work and peak memory) "
            "and the time needed to find it, as networks grow.",
            "Profiles showing where the time goes and what limits each part: memory speed or "
            "arithmetic speed.",
            "For each simulation, the largest instance that fits on a laptop, the algorithm that "
            "reaches it, and the check against the exact answer.",
        ),
    ]


# (lecture, course topic, where it appears in the project)
COURSE_CONNECTIONS = [
    (
        "13–14",
        "Tensors, reshaping, contraction, graphical notation, MPS, entanglement",
        "The objects the engine works on; entanglement explains when tensor networks win",
    ),
    (
        "4",
        "Matrix product, Strassen, sparse storage",
        "Each pairwise contraction becomes a matrix product; memory layout decides the speed",
    ),
    (
        "5",
        "Dynamic programming",
        "Exact best order for chains (the matrix-chain problem), used to judge the heuristics",
    ),
    (
        "3–5",
        "Divide et impera, Master theorem",
        "Recursive graph-bisection planner and its cost analysis",
    ),
    (
        "6, 8",
        "Abstract data types, priority queue, heap",
        "Greedy planner: candidate contractions kept in a heap with lazy deletion",
    ),
    (
        "8–10",
        "Graphs, adjacency lists, trees, BFS and DFS",
        "The network is a graph; the plan is a binary contraction tree",
    ),
    (
        "10–11",
        "Greedy algorithms, matroids, Rado's theorem",
        "Greedy ordering, and why greedy is not guaranteed optimal here, unlike on matroids",
    ),
    (
        "15",
        "Complexity classes P, NP, BQP",
        "Optimal ordering is NP-hard, which justifies heuristics; simulating quantum circuits "
        "classically",
    ),
    (
        "20",
        "Heuristic algorithms and their guarantees",
        "Every planner is a heuristic: quality measured against the optimum on small cases",
    ),
    (
        "18–19",
        "Parallel computing, GPUs, Amdahl's law, race conditions",
        "Multithreaded backend, independent slices in parallel, optional GPU backend",
    ),
    (
        "2–3",
        "Cost analysis and scaling with instance size",
        "Every algorithm is benchmarked against its predicted complexity",
    ),
]


def _course_connection() -> list[Flowable]:
    rows = [["Lecture", "Course topic", "Where it appears in the project"]]
    rows += [list(connection) for connection in COURSE_CONNECTIONS]
    widths = [1.5 * cm, 6.0 * cm, style.TEXT_WIDTH - 7.5 * cm]
    return [
        *style.section("Course connection", "How it connects to the course"),
        style.paragraph(
            "The project draws on most of the programme. Its central problem, choosing the "
            "contraction order, is an optimisation problem attacked with exactly the design "
            "techniques of the course.",
            style.TEXT.intro,
        ),
        style.data_table(rows, widths),
        Spacer(1, 6),
        style.callout(
            "<b>In short:</b> tensor networks turn hard simulations into graph problems, and the "
            "project is about solving those graph problems fast, with the data structures and "
            "algorithm design techniques of this course."
        ),
    ]


# ---------------------------------------------------------------- document


def _first_page(canvas, document) -> None:
    style.draw_header(
        canvas,
        label="Strutture Dati e Algoritmi  ·  Project proposal",
        title_lines=["Fast Tensor Network", "Contraction"],
        subtitle="Polynomial-time algorithms for a problem that is NP-hard to solve exactly",
        right_text="Mattia Ballico",
    )
    style.draw_footer(canvas, document, FOOTER)


def _later_pages(canvas, document) -> None:
    style.draw_top_strip(canvas)
    style.draw_footer(canvas, document, FOOTER)


def build(output: Path) -> None:
    """Write the overview PDF to `output`."""
    figure_path = HERE / "figure.png"
    draw_figure(figure_path)

    story = [
        *_opening(),
        *_the_idea(figure_path),
        *_motivation(),
        _the_plan(),
        _simulations(),
        *_outcome(),
        *_course_connection(),
    ]
    document = SimpleDocTemplate(
        str(output),
        pagesize=(style.PAGE_WIDTH, style.PAGE_HEIGHT),
        leftMargin=style.MARGIN,
        rightMargin=style.MARGIN,
        topMargin=style.MARGIN,
        bottomMargin=1.9 * cm,
        title="Fast Tensor Network Contraction: project proposal",
        author="Mattia Ballico",
        subject="SDeA course project",
    )
    document.build(story, onFirstPage=_first_page, onLaterPages=_later_pages)
    figure_path.unlink(missing_ok=True)
    print(f"wrote {output}")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "project_overview.pdf")
