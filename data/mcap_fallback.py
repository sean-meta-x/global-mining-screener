"""Fill a market cap Yahoo leaves empty on some days (2026-12-25).

Shandong Gold, Chengtun, NRP and Vista Gold lose and regain theirs every few days while price, EV and P/B are fine.
Without it a company drops out of the ranked list and off the default page, and its score moves although nothing
happened (Chengtun: Buy on the empty days, Watch on the others). The ASX station has had such a fill since 12-03.

Filled value = today's price x the share count of the latest stored snapshot that has a market cap. It is used when
that snapshot is recent and the value close to it, or else when Yahoo's own EV, which moves with the market cap, says
the same. Otherwise the gap stays and is logged: a share issue or a consolidation may lie in between.
"""
import logging
import sqlite3

import pandas as pd

log = logging.getLogger(__name__)

RECENT = 10          # snapshots
MAX_DEV = 0.20       # filled value against the stored market cap, when only recency speaks for it
MAX_EV_GAP = 0.05    # filled value against the one implied by EV


def _reference(conn: sqlite3.Connection, ticker: str) -> tuple | None:
    """(price, market cap, EV, snapshots since) of the latest stored row with a market cap."""
    row = conn.execute("""SELECT snap_date, price, market_cap, enterprise_value FROM stock_snapshots
                          WHERE ticker = ? AND market_cap > 0 AND price > 0 ORDER BY snap_date DESC LIMIT 1""", (ticker,)).fetchone()
    if row is None:
        return None
    since = conn.execute("SELECT COUNT(DISTINCT snap_date) FROM stock_snapshots WHERE snap_date > ?", (row[0],)).fetchone()[0]
    return row[1], row[2], row[3], since + 1


def filled_value(price: float, ev: float, ref: tuple) -> float | None:
    ref_price, ref_cap, ref_ev, age = ref
    value = price * ref_cap / ref_price
    if age <= RECENT and abs(value / ref_cap - 1) <= MAX_DEV:
        return value
    if pd.notna(ev) and ref_ev and pd.notna(ref_ev):
        by_ev = ev - (ref_ev - ref_cap)
        if by_ev > 0 and abs(value / by_ev - 1) <= MAX_EV_GAP:
            return value
    return None


def fill(raw: pd.DataFrame, db_path: str) -> dict[str, float]:
    """Fill empty marketCap in `raw` (index = ticker) in place. -> {ticker: filled value}."""
    if "marketCap" not in raw.columns or "regularMarketPrice" not in raw.columns:
        return {}
    cap = pd.to_numeric(raw["marketCap"], errors="coerce")
    price = pd.to_numeric(raw["regularMarketPrice"], errors="coerce")
    ev = pd.to_numeric(raw["enterpriseValue"], errors="coerce") if "enterpriseValue" in raw.columns else pd.Series(index=raw.index, dtype=float)
    done, left = {}, []
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        for t in raw.index[~(cap > 0) & (price > 0)]:
            ref = _reference(conn, t)
            value = filled_value(float(price[t]), ev[t], ref) if ref else None
            if value:
                raw.loc[t, "marketCap"] = done[t] = value
            else:
                left.append(t)
    finally:
        conn.close()
    if done or left:
        log.info(f"  Market cap filled for {len(done)}: {', '.join(done)}; still empty: {', '.join(left[:20]) or 'none'}")
    return done
