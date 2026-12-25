"""Yahoo swaps between an old and the current share count of some names (2026-12-25)."""
import sqlite3

import pandas as pd
import pytest

from data import share_count as sc

OLD, NEW = 201_600_000, 252_200_000                # HART.V as Yahoo gave it on 12-24 and 12-23
TODAY = "2026-12-24"


def _day(ago):
    return str((pd.Timestamp(TODAY) - pd.Timedelta(days=ago)).date())


@pytest.fixture
def db(tmp_path):
    def make(counts, price=0.07, ev=None, debt=None, ticker="HART.V"):
        """counts: the share count behind each stored snapshot, oldest first"""
        path = str(tmp_path / "screener_ca.db")
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE stock_snapshots (ticker TEXT, snap_date TEXT, price REAL, market_cap REAL, "
                     "enterprise_value REAL, net_debt_m REAL)")
        prices = price if isinstance(price, list) else [price] * len(counts)
        conn.executemany("INSERT INTO stock_snapshots VALUES (?,?,?,?,?,?)",
                         [(ticker, _day(len(counts) - i), p, p * n, ev, debt) for i, (n, p) in enumerate(zip(counts, prices))])
        conn.commit()
        conn.close()
        return path
    return make


def raw(count, price=0.07, ticker="HART.V"):
    return pd.DataFrame({"regularMarketPrice": [price], "marketCap": [price * count]}, index=[ticker])


def test_the_old_count_is_put_back_on_the_current_one(db):
    day = raw(OLD)
    assert list(sc.settle(day, db([NEW, OLD, NEW, NEW, OLD, NEW]), TODAY)) == ["HART.V"]
    assert day.loc["HART.V", "marketCap"] == pytest.approx(0.07 * NEW)


def test_the_current_count_stays(db):
    day = raw(NEW)
    assert sc.settle(day, db([NEW, OLD, NEW, NEW, OLD]), TODAY) == {}
    assert day.loc["HART.V", "marketCap"] == pytest.approx(0.07 * NEW)


def test_a_placement_counts_from_the_first_day(db):
    day = raw(NEW)
    assert sc.settle(day, db([OLD] * 20), TODAY) == {}


@pytest.mark.parametrize("days_ago", [0, 3])
def test_a_buyback_or_a_correction_that_stays_is_taken(db, days_ago):
    """One change down, however large, is not a swap."""
    assert sc.settle(raw(OLD), db([NEW] * 20 + [OLD] * days_ago), TODAY) == {}


def test_a_consolidation_is_taken(db):
    """Ten old shares for one: the count falls, the price rises."""
    assert sc.settle(raw(NEW / 10, 0.7), db([NEW] * 20), TODAY) == {}


def test_ev_decides_where_it_can(db):
    """After a consolidation the larger count is the wrong one, and Yahoo's EV was made with the smaller."""
    price, small, big = 1.0, 6_500_000, 104_000_000
    day = raw(big, price)
    path = db([small, big, small, small, big, small], price, ev=small * price - 300_000, debt=-0.3)
    assert sc.settle(day, path, TODAY)
    assert day.loc["HART.V", "marketCap"] == pytest.approx(small * price)


def test_the_ev_of_the_last_days_decides_not_an_old_one():
    """GAR-H.V: 4.5m shares after the consolidation in August, 20.1m after the placement. Yahoo's EV took over the new
    count some weeks later; over 60 snapshots its median still said 4.5m."""
    assert sc.right_one(4.5e6, 20.1e6, [4.0e6] * 40 + [20.1e6] * 15) == 20.1e6


def test_an_ev_near_neither_count_does_not_decide(db):
    """Debt and cash in another currency than the EV: the count behind it comes out far off."""
    day = raw(OLD)
    sc.settle(day, db([NEW, OLD, NEW, NEW, OLD, NEW], ev=0.07 * NEW, debt=-60.0), TODAY)
    assert day.loc["HART.V", "marketCap"] == pytest.approx(0.07 * NEW)


def test_a_count_that_is_neither_of_the_two_is_a_new_issue(db):
    assert sc.settle(raw(320_000_000), db([NEW, OLD, NEW, NEW, OLD, NEW]), TODAY) == {}


def test_the_swapping_stays_visible_once_it_is_corrected(db):
    """The stored market caps are the corrected ones; what Yahoo gave is kept apart, so day 30 is corrected like day 1."""
    path = db([NEW, OLD, NEW, NEW, OLD, NEW])
    for k in range(30):
        date = str((pd.Timestamp(TODAY) + pd.Timedelta(days=k)).date())
        day = raw(OLD if k % 2 else NEW)
        sc.settle(day, path, date)
        assert day.loc["HART.V", "marketCap"] == pytest.approx(0.07 * NEW)
        conn = sqlite3.connect(path)
        conn.execute("INSERT INTO stock_snapshots VALUES ('HART.V', ?, 0.07, ?, NULL, NULL)", (date, float(day.loc["HART.V", "marketCap"])))
        conn.commit()
        conn.close()
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT count(*) FROM yahoo_share_counts WHERE shares < 2.1e8").fetchone()[0] == 15
    conn.close()


def test_rows_without_a_price_or_a_market_cap_are_left_to_the_other_checks(db):
    path = db([NEW, OLD, NEW, NEW, OLD, NEW])
    for frame in (raw(OLD, 0.0), pd.DataFrame({"regularMarketPrice": [0.07], "marketCap": [None]}, index=["HART.V"]),
                  pd.DataFrame({"regularMarketPrice": [0.07]}, index=["HART.V"])):
        assert sc.settle(frame, path, TODAY) == {}


def test_the_refresh_corrects_the_count_before_it_fills_gaps_and_scores():
    from pathlib import Path
    code = (Path(__file__).resolve().parent.parent / "scheduler" / "jobs.py").read_text(encoding="utf-8")
    assert code.index("settle_share_counts(raw_df") < code.index("fill_market_caps(raw_df") < code.index("compute_scores(raw_df")
