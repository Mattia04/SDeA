#!/usr/bin/env python3
"""Turn a profile run into charts, written feedback and a styled PDF (see docs/design.md §5).

Usage (from project_tensor_network/):
    uv run python dev/profiling/report.py <dir>

Reads <dir>/profile.csv (written by `tn_sim --profile-out <dir>` in the profile build) and writes
<dir>/report/:
    report.pdf            the report, in the project's visual style (dev/style/tn_style.py)
    report.md             the same findings and hotspots as plain text
    time_breakdown.png    self time per scope, hotspots highlighted
    call_structure.png    each scope's total split into its own work and nested scopes
    per_call.png          time per call with its spread, and the timer-overhead zone

Shares use *self* time (total time minus time in directly nested scopes), so they add up to 100 %
and nested scopes are never counted twice.

Feedback comes from the rules in `feedback()`; their thresholds are all in THRESHOLDS. Later
milestones add roofline, cost-model and memory rules.
"""
import csv
import datetime as _dt
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "style"))

# Tunable feedback thresholds, all in one place.
THRESHOLDS = {
    # Hotspots = the smallest set of scopes, ranked by self time, reaching this share of the total.
    "hotspot_cumulative_share": 0.80,
    # One scope above this share is the single biggest lever.
    "dominant_share": 0.50,
    # Transposes above this share of the time: avoid them or reuse the output index order.
    "permute_share": 0.20,
    # Allocation above this share: the memory pool is not reusing buffers.
    "alloc_share": 0.05,
    # Scopes this short (mean per call) with many calls are distorted by the ~1 us timer cost.
    "fine_grained_mean_s": 50e-6,
    "fine_grained_min_calls": 1000,
    # stddev / mean above this (with enough calls) means very uneven calls.
    "variability_cv": 1.0,
    "variability_min_calls": 10,
}

COLUMNS = ["scope", "parents", "count", "total_s", "self_s", "mean_s", "stddev_s"]


class ReportError(Exception):
    """A problem with the input that should be reported in one line, not as a traceback."""


@dataclass(frozen=True)
class Finding:
    rule: str       # rule identifier, e.g. "permute_share"
    scope: str      # scope the finding is about
    severity: str   # "warning" (worth acting on) or "info"
    title: str      # one line
    message: str    # what was measured and what to try


# ------------------------------------------------------------------ data
def load_profile(path: Path) -> list[dict]:
    """Rows of profile.csv with numeric fields converted. Raises ReportError on bad input."""
    path = Path(path)
    if not path.is_file():
        raise ReportError(f"{path} not found (run tn_sim --profile-out <dir> in the profile build)")
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ReportError(f"{path}: unexpected header {reader.fieldnames}, expected {COLUMNS}")
        rows = []
        for line, raw in enumerate(reader, start=2):
            try:
                rows.append({
                    "scope": raw["scope"],
                    "parents": raw["parents"],
                    "count": int(raw["count"]),
                    **{k: float(raw[k]) for k in ("total_s", "self_s", "mean_s", "stddev_s")},
                })
            except (TypeError, ValueError) as e:
                raise ReportError(f"{path}:{line}: bad value ({e})") from None
    if not rows:
        raise ReportError(f"{path} has no timed scopes")
    return rows


def self_shares(rows: list[dict]) -> list[tuple[str, float]]:
    """(scope, share of total self time), sorted by share, descending. Shares sum to 1."""
    total = sum(max(r["self_s"], 0.0) for r in rows)
    if total <= 0.0:
        raise ReportError("all scopes have zero self time; nothing to report")
    shares = [(r["scope"], max(r["self_s"], 0.0) / total) for r in rows]
    return sorted(shares, key=lambda item: (-item[1], item[0]))


def hotspots(rows: list[dict], cumulative: float) -> list[str]:
    """Smallest prefix of the ranked scopes whose shares reach `cumulative`."""
    result, reached = [], 0.0
    for name, share in self_shares(rows):
        if reached >= cumulative - 1e-12:
            break
        result.append(name)
        reached += share
    return result


def _pct(x: float) -> str:
    return f"{100 * x:.1f} %"


# ------------------------------------------------------------------ feedback rules
def feedback(rows: list[dict]) -> list[Finding]:
    """Rule-based findings, warnings first. Each states the numbers that triggered it."""
    from tn_style import fmt_seconds
    t = THRESHOLDS
    shares = dict(self_shares(rows))
    out: list[Finding] = []

    top, top_share = self_shares(rows)[0]
    if top_share > t["dominant_share"]:
        out.append(Finding("dominant", top, "info", f"{top} is the biggest lever",
                           f"{top} alone takes {_pct(top_share)} of the time: making it twice as fast saves "
                           f"{_pct(top_share / 2)} of the whole run."))

    for r in rows:
        name, share, mean, n = r["scope"], shares[r["scope"]], r["mean_s"], r["count"]
        if name == "permute" and share > t["permute_share"]:
            out.append(Finding("permute_share", name, "warning", "Transposes take a large share",
                               f"permute is {_pct(share)} of the time (threshold {_pct(t['permute_share'])}). "
                               "Transposes only move data: keep each result in the index order the next "
                               "contraction needs, and skip permutes that are the identity."))
        if name == "alloc" and share > t["alloc_share"]:
            out.append(Finding("alloc_share", name, "warning", "Memory allocation is visible",
                               f"alloc is {_pct(share)} of the time (threshold {_pct(t['alloc_share'])}). "
                               "The memory pool should reuse freed buffers of the same size class."))
        if n >= t["fine_grained_min_calls"] and mean < t["fine_grained_mean_s"]:
            out.append(Finding("fine_grained", name, "warning", f"{name} is timed too finely",
                               f"{n:,} calls of {fmt_seconds(mean)} on average. Each timed scope costs about "
                               "1 µs, so this measurement is distorted. Time the caller instead and remove "
                               "this scope."))
        if n >= t["variability_min_calls"] and mean > 0 and r["stddev_s"] / mean > t["variability_cv"]:
            out.append(Finding("variability", name, "info", f"{name} calls are very uneven",
                               f"The standard deviation is {r['stddev_s'] / mean:.1f}× the mean over {n:,} calls: "
                               "a few large calls probably dominate. Look at the biggest tensors first."))
    order = {"warning": 0, "info": 1}
    return sorted(out, key=lambda f: (order[f.severity], -shares.get(f.scope, 0.0), f.rule))


# ------------------------------------------------------------------ charts
def _require_libraries():
    try:
        import matplotlib  # noqa: F401
        import reportlab  # noqa: F401
        import seaborn  # noqa: F401
    except ImportError as e:
        raise ReportError(f"{e.name} is not installed for {sys.executable} "
                          "(run `uv sync` in project_tensor_network)") from None


def plot_time_breakdown(rows: list[dict], out: Path) -> None:
    import tn_style as S
    plt = S.use_chart_style()
    shares = self_shares(rows)
    hot = set(hotspots(rows, THRESHOLDS["hotspot_cumulative_share"]))
    seconds = {r["scope"]: r["self_s"] for r in rows}
    names = [n for n, _ in shares]
    fig, ax = plt.subplots(figsize=(8.6, 0.27 * len(names) + 0.8))
    ax.barh(names, [seconds[n] for n in names], color=[S.TEAL if n in hot else S.STONE for n in names],
            height=0.66)
    ax.invert_yaxis()
    for i, (n, share) in enumerate(shares):
        ax.text(seconds[n], i, f"  {_pct(share)}  ·  {S.fmt_seconds(seconds[n])}", va="center", fontsize=8,
                color=S.DARK)
    ax.set_xlabel("self time [s]")
    ax.margins(x=0.28)
    ax.grid(axis="y", visible=False)
    fig.savefig(out)
    plt.close(fig)


def plot_call_structure(rows: list[dict], out: Path) -> None:
    import tn_style as S
    plt = S.use_chart_style()
    ranked = sorted(rows, key=lambda r: -r["total_s"])
    names = [r["scope"] for r in ranked]
    own = [max(r["self_s"], 0.0) for r in ranked]
    nested = [max(r["total_s"] - r["self_s"], 0.0) for r in ranked]
    fig, ax = plt.subplots(figsize=(8.6, 0.27 * len(names) + 0.8))
    ax.barh(names, own, color=S.TEAL, height=0.66, label="own work (self time)")
    ax.barh(names, nested, left=own, color=S.SAND, height=0.66, label="inside nested scopes")
    ax.invert_yaxis()
    for i, r in enumerate(ranked):
        ax.text(r["total_s"], i, f"  in {r['parents'].replace('|', ', ')}", va="center", fontsize=7.5,
                color=S.MUTED)
    ax.set_xlabel("total time [s]")
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    ax.margins(x=0.3)
    ax.grid(axis="y", visible=False)
    fig.savefig(out)
    plt.close(fig)


def plot_per_call(rows: list[dict], out: Path) -> None:
    import tn_style as S
    plt = S.use_chart_style()
    ranked = [r for r in sorted(rows, key=lambda r: -r["mean_s"]) if r["mean_s"] > 0]
    names = [r["scope"] for r in ranked]
    limit = THRESHOLDS["fine_grained_mean_s"]
    lo = min(min(r["mean_s"] for r in ranked) / 5, limit / 5)
    hi = max(r["mean_s"] + r["stddev_s"] for r in ranked) * 30
    fig, ax = plt.subplots(figsize=(8.6, 0.27 * len(names) + 0.9))
    ax.set_xscale("log")
    ax.axvspan(lo, limit, color=S.COPPER, alpha=0.10, lw=0)
    ax.text(limit, -0.55, "timer overhead zone  ", ha="right", va="bottom", fontsize=7.5, color=S.COPPER)
    for i, r in enumerate(ranked):
        m, sd = r["mean_s"], r["stddev_s"]
        if sd > 0:
            ax.plot([max(m - sd, m / 10), m + sd], [i, i], color=S.LTEAL, lw=3, alpha=0.55, solid_capstyle="round")
        ax.plot([m], [i], "o", color=S.COPPER if m < limit else S.TEAL, ms=6.5)
        ax.text(hi / 1.15, i, f"{r['count']:,} calls", va="center", ha="right", fontsize=7.5, color=S.MUTED)
    ax.set_yticks(range(len(names)), names)
    ax.set_ylim(len(names) - 0.5, -0.9)
    ax.set_xlim(lo, hi)
    ax.set_xlabel("time per call [s], log scale  (dot: mean, bar: ± one standard deviation)")
    ax.grid(axis="y", visible=False)
    fig.savefig(out)
    plt.close(fig)


# ------------------------------------------------------------------ outputs
def summary_sentence(rows: list[dict]) -> str:
    top = hotspots(rows, THRESHOLDS["hotspot_cumulative_share"])
    shares = dict(self_shares(rows))
    covered = sum(shares[n] for n in top)
    names = [f"<b>{n}</b>" for n in top]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return (f"{_pct(covered)} of the time is spent in {listed}. Optimise those first: everything else "
            f"together is {_pct(1 - covered)} of the run.")


def write_markdown(rows: list[dict], findings: list[Finding], out: Path) -> None:
    by_name = {r["scope"]: r for r in rows}
    shares = dict(self_shares(rows))
    total = sum(max(r["self_s"], 0.0) for r in rows)
    top = hotspots(rows, THRESHOLDS["hotspot_cumulative_share"])
    lines = [
        "# Profiling report", "",
        f"- Total time: {total:.6g} s (sum of self times)",
        f"- Scopes: {len(rows)}", "",
        "![Time breakdown](time_breakdown.png)", "",
        f"## Hotspots ({100 * THRESHOLDS['hotspot_cumulative_share']:.0f} % of the time)", "",
        "| Rank | Scope | Self time [s] | Share | Calls | Mean [s] |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for rank, name in enumerate(top, start=1):
        r = by_name[name]
        lines.append(f"| {rank} | `{name}` | {r['self_s']:.6g} | {_pct(shares[name])} | "
                     f"{r['count']} | {r['mean_s']:.3g} |")
    lines += ["", "Optimise the top of this list first: the rest is "
              f"{_pct(1 - sum(shares[n] for n in top))} of the time.", "", "## Findings", ""]
    lines += [f"- **{f.severity}: {f.title}** ({f.scope}): {f.message}" for f in findings] or ["- No findings."]
    out.write_text("\n".join(lines) + "\n")


def write_pdf(rows: list[dict], findings: list[Finding], source: Path, out_dir: Path) -> None:
    import tn_style as S
    from PIL import Image as PILImage
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, KeepTogether, SimpleDocTemplate, Spacer

    shares = dict(self_shares(rows))
    total = sum(max(r["self_s"], 0.0) for r in rows)
    top = hotspots(rows, THRESHOLDS["hotspot_cumulative_share"])
    by_name = {r["scope"]: r for r in rows}
    warnings = sum(f.severity == "warning" for f in findings)

    def chart(name, text):
        path = out_dir / name
        with PILImage.open(path) as im:
            w, h = im.size
        return [Image(str(path), width=S.TEXT_W, height=S.TEXT_W * h / w), S.P(text, S.caption)]

    def figure_section(label, title, name, text):
        return KeepTogether([*S.section(label, title), *chart(name, text)])

    story = [
        S.band_spacer(),
        S.P(summary_sentence(rows), S.lead),
        S.stat_tiles([
            (S.fmt_seconds(total), "total measured time (sum of self times)"),
            (_pct(shares[top[0]]), f"of the time in <b>{top[0]}</b>, the top hotspot"),
            (f"{warnings} / {len(findings)}", "warnings / findings from the automatic checks"),
        ]),
        *S.section("Feedback", "What to look at"),
    ]
    if findings:
        for f in findings:
            accent = S.COPPER if f.severity == "warning" else S.TEAL
            tag = "WARNING" if f.severity == "warning" else "NOTE"
            story += [S.callout(f'<font name="{S.F["sans_demi"]}" size="7.5" color="{accent}">{tag}</font><br/>'
                                f"<b>{f.title}.</b> {f.message}", accent=accent), Spacer(1, 5)]
    else:
        story.append(S.P("No automatic check fired: no scope crosses a threshold.", S.body))

    story += [
        figure_section("Time", "Time breakdown", "time_breakdown.png", "Self time per scope. Teal: hotspots "
                       f"(together {_pct(sum(shares[n] for n in top))} of the time); stone: the rest."),
        *S.section("Hotspots", "Ranked hotspots"),
        S.data_table([["Rank", "Scope", "Self time", "Share", "Calls", "Mean per call"]] +
                     [[str(k), n, S.fmt_seconds(by_name[n]["self_s"]), _pct(shares[n]),
                       f"{by_name[n]['count']:,}", S.fmt_seconds(by_name[n]["mean_s"])]
                      for k, n in enumerate(top, start=1)],
                     [1.4 * cm, 4.4 * cm, 2.6 * cm, 2.2 * cm, 2.4 * cm, S.TEXT_W - 13.0 * cm],
                     numeric_cols=(2, 3, 4, 5)),
        figure_section("Structure", "Own work and nested scopes", "call_structure.png",
                       "Total time per scope, split into the scope's own work (teal) and the time spent inside "
                       "the scopes nested in it (sand). Grey text: where the scope was called from."),
        figure_section("Calls", "Time per call", "per_call.png",
                       "Mean time per call (dot) and its spread (bar). Copper zone: calls shorter than "
                       f"{S.fmt_seconds(THRESHOLDS['fine_grained_mean_s'])}, where the ~1 µs timer cost distorts "
                       "results."),
        *S.section("Data", "All scopes"),
        S.data_table([["Scope", "Called from", "Calls", "Total", "Self", "Share", "Mean", "Std. dev."]] +
                     [[r["scope"], r["parents"].replace("|", ", "), f"{r['count']:,}", S.fmt_seconds(r["total_s"]),
                       S.fmt_seconds(r["self_s"]), _pct(shares[r["scope"]]), S.fmt_seconds(r["mean_s"]),
                       S.fmt_seconds(r["stddev_s"]) if r["count"] > 1 else "–"] for r in sorted(rows, key=lambda r: -r["self_s"])],
                     [2.6 * cm, 2.9 * cm, 1.7 * cm, 1.75 * cm, 1.75 * cm, 1.6 * cm, 1.75 * cm,
                      S.TEXT_W - 14.05 * cm], numeric_cols=(2, 3, 4, 5, 6, 7)),
    ]

    run = source.resolve().name
    stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    footer = f"Profiling report  ·  {run}  ·  generated {stamp}"

    def first(canvas, doc):
        S.draw_header_band(canvas, "Tensor network engine  ·  profiling report", ["Where the time goes"],
                           f"Run: {run}  ·  {len(rows)} timed scopes  ·  {S.fmt_seconds(total)} measured", stamp)
        S.draw_footer(canvas, doc, footer)

    def later(canvas, doc):
        S.draw_top_strip(canvas)
        S.draw_footer(canvas, doc, footer)

    doc = SimpleDocTemplate(str(out_dir / "report.pdf"), pagesize=(S.PAGE_W, S.PAGE_H), leftMargin=S.MARGIN,
                            rightMargin=S.MARGIN, topMargin=S.MARGIN, bottomMargin=1.9 * cm,
                            title=f"Profiling report: {run}", author="tensor network engine")
    doc.build(story, onFirstPage=first, onLaterPages=later)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: report.py <dir containing profile.csv>", file=sys.stderr)
        return 2
    directory = Path(argv[1])
    try:
        rows = load_profile(directory / "profile.csv")
        _require_libraries()
        out = directory / "report"
        out.mkdir(exist_ok=True)
        findings = feedback(rows)
        plot_time_breakdown(rows, out / "time_breakdown.png")
        plot_call_structure(rows, out / "call_structure.png")
        plot_per_call(rows, out / "per_call.png")
        write_markdown(rows, findings, out / "report.md")
        write_pdf(rows, findings, directory, out)
    except ReportError as e:
        print(f"report.py: {e}", file=sys.stderr)
        return 1
    print(f"report written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
