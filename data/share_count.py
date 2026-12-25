"""One share count per company (2026-12-25).

For about 50 companies Yahoo gives two market caps in turn at an unchanged price: one made with the current share
count, one with an old one, and since October they swap almost daily: HART.V has 201.6m shares on 12-24, 252.2m on
12-23, 201.6m on 12-22, at about the same price. What is measured against the market cap moves with it, and grades
changed twice as often on the days of a swap as on others.

Only a company that has gone back and forth is touched. A share issue or a consolidation changes the count once and is
taken as Yahoo gives it. Of the two counts the one Yahoo's own EV was made with is used; where the EV does not say, the
larger one: miners issue shares, and of the 43 Canadian cases the EV decides, the larger one was right in 40.

What Yahoo gave is kept in the table yahoo_share_counts, or the swapping would be invisible once it is corrected.
"""
import logging
import math
import sqlite3
from statistics import median

import pandas as pd

log = logging.getLogger(__name__)

SAME = 0.03          # two counts closer than this are one count (a few options exercised)
LOOK_BACK = 60       # snapshots
SWAPS = 3            # changes from one count to the other and back within LOOK_BACK
EV_AGREES = 0.15     # log distance between a count and the one behind the EV
EV_RECENT = 10       # snapshots of EV to ask: Yahoo's EV takes over a new count too, some weeks later


def _near(a: float, b: float) -> bool:
    return abs(a / b - 1) <= SAME


def two_counts(series: list[float]) -> tuple[float, float] | None:
    """The two counts a series (oldest first) swaps between; None when it does not."""
    groups: list[list[float]] = []                      # [latest value, how often]
    for n in series:
        for g in groups:
            if _near(n, g[0]):
                g[:] = [n, g[1] + 1]
                break
        else:
            groups.append([n, 1])
    if len(groups) < 2:
        return None
    a, b = (g[0] for g in sorted(groups, key=lambda g: -g[1])[:2])
    side = [_near(n, a) for n in series if _near(n, a) or _near(n, b)]
    return (a, b) if sum(x != y for x, y in zip(side, side[1:])) >= SWAPS else None


def right_one(a: float, b: float, by_ev: list[float]) -> float:
    if by_ev:
        said = median(by_ev[-EV_RECENT:])
        da, db = abs(math.log(said / a)), abs(math.log(said / b))
        if min(da, db) <= EV_AGREES and max(da, db) > 2 * min(da, db):
            return a if da < db else b
    return max(a, b)


def _history(conn: sqlite3.Connection) -> tuple[dict, dict]:
    """({ticker: [count Yahoo gave, oldest first]}, {ticker: [count behind the EV]}) of the last LOOK_BACK snapshots."""
    days = [r[0] for r in conn.execute("SELECT DISTINCT snap_date FROM stock_snapshots ORDER BY snap_date DESC LIMIT ?", (LOOK_BACK,))]
    if not days:
        return {}, {}
    given = {(t, d): n for t, d, n in conn.execute("SELECT ticker, snap_date, shares FROM yahoo_share_counts WHERE snap_date >= ?", (days[-1],))}
    counts: dict[str, list[float]] = {}
    by_ev: dict[str, list[float]] = {}
    for t, d, price, cap, ev, debt in conn.execute(
            "SELECT ticker, snap_date, price, market_cap, enterprise_value, net_debt_m FROM stock_snapshots "
            "WHERE snap_date >= ? AND price > 0 AND market_cap > 0 ORDER BY snap_date", (days[-1],)):
        counts.setdefault(t, []).append(given.get((t, d), cap / price))
        if ev is not None and debt is not None and ev > debt * 1e6:
            by_ev.setdefault(t, []).append((ev - debt * 1e6) / price)
    return counts, by_ev


def settle(raw: pd.DataFrame, db_path: str, snap_date: str) -> dict[str, tuple[float, float]]:
    """Correct marketCap in `raw` (index = ticker) in place and note what Yahoo gave.
    -> {ticker: (count Yahoo used, count used here)}."""
    if "marketCap" not in raw.columns or "regularMarketPrice" not in raw.columns:
        return {}
    cap = pd.to_numeric(raw["marketCap"], errors="coerce")
    price = pd.to_numeric(raw["regularMarketPrice"], errors="coerce")
    now = (cap / price)[(cap > 0) & (price > 0)]
    done = {}
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS yahoo_share_counts (ticker TEXT, snap_date TEXT, shares REAL, PRIMARY KEY (ticker, snap_date))")
        counts, by_ev = _history(conn)
        for t, n in now.items():
            pair = two_counts([*counts.get(t, []), n])
            if pair is None or not any(_near(n, c) for c in pair):
                continue
            use = right_one(*pair, by_ev.get(t, []))
            if not _near(n, use):
                raw.loc[t, "marketCap"] = float(price[t]) * use
                done[t] = (n, use)
        conn.executemany("INSERT OR REPLACE INTO yahoo_share_counts VALUES (?, ?, ?)", [(t, snap_date, float(n)) for t, n in now.items()])
        conn.execute("DELETE FROM yahoo_share_counts WHERE snap_date < date(?, '-120 days')", (snap_date,))
        conn.commit()
    finally:
        conn.close()
    if done:
        log.info(f"  Share count: Yahoo used an old one for {len(done)}: " +
                 ", ".join(f"{t} {a / 1e6:,.1f}m -> {b / 1e6:,.1f}m" for t, (a, b) in list(done.items())[:60]))
    return done
