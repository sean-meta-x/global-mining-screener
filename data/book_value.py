"""The book value per share of the latest report (2026-12-25).

After a company reports, Yahoo gives the P/B of the new quarter one day and of the quarter before the next, for weeks:
on two fixed sets of days, the same days for all companies (it looks like two servers, one of them behind). MMG.V had a
P/B of 3.7 and 2.3 in turn from 3 December at an unchanged price and changed grade 13 times in three weeks.

A book value per share that was replaced by another and comes back is the older report: the newer one is used. Only
once the two have really taken turns (the newer one came back after the older one did) and only while the newer one was
given within the last RECENT snapshots, so a wrong answer that Yahoo corrects is not kept.
"""
import logging
import sqlite3

import pandas as pd

log = logging.getLogger(__name__)

SAME = 0.01          # P/B is stored with 7 digits, the price of a cent share with 3
LOOK_BACK = 90       # snapshots, a quarter
RECENT = 5           # the longest the older one was given in a row since October is 3 days


def _near(a: float, b: float) -> bool:
    return abs(a / b - 1) <= SAME


def current(now: float, given: list[float]) -> float:
    """The book value per share to use today. `now`: what Yahoo gives; `given`: what it gave, oldest first."""
    for newer in reversed(given[-RECENT:]):
        if _near(newer, now):
            continue
        first = next(i for i, g in enumerate(given) if _near(g, newer))
        back = next((i for i in range(first, len(given)) if _near(given[i], now)), None)       # the older one returned
        if back is not None and any(_near(g, now) for g in given[:first]) and any(_near(g, newer) for g in given[back:]):
            return newer
    return now


def settle(raw: pd.DataFrame, db_path: str, snap_date: str) -> dict[str, tuple[float, float]]:
    """Correct priceToBook in `raw` (index = ticker) in place and note what Yahoo gave.
    -> {ticker: (P/B Yahoo gave, P/B used here)}."""
    if "priceToBook" not in raw.columns or "regularMarketPrice" not in raw.columns:
        return {}
    pb = pd.to_numeric(raw["priceToBook"], errors="coerce")
    price = pd.to_numeric(raw["regularMarketPrice"], errors="coerce")
    now = (price / pb)[(pb > 0) & (price > 0)]
    done = {}
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS yahoo_book_values (ticker TEXT, snap_date TEXT, per_share REAL, PRIMARY KEY (ticker, snap_date))")
        days = [r[0] for r in conn.execute("SELECT DISTINCT snap_date FROM stock_snapshots WHERE snap_date < ? ORDER BY snap_date DESC LIMIT ?",
                                           (snap_date, LOOK_BACK))]
        given: dict[str, list[float]] = {}
        if days:
            noted = {(t, d): v for t, d, v in conn.execute("SELECT ticker, snap_date, per_share FROM yahoo_book_values")}
            for t, d, p, b in conn.execute("SELECT ticker, snap_date, price, price_to_book FROM stock_snapshots WHERE snap_date >= ? "
                                           "AND snap_date < ? AND price > 0 AND price_to_book > 0 ORDER BY snap_date", (days[-1], snap_date)):
                given.setdefault(t, []).append(noted.get((t, d), p / b))
        for t, n in now.items():
            use = current(n, given.get(t, []))
            if use != n:
                done[t] = (float(price[t]) / n, float(price[t]) / use)       # pb may be the column written below
                raw.loc[t, "priceToBook"] = done[t][1]
        conn.executemany("INSERT OR REPLACE INTO yahoo_book_values VALUES (?, ?, ?)", [(t, snap_date, float(n)) for t, n in now.items()])
        conn.execute("DELETE FROM yahoo_book_values WHERE snap_date < date(?, '-150 days')", (snap_date,))
        conn.commit()
    finally:
        conn.close()
    if done:
        log.info(f"  Book value: Yahoo went back to the report before for {len(done)}: " +
                 ", ".join(f"{t} P/B {a:.2f} -> {b:.2f}" for t, (a, b) in list(done.items())[:60]))
    return done
