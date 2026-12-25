"""A market cap Yahoo leaves empty for a day must not take a company off the list (2026-12-25)."""
import math
import sqlite3

import pandas as pd
import pytest

from data import mcap_fallback as mf


@pytest.fixture
def db(tmp_path):
    def make(rows):
        """rows: (ticker, snapshots ago, price, market cap, EV)"""
        path = tmp_path / "screener_cn.db"
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE stock_snapshots (ticker TEXT, snap_date TEXT, price REAL, market_cap REAL, enterprise_value REAL)")
        for k in range(1, 40):
            conn.execute("INSERT INTO stock_snapshots VALUES ('CAL', ?, 1, 1, 1)", (_day(k),))
        conn.executemany("INSERT INTO stock_snapshots VALUES (?,?,?,?,?)", [(t, _day(k), p, c, e) for t, k, p, c, e in rows])
        conn.commit()
        conn.close()
        return str(path)
    return make


def _day(ago):
    return str((pd.Timestamp("2026-12-24") - pd.Timedelta(days=ago)).date())


def raw(price, cap=None, ev=None, ticker="600547.SS"):
    return pd.DataFrame({"regularMarketPrice": [price], "marketCap": [cap], "enterpriseValue": [ev]}, index=[ticker])


def test_the_gap_is_filled_with_the_last_known_share_count(db):
    """Shandong Gold: 115.48bn at 25.05 on 12-19, no market cap at 24.47 on 12-24."""
    path = db([("600547.SS", 5, 25.05, 115478732800, 189146021888), ("600547.SS", 1, 23.84, None, 183568007168)])
    day = raw(24.47, ev=186472267776)
    assert mf.fill(day, path) == {"600547.SS": pytest.approx(112.805e9, rel=1e-3)}
    assert day.loc["600547.SS", "marketCap"] == pytest.approx(112.805e9, rel=1e-3)


def test_a_value_yahoo_gives_is_never_touched(db):
    day = raw(24.47, cap=1.0)
    assert mf.fill(day, db([("600547.SS", 1, 25.05, 115e9, 189e9)])) == {} and day["marketCap"].iloc[0] == 1.0


def test_an_old_reference_needs_the_ev_to_agree(db):
    path = db([("X", 30, 10.0, 1000.0, 1200.0)])
    assert mf.fill(raw(6.0, ev=800.0, ticker="X"), path) == {"X": 600.0}          # 800 - 200 of net debt
    assert mf.fill(raw(6.0, ev=1500.0, ticker="X"), path) == {}                    # shares were issued in between
    assert mf.fill(raw(6.0, ev=math.nan, ticker="X"), path) == {}


def test_a_consolidation_is_not_taken_for_a_tenfold_market_cap(db):
    path = db([("X", 1, 0.10, 1000.0, 1200.0)])
    assert mf.fill(raw(1.0, ev=1200.0, ticker="X"), path) == {}


def test_a_name_that_never_had_one_stays_empty(db):
    day = raw(19.16, ev=28.8e9, ticker="6228.HK")
    assert mf.fill(day, db([])) == {} and not day["marketCap"].iloc[0]


def test_the_refresh_calls_it_before_scoring():
    import inspect

    from scheduler import jobs
    src = inspect.getsource(jobs.run_daily_refresh)
    assert src.index("fetch_all(") < src.index("fill_market_caps(") < src.index("compute_scores(")
