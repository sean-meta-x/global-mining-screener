"""AI notes going stale (brief_fundops_global_katex_v2_20261204 §3) — same file in the AU and global stations.

The AI steps of the daily refresh keep `|| true` (a model outage must not stop the refresh), so the page can
show yesterday's notes without saying so. This module:
- gives the generation date to show next to the AI notes;
- says "今日未更新" when the notes are more than MAX_TRADING_DAYS trading days (weekdays) old;
- finds reviewed names whose stored grade changed after the notes were generated ("生成后档位已变").
Display / alerts only. `python ai_freshness.py FILE.json ...` prints a ::warning:: per stale file (exit 0),
for the refresh workflow.
"""
import datetime as dt
import json
import os
import sqlite3
import sys

MAX_TRADING_DAYS = 1
HKT = dt.timezone(dt.timedelta(hours=8))
STALE_TEXT = "今日未更新"
CHANGED_TEXT = "生成后档位已变"


def gen_date(generated_at) -> dt.date | None:
    """'2026-12-03T22:45Z' -> 2026-12-03 (the UTC date the refresh that wrote it ran on)."""
    try:
        return dt.date.fromisoformat(str(generated_at)[:10])
    except ValueError:
        return None


def trading_days_after(d0: dt.date, d1: dt.date) -> int:
    """Weekdays in (d0, d1]."""
    n, d = 0, d0
    while d < d1:
        d += dt.timedelta(days=1)
        n += d.weekday() < 5
    return n


def today_hkt() -> dt.date:
    return dt.datetime.now(HKT).date()


def staleness(generated_at, today: dt.date | None = None) -> tuple[int | None, bool]:
    """(trading days since generation, stale?). Unknown date counts as stale."""
    g = gen_date(generated_at)
    if g is None:
        return None, True
    age = trading_days_after(g, today or today_hkt())
    return age, age > MAX_TRADING_DAYS


def caption(generated_at, today: dt.date | None = None) -> str:
    """'AI 点评生成于 2026-12-03 22:45 UTC' (+ '；已 N 个交易日未更新（今日未更新）')."""
    age, stale = staleness(generated_at, today)
    when = str(generated_at or "未知").replace("T", " ").replace("Z", " UTC")
    if not stale:
        return f"AI 点评生成于 {when}"
    return f"AI 点评生成于 {when}；" + (f"已 {age} 个交易日未更新" if age is not None else "生成日期未知") + f"（{STALE_TEXT}）"


def grade_changes(db_path, tickers, generated_at) -> dict[str, tuple[str, str]]:
    """{ticker: (stored grade on the last snapshot on/before the generation date, stored grade on the latest
    snapshot)} for reviewed names whose grade changed since. {} when the DB cannot be read."""
    g = gen_date(generated_at)
    tickers = [t for t in tickers if t]
    if g is None or not tickers:
        return {}
    marks = ",".join("?" * len(tickers))
    try:
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as c:
            then_day = c.execute("SELECT MAX(snap_date) FROM stock_snapshots WHERE snap_date <= ?",
                                 [g.isoformat() + " 23:59:59"]).fetchone()[0]
            last_day = c.execute("SELECT MAX(snap_date) FROM stock_snapshots").fetchone()[0]
            if not then_day or then_day == last_day:
                return {}
            q = f"SELECT ticker, grade FROM stock_snapshots WHERE snap_date = ? AND ticker IN ({marks})"
            then = dict(c.execute(q, [then_day, *tickers]).fetchall())
            now = dict(c.execute(q, [last_day, *tickers]).fetchall())
    except sqlite3.Error:
        return {}
    return {t: (then[t], now[t]) for t in tickers if t in then and t in now and then[t] != now[t]}


def changed_note(change: tuple[str, str] | None) -> str:
    return f" · ⚠️ {CHANGED_TEXT}（{change[0]} → {change[1]}）" if change else ""


def main(paths: list[str]) -> int:
    for p in paths:
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            at = data.get("generated_at") if isinstance(data, dict) else None
        except (OSError, ValueError):
            at = None
        age, stale = staleness(at)
        line = f"{os.path.basename(p)}: generated_at {at or 'missing'}, {age} trading day(s) old"
        print(f"::warning title=AI notes stale::{line} ({STALE_TEXT})" if stale else f"ok {line}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
