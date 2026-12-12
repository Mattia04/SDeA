#!/usr/bin/env python3
"""Turn a profile run into charts and written feedback (see docs/design.md §5).

Usage:
    python3 report.py <dir>

Reads <dir>/profile.csv (written by `tn_sim --profile-out <dir>` in the profile build) and writes
    <dir>/report/time_breakdown.png   self time per scope, sorted, with % share
    <dir>/report/report.md            run summary and ranked hotspots

Shares use *self* time (total time minus time in directly nested scopes), so they add up to 100 %
and nested scopes are never counted twice.

Later milestones add rules (permute share, allocation share, roofline, cost model, memory) to
THRESHOLDS and to `feedback()`.
"""
import csv
import os
import sys
from pathlib import Path

# Tunable feedback thresholds, all in one place.
THRESHOLDS = {
    # Hotspots = the smallest set of scopes, ranked by self time, reaching this share of the total.
    "hotspot_cumulative_share": 0.80,
}

COLUMNS = ["scope", "parents", "count", "total_s", "self_s", "mean_s", "stddev_s"]


class ReportError(Exception):
    """A problem with the input that should be reported in one line, not as a traceback."""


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


def plot_time_breakdown(rows: list[dict], out: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        raise ReportError(f"matplotlib is not installed for {sys.executable}") from None

    shares = self_shares(rows)
    seconds = {r["scope"]: r["self_s"] for r in rows}
    names = [n for n, _ in shares][::-1]  # largest at the top
    values = [seconds[n] for n in names]
    fig, ax = plt.subplots(figsize=(8, 0.45 * len(names) + 1.5))
    bars = ax.barh(names, values, color="#4C72B0")
    for bar, (_, share) in zip(bars, shares[::-1]):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f" {100 * share:.1f} %",
                va="center", fontsize=9)
    ax.set_xlabel("self time [s]")
    ax.set_title("Where the time goes (self time per scope)")
    ax.margins(x=0.15)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def write_markdown(rows: list[dict], out: Path) -> None:
    by_name = {r["scope"]: r for r in rows}
    shares = dict(self_shares(rows))
    total = sum(r["self_s"] for r in rows)
    top = hotspots(rows, THRESHOLDS["hotspot_cumulative_share"])
    lines = [
        "# Profiling report",
        "",
        f"- Total time: {total:.6g} s (sum of self times)",
        f"- Scopes: {len(rows)}",
        "",
        "![Time breakdown](time_breakdown.png)",
        "",
        f"## Hotspots ({100 * THRESHOLDS['hotspot_cumulative_share']:.0f} % of the time)",
        "",
        "| Rank | Scope | Self time [s] | Share | Calls | Mean [s] |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for rank, name in enumerate(top, start=1):
        r = by_name[name]
        lines.append(f"| {rank} | `{name}` | {r['self_s']:.6g} | {100 * shares[name]:.1f} % | "
                     f"{r['count']} | {r['mean_s']:.3g} |")
    lines += ["", "Optimise the top of this list first: the rest is "
              f"{100 * (1 - sum(shares[n] for n in top)):.1f} % of the time.", ""]
    out.write_text("\n".join(lines))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: report.py <dir containing profile.csv>", file=sys.stderr)
        return 2
    directory = Path(argv[1])
    try:
        rows = load_profile(directory / "profile.csv")
        out = directory / "report"
        out.mkdir(exist_ok=True)
        os.environ.setdefault("MPLBACKEND", "Agg")
        plot_time_breakdown(rows, out / "time_breakdown.png")
        write_markdown(rows, out / "report.md")
    except ReportError as e:
        print(f"report.py: {e}", file=sys.stderr)
        return 1
    print(f"report written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
