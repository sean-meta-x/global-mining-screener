"""A price is frozen for so many trading days; a weekend is not trading (2026-12-25)."""
import datetime as dt

import pytest
from sqlalchemy import create_engine, text

from scheduler import jobs

FRIDAY = dt.date(2026, 12, 18)


@pytest.fixture
def station(tmp_path, monkeypatch):
    """A station of 30 companies whose prices move on weekdays, and FLAT, whose price is set by the test."""
    import data.database as database
    engine = create_engine(f"sqlite:///{tmp_path / 'station.db'}")
    monkeypatch.setattr(database, "_engine", lambda: engine)

    def make(last, flat_since, turnover=500.0, holidays=(), names=30):
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE stock_snapshots (ticker TEXT, snap_date TEXT, price FLOAT, avg_turnover FLOAT, "
                              "score_composite FLOAT, grade TEXT, UNIQUE (ticker, snap_date))"))
            level = 1.0
            day = last - dt.timedelta(days=45)
            while day <= last:
                if day.weekday() < 5 and day not in holidays:
                    level += 0.01
                own = level if day < flat_since else 5.0
                rows = [(f"T{i}", level + i) for i in range(names)] + [("FLAT", own)]
                for t, p in rows:
                    conn.execute(text("INSERT INTO stock_snapshots VALUES (:t, :d, :p, :v, 80, 'Buy')"),
                                 {"t": t, "d": str(day), "p": p, "v": turnover if t == "FLAT" else 1e6})
                day += dt.timedelta(days=1)
        return jobs.apply_stale_price_penalty(last)
    return make


@pytest.mark.parametrize("days_after", [1, 2, 3])
def test_flat_since_thursday_is_not_frozen_after_a_weekend(station, days_after):
    """Saturday, Sunday and Monday: two, two and three trading days."""
    assert station(FRIDAY + dt.timedelta(days=days_after), flat_since=dt.date(2026, 12, 17)) == []


def test_five_trading_days_without_a_trade_are_frozen(station):
    assert station(dt.date(2026, 12, 23), flat_since=dt.date(2026, 12, 17)) == ["FLAT"]


def test_the_mark_stays_over_the_weekend(station):
    assert station(dt.date(2026, 12, 20), flat_since=dt.date(2026, 12, 14)) == ["FLAT"]


def test_a_traded_name_needs_ten_trading_days(station):
    """12-07 to 12-18 are ten."""
    assert station(FRIDAY, flat_since=dt.date(2026, 12, 7), turnover=80_000.0) == ["FLAT"]


def test_a_traded_name_flat_for_nine_trading_days_is_left_alone(station):
    assert station(dt.date(2026, 12, 20), flat_since=dt.date(2026, 12, 8), turnover=80_000.0) == []


def test_a_long_holiday_does_not_mark_the_whole_station(station):
    """The Spring Festival: nine days without trading and the last trading day before make ten equal prices."""
    closed = [dt.date(2027, 2, 5) + dt.timedelta(days=k) for k in range(9)]
    assert station(closed[-1], flat_since=dt.date(2027, 2, 3), turnover=5e7, holidays=closed) == []


def test_a_station_too_small_to_tell_counts_every_snapshot(station):
    assert station(dt.date(2026, 12, 21), flat_since=dt.date(2026, 12, 17), names=5) == ["FLAT"]
