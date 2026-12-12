#!/usr/bin/env python3
"""Tests for report.py. Runnable as a plain script (CTest runs it in the dev build)."""

import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report  # noqa: E402

FIXTURE = HERE / "fixtures" / "nested"
DUMMY = HERE / "fixtures" / "dummy_run"
rows = report.load_profile(FIXTURE / "profile.csv")
dummy = report.load_profile(DUMMY / "profile.csv")


def run_report(directory: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "report.py"), str(directory)], capture_output=True, text=True
    )


def shares_sum_to_100():
    """Review Focus 1: self times, so nested scopes are not double-counted."""
    assert abs(sum(s for _, s in report.self_shares(rows)) - 1.0) < 1e-9


def shares_ranked():
    assert [n for n, _ in report.self_shares(rows)] == ["gemm", "plan", "run", "permute"]


def hotspots_cover_80_percent():
    assert report.hotspots(rows, 0.80) == ["gemm", "plan"]  # 60 % + 25 % = 85 %


def hotspots_include_ties():
    """Alloc and execute both take 600 ms: a tie with the last hotspot is a hotspot too."""
    assert report.hotspots(dummy, 0.80) == ["gemm", "permute", "alloc", "execute"]


def rules_fired(rows_):
    return {(f.rule, f.scope) for f in report.feedback(rows_)}


def renamed(rows_, prefix):
    """Return a copy of the rows with every scope name, parents included, prefixed."""

    def rename(name):
        return name if name == "(top)" else prefix + name

    return [
        {
            **row,
            "scope": rename(row["scope"]),
            "parents": "|".join(rename(parent) for parent in row["parents"].split("|")),
        }
        for row in rows_
    ]


def feedback_ignores_scope_names():
    """The checks read only the numbers: renaming every scope changes nothing they report."""
    original = rules_fired(dummy)
    assert original, "the dummy profile should trigger some checks"
    assert rules_fired(renamed(dummy, "x_")) == {(rule, "x_" + scope) for rule, scope in original}


def feedback_fine_grained_scope():
    """cost_model: 200 000 calls of 2.5 us, so the ~1 us timer overhead distorts it."""
    assert ("fine_grained", "cost_model") in rules_fired(dummy)


def feedback_variability():
    """permute: stddev / mean = 2.1 over 1500 calls."""
    assert ("variability", "permute") in rules_fired(dummy)


def feedback_quiet_on_healthy_profile():
    assert not {r for r, _ in rules_fired(rows)} & {"fine_grained", "variability"}


def writes_pdf():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copy(DUMMY / "profile.csv", tmp / "profile.csv")
        result = run_report(tmp)
        assert result.returncode == 0, result.stderr
        pdf = tmp / "report" / "report.pdf"
        assert pdf.read_bytes().startswith(b"%PDF")
        assert "cost_model" in (tmp / "report" / "report.md").read_text()


def writes_outputs():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copy(FIXTURE / "profile.csv", tmp / "profile.csv")
        result = run_report(tmp)
        assert result.returncode == 0, result.stderr
        assert (tmp / "report" / "time_breakdown.png").stat().st_size > 0
        text = (tmp / "report" / "report.md").read_text()
        assert "gemm" in text and "60.0 %" in text


def empty_csv():
    """Review Focus 5: header only -> exit 1 with a one-line message, no traceback."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with open(tmp / "profile.csv", "w", newline="") as f:
            csv.writer(f).writerow(report.COLUMNS)
        result = run_report(tmp)
        assert result.returncode == 1
        assert "Traceback" not in result.stderr
        assert len(result.stderr.strip().splitlines()) == 1


def missing_csv():
    with tempfile.TemporaryDirectory() as tmp:
        result = run_report(Path(tmp))
        assert result.returncode == 1
        assert "Traceback" not in result.stderr
        assert "profile.csv" in result.stderr


if __name__ == "__main__":
    for test in (
        shares_sum_to_100,
        shares_ranked,
        hotspots_cover_80_percent,
        hotspots_include_ties,
        feedback_ignores_scope_names,
        feedback_fine_grained_scope,
        feedback_variability,
        feedback_quiet_on_healthy_profile,
        writes_outputs,
        writes_pdf,
        empty_csv,
        missing_csv,
    ):
        test()
        print(f"ok  {test.__name__}")
