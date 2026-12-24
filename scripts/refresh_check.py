"""Did today's refresh really store today's data? Run by daily-refresh.yml before the DB is uploaded.

scheduler.jobs.run_daily_refresh logs its own errors and returns, so a refresh that died (or that Yahoo answered with
almost nothing) left yesterday's DB in place, and the workflow uploaded it and stayed green. This makes the job red and
keeps the good DB on the release.

Checked: the file is a sound SQLite DB; a snapshot dated on or after --since (the UTC date the job started; a run that
crosses midnight stores the next date); at least MIN_SHARE of the universe in it; a price for at least MIN_SHARE of it.
The universe, not earlier days, is the yardstick: a planned cut of the universe is not a failure.

    MARKET=ca python scripts/refresh_check.py --since 2026-12-24
"""
import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

MIN_SHARE = 0.8         # the lowest priced share of any day since 2026-07-13 is 94 % (CA; checked 2026-12-24)


def problem(db: Path, since: str, universe: int) -> str | None:
    """None when the snapshot is good, else what is wrong with it."""
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                return "the DB is damaged (quick_check)"
            day, rows, priced = conn.execute(
                "SELECT snap_date, COUNT(*), SUM(price > 0) FROM stock_snapshots "
                "WHERE snap_date = (SELECT MAX(snap_date) FROM stock_snapshots)").fetchone()
        finally:
            conn.close()
    except sqlite3.Error as e:
        return f"the DB cannot be read: {e}"
    if not day or str(day)[:10] < since:
        return f"no snapshot since {since} (newest {day}): the refresh did not store anything"
    if rows < MIN_SHARE * universe:
        return f"snapshot {day} has {rows} names, the universe has {universe}"
    if (priced or 0) < MIN_SHARE * rows:
        return f"snapshot {day}: only {priced or 0} of {rows} names have a price"
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", required=True, help="UTC date the job started")
    a = ap.parse_args()
    import config
    from data.universe import get_tickers
    n = len(get_tickers())
    bad = problem(Path(config.DB_PATH), a.since, n)
    print(f"::error::{config.MARKET}: {bad} - not uploading, the release keeps the last good DB" if bad
          else f"{config.MARKET}: snapshot ok ({n} names in the universe)", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
