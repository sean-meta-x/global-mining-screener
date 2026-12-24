"""scripts/refresh_check.py — a refresh that stored nothing (or almost nothing) must not be uploaded as good."""
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import refresh_check as rc  # noqa: E402


@pytest.fixture
def db(tmp_path):
    def make(rows):
        p = tmp_path / "s.db"
        conn = sqlite3.connect(p)
        conn.execute("CREATE TABLE stock_snapshots (ticker TEXT, snap_date TEXT, price REAL)")
        conn.executemany("INSERT INTO stock_snapshots VALUES (?,?,?)", rows)
        conn.commit()
        conn.close()
        return p
    return make


def day(d, n, priced=None):
    return [(f"T{i}", d, 1.0 if i < (n if priced is None else priced) else None) for i in range(n)]


@pytest.mark.parametrize("rows,ok", [
    (day("2026-12-23", 100) + day("2026-12-24", 100), True),
    (day("2026-12-25", 100), True),                                  # the run crossed midnight
    (day("2026-12-24", 80), True),                                   # exactly at the limit
    (day("2026-12-23", 100), False),                                 # the refresh died: only yesterday
    (day("2026-12-23", 100) + day("2026-12-24", 30), False),         # Yahoo answered for a third
    (day("2026-12-24", 100, priced=50), False),                      # rows without prices
    ([], False),
])
def test_todays_snapshot(db, rows, ok):
    assert (rc.problem(db(rows), "2026-12-24", 100) is None) is ok


def test_a_file_that_is_not_a_db(tmp_path):
    (tmp_path / "x.db").write_bytes(b"<html>rate limited</html>")
    assert "cannot be read" in rc.problem(tmp_path / "x.db", "2026-12-24", 100)


def test_the_workflow_checks_before_it_uploads():
    y = (ROOT / ".github" / "workflows" / "daily-refresh.yml").read_text(encoding="utf-8")
    assert y.index("scripts/refresh_check.py") < y.index("gh release upload db-latest")
