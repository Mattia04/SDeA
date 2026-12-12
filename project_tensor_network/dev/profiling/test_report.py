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
rows = report.load_profile(FIXTURE / "profile.csv")


def run_report(directory: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(HERE / "report.py"), str(directory)],
                          capture_output=True, text=True)


def shares_sum_to_100():
    """Review Focus 1: self times, so nested scopes are not double-counted."""
    assert abs(sum(s for _, s in report.self_shares(rows)) - 1.0) < 1e-9


def shares_ranked():
    assert [n for n, _ in report.self_shares(rows)] == ["gemm", "plan", "run", "permute"]


def hotspots_cover_80_percent():
    assert report.hotspots(rows, 0.80) == ["gemm", "plan"]  # 60 % + 25 % = 85 %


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
    for test in (shares_sum_to_100, shares_ranked, hotspots_cover_80_percent,
                 writes_outputs, empty_csv, missing_csv):
        test()
        print(f"ok  {test.__name__}")
