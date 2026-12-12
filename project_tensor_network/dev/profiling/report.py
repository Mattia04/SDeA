#!/usr/bin/env python3
"""Turn a profile run into charts, written feedback and a styled PDF (docs/design.md §5).

Usage, from project_tensor_network/::

    uv run python dev/profiling/report.py <dir>

Reads <dir>/profile.csv (written by `tn_sim --profile-out <dir>` in the profile build) and
writes <dir>/report/:

- report.pdf: the report, in the project's visual style (dev/style/tn_style.py)
- report.md: the same findings and hotspots as plain text
- time_breakdown.png: self time per scope, hotspots highlighted
- call_structure.png: each scope's total time split into its own work and nested scopes
- per_call.png: time per call with its spread, and the timer-overhead zone

Shares use *self* time (total time minus time in directly nested scopes), so they add up to
100 % and nested scopes are never counted twice. Feedback comes from the rules in `feedback()`;
their thresholds are all in THRESHOLDS.
"""

import csv
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "style"))
try:
    import tn_style as style  # noqa: E402  (found through the path above)
except ImportError as error:
    sys.exit(f"report.py: {error.name} is not installed (run `uv sync` in project_tensor_network)")

# Tunable feedback thresholds, all in one place.
THRESHOLDS = {
    # Hotspots: the smallest set of scopes, ranked by self time, that reaches this share.
    "hotspot_cumulative_share": 0.80,
    # A single scope above this share is the biggest lever.
    "dominant_share": 0.50,
    # Transposes above this share: avoid them or reuse the output index order.
    "permute_share": 0.20,
    # Allocation above this share: the memory pool is not reusing buffers.
    "alloc_share": 0.05,
    # Scopes shorter than this per call, with many calls, are distorted by the ~1 µs timer cost.
    "fine_grained_mean_s": 50e-6,
    "fine_grained_min_calls": 1000,
    # Standard deviation / mean above this, with enough calls, means very uneven calls.
    "variability_cv": 1.0,
    "variability_min_calls": 10,
}

COLUMNS = ["scope", "parents", "count", "total_s", "self_s", "mean_s", "stddev_s"]


class ReportError(Exception):
    """A problem with the input, reported in one line instead of a traceback."""


@dataclass(frozen=True)
class Finding:
    """One piece of automatic feedback about a scope."""

    rule: str  # rule identifier, such as "permute_share"
    scope: str  # the scope the finding is about
    severity: str  # "warning" (worth acting on) or "info"
    title: str  # one line
    message: str  # what was measured and what to try


# ---------------------------------------------------------------- reading and ranking


def load_profile(path: Path) -> list[dict]:
    """Read profile.csv and convert its numeric fields.

    Raises:
        ReportError: the file is missing, has the wrong header, a bad value or no rows.
    """
    path = Path(path)
    if not path.is_file():
        raise ReportError(
            f"{path} not found (run tn_sim --profile-out <dir> in the profile build)"
        )

    rows = []
    with open(path, newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != COLUMNS:
            raise ReportError(f"{path}: unexpected header {reader.fieldnames}, expected {COLUMNS}")
        for line_number, raw in enumerate(reader, start=2):
            try:
                rows.append(
                    {
                        "scope": raw["scope"],
                        "parents": raw["parents"],
                        "count": int(raw["count"]),
                        "total_s": float(raw["total_s"]),
                        "self_s": float(raw["self_s"]),
                        "mean_s": float(raw["mean_s"]),
                        "stddev_s": float(raw["stddev_s"]),
                    }
                )
            except (TypeError, ValueError) as error:
                raise ReportError(f"{path}:{line_number}: bad value ({error})") from None

    if not rows:
        raise ReportError(f"{path} has no timed scopes")
    return rows


def self_shares(rows: list[dict]) -> list[tuple[str, float]]:
    """Return (scope, share of the total self time), largest first. The shares sum to 1."""
    total = sum(max(row["self_s"], 0.0) for row in rows)
    if total <= 0.0:
        raise ReportError("all scopes have zero self time; nothing to report")
    shares = [(row["scope"], max(row["self_s"], 0.0) / total) for row in rows]
    return sorted(shares, key=lambda item: (-item[1], item[0]))


def hotspots(rows: list[dict], cumulative: float) -> list[str]:
    """Return the scopes that together reach `cumulative` of the time, largest first.

    Scopes tied with the last one (equal self time) are included too, so the result never
    depends on alphabetical order.
    """
    result = []
    reached = 0.0
    last_share = None
    for name, share in self_shares(rows):
        tied_with_last = last_share is not None and abs(share - last_share) <= 1e-12
        if reached >= cumulative - 1e-12 and not tied_with_last:
            break
        result.append(name)
        reached += share
        last_share = share
    return result


def percent(fraction: float) -> str:
    """Return a fraction as a percentage with one decimal, such as "24.2 %"."""
    return f"{100 * fraction:.1f} %"


# ---------------------------------------------------------------- feedback rules


def feedback(rows: list[dict]) -> list[Finding]:
    """Return the findings of every rule, warnings first, each with the numbers behind it."""
    shares = dict(self_shares(rows))
    findings = _dominant_scope(rows)
    for row in rows:
        findings += _transposes(row, shares[row["scope"]])
        findings += _allocation(row, shares[row["scope"]])
        findings += _fine_grained(row)
        findings += _uneven_calls(row)

    severity_order = {"warning": 0, "info": 1}
    return sorted(
        findings,
        key=lambda finding: (
            severity_order[finding.severity],
            -shares.get(finding.scope, 0.0),
            finding.rule,
        ),
    )


def _dominant_scope(rows: list[dict]) -> list[Finding]:
    name, share = self_shares(rows)[0]
    if share <= THRESHOLDS["dominant_share"]:
        return []
    message = (
        f"Making {name} twice as fast would cut the whole run by {percent(share / 2)}, "
        "more than removing every scope outside the hotspots."
    )
    return [Finding("dominant", name, "info", f"{name} is the biggest lever", message)]


def _transposes(row: dict, share: float) -> list[Finding]:
    threshold = THRESHOLDS["permute_share"]
    if row["scope"] != "permute" or share <= threshold:
        return []
    message = (
        f"permute is {percent(share)} of the time (threshold {percent(threshold)}). "
        "Transposes only move data: keep each result in the index order the next contraction "
        "needs, and skip permutes that are the identity."
    )
    return [
        Finding("permute_share", "permute", "warning", "Transposes take a large share", message)
    ]


def _allocation(row: dict, share: float) -> list[Finding]:
    threshold = THRESHOLDS["alloc_share"]
    if row["scope"] != "alloc" or share <= threshold:
        return []
    message = (
        f"alloc is {percent(share)} of the time (threshold {percent(threshold)}). "
        "The memory pool should reuse freed buffers of the same size class."
    )
    return [Finding("alloc_share", "alloc", "warning", "Memory allocation is visible", message)]


def _fine_grained(row: dict) -> list[Finding]:
    many_calls = row["count"] >= THRESHOLDS["fine_grained_min_calls"]
    if not many_calls or row["mean_s"] >= THRESHOLDS["fine_grained_mean_s"]:
        return []
    name = row["scope"]
    message = (
        f"{row['count']:,} calls of {style.format_seconds(row['mean_s'])} on average. Each timed "
        "scope costs about 1 µs, so this measurement is distorted. Time the caller instead and "
        "remove this scope."
    )
    return [Finding("fine_grained", name, "warning", f"{name} is timed too finely", message)]


def _uneven_calls(row: dict) -> list[Finding]:
    if row["count"] < THRESHOLDS["variability_min_calls"] or row["mean_s"] <= 0:
        return []
    variation = row["stddev_s"] / row["mean_s"]
    if variation <= THRESHOLDS["variability_cv"]:
        return []
    name = row["scope"]
    message = (
        f"The standard deviation is {variation:.1f}× the mean over {row['count']:,} calls: "
        "a few large calls probably dominate. Look at the biggest tensors first."
    )
    return [Finding("variability", name, "info", f"{name} calls are very uneven", message)]


# ---------------------------------------------------------------- charts


def plot_time_breakdown(rows: list[dict], output: Path) -> None:
    """Draw a bar chart of self time per scope, largest first, hotspots in teal."""
    plt = style.use_chart_style()
    shares = self_shares(rows)
    hot = set(hotspots(rows, THRESHOLDS["hotspot_cumulative_share"]))
    seconds = {row["scope"]: row["self_s"] for row in rows}
    names = [name for name, _ in shares]

    figure, axes = plt.subplots(figsize=(8.6, 0.27 * len(names) + 0.8))
    bar_colors = [style.TEAL if name in hot else style.STONE for name in names]
    axes.barh(names, [seconds[name] for name in names], color=bar_colors, height=0.66)
    axes.invert_yaxis()
    for position, (name, share) in enumerate(shares):
        label = f"  {percent(share)}  ·  {style.format_seconds(seconds[name])}"
        axes.text(seconds[name], position, label, va="center", fontsize=8, color=style.DARK)

    axes.set_xlabel("self time [s]")
    axes.margins(x=0.28)
    axes.grid(axis="y", visible=False)
    figure.savefig(output)
    plt.close(figure)


def plot_call_structure(rows: list[dict], output: Path) -> None:
    """Draw stacked bars: each scope's own work (teal) and its time in nested scopes (sand)."""
    plt = style.use_chart_style()
    ranked = sorted(rows, key=lambda row: -row["total_s"])
    names = [row["scope"] for row in ranked]
    own_work = [max(row["self_s"], 0.0) for row in ranked]
    nested = [max(row["total_s"] - row["self_s"], 0.0) for row in ranked]

    figure, axes = plt.subplots(figsize=(8.6, 0.27 * len(names) + 0.8))
    axes.barh(names, own_work, color=style.TEAL, height=0.66, label="own work (self time)")
    axes.barh(
        names, nested, left=own_work, color=style.SAND, height=0.66, label="inside nested scopes"
    )
    axes.invert_yaxis()
    for position, row in enumerate(ranked):
        called_from = "  in " + row["parents"].replace("|", ", ")
        axes.text(
            row["total_s"], position, called_from, va="center", fontsize=7.5, color=style.MUTED
        )

    axes.set_xlabel("total time [s]")
    axes.legend(loc="lower right", frameon=False, fontsize=8)
    axes.margins(x=0.3)
    axes.grid(axis="y", visible=False)
    figure.savefig(output)
    plt.close(figure)


def plot_per_call(rows: list[dict], output: Path) -> None:
    """Draw the mean time per call (dot) and ± one standard deviation (bar), log scale.

    Scopes in the timer-overhead zone are drawn in copper.
    """
    plt = style.use_chart_style()
    ranked = [row for row in sorted(rows, key=lambda row: -row["mean_s"]) if row["mean_s"] > 0]
    names = [row["scope"] for row in ranked]
    overhead_limit = THRESHOLDS["fine_grained_mean_s"]
    x_min = min(min(row["mean_s"] for row in ranked), overhead_limit) / 5
    x_max = max(row["mean_s"] + row["stddev_s"] for row in ranked) * 30

    figure, axes = plt.subplots(figsize=(8.6, 0.27 * len(names) + 0.9))
    axes.set_xscale("log")
    axes.axvspan(x_min, overhead_limit, color=style.COPPER, alpha=0.10, lw=0)
    axes.text(
        overhead_limit,
        -0.55,
        "timer overhead zone  ",
        ha="right",
        va="bottom",
        fontsize=7.5,
        color=style.COPPER,
    )
    for position, row in enumerate(ranked):
        mean = row["mean_s"]
        spread = row["stddev_s"]
        in_overhead_zone = mean < overhead_limit
        if spread > 0:
            axes.plot(
                [max(mean - spread, mean / 10), mean + spread],
                [position, position],
                color=style.COPPER if in_overhead_zone else style.LIGHT_TEAL,
                alpha=0.45 if in_overhead_zone else 0.55,
                lw=3,
                solid_capstyle="round",
            )
        dot_color = style.COPPER if in_overhead_zone else style.TEAL
        axes.plot([mean], [position], "o", ms=6.5, color=dot_color)
        calls = f"{row['count']:,} call" + ("s" if row["count"] != 1 else "")
        axes.text(
            x_max / 1.15, position, calls, va="center", ha="right", fontsize=7.5, color=style.MUTED
        )

    axes.set_yticks(range(len(names)), names)
    axes.set_ylim(len(names) - 0.5, -0.9)
    axes.set_xlim(x_min, x_max)
    axes.set_xlabel("time per call [s], log scale  (dot: mean, bar: ± one standard deviation)")
    axes.grid(axis="y", visible=False)
    figure.savefig(output)
    plt.close(figure)


# ---------------------------------------------------------------- written outputs


def summary_sentence(rows: list[dict]) -> str:
    """Return the report's opening sentence: which scopes take most of the time."""
    top = hotspots(rows, THRESHOLDS["hotspot_cumulative_share"])
    shares = dict(self_shares(rows))
    covered = sum(shares[name] for name in top)
    names = [f"<b>{name}</b>" for name in top]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return (
        f"{percent(covered)} of the time is spent in {listed}. Optimise those first: "
        f"everything else together is {percent(1 - covered)} of the run."
    )


def write_markdown(rows: list[dict], findings: list[Finding], output: Path) -> None:
    """Write the hotspots and findings as Markdown."""
    by_name = {row["scope"]: row for row in rows}
    shares = dict(self_shares(rows))
    total = sum(max(row["self_s"], 0.0) for row in rows)
    target = THRESHOLDS["hotspot_cumulative_share"]
    top = hotspots(rows, target)

    lines = [
        "# Profiling report",
        "",
        f"- Total time: {total:.6g} s (sum of self times)",
        f"- Scopes: {len(rows)}",
        "",
        "![Time breakdown](time_breakdown.png)",
        "",
        f"## Hotspots ({100 * target:.0f} % of the time)",
        "",
        "| Rank | Scope | Self time [s] | Share | Calls | Mean [s] |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for rank, name in enumerate(top, start=1):
        row = by_name[name]
        lines.append(
            f"| {rank} | `{name}` | {row['self_s']:.6g} | {percent(shares[name])} | "
            f"{row['count']} | {row['mean_s']:.3g} |"
        )
    rest = 1 - sum(shares[name] for name in top)
    lines += ["", f"Optimise the top of this list first: the rest is {percent(rest)} of the time."]

    lines += ["", "## Findings", ""]
    if findings:
        for finding in findings:
            lines.append(
                f"- **{finding.severity}: {finding.title}** ({finding.scope}): {finding.message}"
            )
    else:
        lines.append("- No findings.")
    output.write_text("\n".join(lines) + "\n")


def _chart_with_caption(path: Path, caption: str) -> list:
    """Return a full-width image and its caption."""
    from PIL import Image as PillowImage
    from reportlab.platypus import Image

    with PillowImage.open(path) as image:
        width, height = image.size
    scaled_height = style.TEXT_WIDTH * height / width
    return [
        Image(str(path), width=style.TEXT_WIDTH, height=scaled_height),
        style.paragraph(caption, style.TEXT.caption),
    ]


def _figure_section(label: str, title: str, path: Path, caption: str):
    """Return a section heading and its chart, kept on the same page."""
    from reportlab.platypus import KeepTogether

    return KeepTogether([*style.section(label, title), *_chart_with_caption(path, caption)])


def _feedback_callouts(findings: list[Finding]) -> list:
    """Return one callout per finding: copper for warnings, teal for notes."""
    from reportlab.platypus import Spacer

    if not findings:
        return [style.paragraph("No automatic check fired: no scope crosses a threshold.")]

    callouts = []
    for finding in findings:
        is_warning = finding.severity == "warning"
        accent = style.COPPER if is_warning else style.TEAL
        tag = "WARNING" if is_warning else "NOTE"
        text = (
            f'<font name="{style.FONTS["sans_demi"]}" size="7.5" color="{accent}">{tag}</font>'
            f"<br/><b>{finding.title}.</b> {finding.message}"
        )
        callouts += [style.callout(text, accent=accent), Spacer(1, 5)]
    return callouts


def _all_scopes_table(rows: list[dict]):
    """Return the table of every scope, largest self time first."""
    from reportlab.lib.units import cm

    shares = dict(self_shares(rows))
    header = ["Scope", "Called from", "Calls", "Total", "Self", "Share", "Mean", "Std. dev."]
    body = []
    for row in sorted(rows, key=lambda row: -row["self_s"]):
        spread = style.format_seconds(row["stddev_s"]) if row["count"] > 1 else "–"
        body.append(
            [
                row["scope"],
                row["parents"].replace("|", ", "),
                f"{row['count']:,}",
                style.format_seconds(row["total_s"]),
                style.format_seconds(row["self_s"]),
                percent(shares[row["scope"]]),
                style.format_seconds(row["mean_s"]),
                spread,
            ]
        )
    widths = [2.6 * cm, 2.9 * cm, 1.7 * cm, 1.75 * cm, 1.75 * cm, 1.6 * cm, 1.75 * cm]
    widths.append(style.TEXT_WIDTH - sum(widths))
    return style.data_table([header, *body], widths, numeric_columns=(2, 3, 4, 5, 6, 7))


def write_pdf(rows: list[dict], findings: list[Finding], source: Path, output_dir: Path) -> None:
    """Write report.pdf from the rows, the findings and the charts already in output_dir."""
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate

    total = sum(max(row["self_s"], 0.0) for row in rows)
    calls = sum(row["count"] for row in rows)
    warnings = sum(finding.severity == "warning" for finding in findings)
    overhead_limit = style.format_seconds(THRESHOLDS["fine_grained_mean_s"])

    story = [
        style.header_spacer(),
        style.paragraph(summary_sentence(rows), style.TEXT.lead),
        style.stat_tiles(
            [
                (style.format_seconds(total), "total measured time (sum of self times)"),
                (f"{calls:,}", "timed calls"),
                (f"{warnings} / {len(findings)}", "warnings / findings from the automatic checks"),
            ]
        ),
        *style.section("Feedback", "What to look at"),
        *_feedback_callouts(findings),
        _figure_section(
            "Time",
            "Time breakdown",
            output_dir / "time_breakdown.png",
            "Self time per scope. Teal: the hotspots named in the summary; stone: the rest.",
        ),
        _figure_section(
            "Structure",
            "Own work and nested scopes",
            output_dir / "call_structure.png",
            "Total time per scope, split into the scope's own work (teal) and the time spent "
            "inside the scopes nested in it (sand). Grey text: where the scope was called from.",
        ),
        _figure_section(
            "Calls",
            "Time per call",
            output_dir / "per_call.png",
            "Mean time per call (dot) and its spread (bar). Copper zone: calls shorter than "
            f"{overhead_limit}, where the ~1 µs timer cost distorts results.",
        ),
        *style.section("Data", "All scopes"),
        _all_scopes_table(rows),
    ]

    run_name = source.resolve().name
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    footer = f"Profiling report  ·  {run_name}"

    def first_page(canvas, document):
        style.draw_header(
            canvas,
            label="Tensor network engine  ·  profiling report",
            title_lines=["Where the time goes"],
            subtitle=f"Run: {run_name}  ·  {len(rows)} timed scopes",
            right_text=generated,
        )
        style.draw_footer(canvas, document, footer)

    def later_pages(canvas, document):
        style.draw_top_strip(canvas)
        style.draw_footer(canvas, document, footer)

    document = SimpleDocTemplate(
        str(output_dir / "report.pdf"),
        pagesize=(style.PAGE_WIDTH, style.PAGE_HEIGHT),
        leftMargin=style.MARGIN,
        rightMargin=style.MARGIN,
        topMargin=style.MARGIN,
        bottomMargin=1.9 * cm,
        title=f"Profiling report: {run_name}",
        author="tensor network engine",
    )
    document.build(story, onFirstPage=first_page, onLaterPages=later_pages)


# ---------------------------------------------------------------- entry point


def main(argv: list[str]) -> int:
    """Generate the report for the directory in argv[1] and return the exit code."""
    if len(argv) != 2:
        print("usage: report.py <dir containing profile.csv>", file=sys.stderr)
        return 2
    directory = Path(argv[1])
    output_dir = directory / "report"
    try:
        rows = load_profile(directory / "profile.csv")
        output_dir.mkdir(exist_ok=True)
        findings = feedback(rows)
        plot_time_breakdown(rows, output_dir / "time_breakdown.png")
        plot_call_structure(rows, output_dir / "call_structure.png")
        plot_per_call(rows, output_dir / "per_call.png")
        write_markdown(rows, findings, output_dir / "report.md")
        write_pdf(rows, findings, directory, output_dir)
    except ReportError as error:
        print(f"report.py: {error}", file=sys.stderr)
        return 1
    print(f"report written to {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
