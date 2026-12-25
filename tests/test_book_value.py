"""Yahoo swaps between the book value of the latest report and of the one before (2026-12-25)."""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from data import book_value as bv

SEP, DEC = 0.062, 0.039              # MMG.V: C$0.145 a share at P/B 2.34 and 3.72
TODAY = "2026-12-24"


def _day(ago):
    return str((pd.Timestamp(TODAY) - pd.Timedelta(days=ago)).date())


@pytest.fixture
def db(tmp_path):
    def make(values, price=0.145):
        path = str(tmp_path / "screener_ca.db")
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE stock_snapshots (ticker TEXT, snap_date TEXT, price REAL, price_to_book REAL)")
        conn.executemany("INSERT INTO stock_snapshots VALUES ('MMG.V', ?, ?, ?)",
                         [(_day(len(values) - i), price, price / v) for i, v in enumerate(values)])
        conn.commit()
        conn.close()
        return path
    return make


def raw(value, price=0.145):
    return pd.DataFrame({"regularMarketPrice": [price], "priceToBook": [price / value if value else None]}, index=["MMG.V"])


def used(day, price=0.145):
    return price / day.loc["MMG.V", "priceToBook"]


def test_the_report_before_is_replaced_by_the_latest(db):
    day = raw(SEP, 0.15)
    assert bv.settle(day, db([SEP] * 20 + [DEC, SEP, DEC, DEC]), TODAY) == {"MMG.V": (pytest.approx(0.15 / SEP), pytest.approx(0.15 / DEC))}
    assert used(day, 0.15) == pytest.approx(DEC)


def test_the_latest_report_stays(db):
    assert bv.settle(raw(DEC), db([SEP] * 20 + [DEC, SEP, DEC, SEP]), TODAY) == {}


def test_a_new_report_counts_from_the_first_day(db):
    assert bv.settle(raw(DEC), db([SEP] * 20), TODAY) == {}
    assert bv.current(0.050, [SEP] * 20 + [DEC, SEP, DEC, SEP]) == 0.050


@pytest.mark.parametrize("wrong_days", [1, 5, 9])
def test_a_wrong_answer_that_yahoo_takes_back_is_not_kept(wrong_days):
    assert bv.current(SEP, [SEP] * 20 + [DEC] * wrong_days) == SEP
    assert bv.current(SEP, [SEP] * 20 + [DEC] * wrong_days + [SEP]) == SEP


def test_a_value_yahoo_no_longer_gives_is_dropped():
    turns = [SEP] * 20 + [DEC, SEP, DEC, SEP, DEC]
    assert bv.current(SEP, turns + [SEP] * (bv.RECENT - 1)) == DEC
    assert bv.current(SEP, turns + [SEP] * bv.RECENT) == SEP


def test_of_two_values_in_turn_the_one_first_seen_later_is_the_newer():
    assert bv.current(DEC, [DEC, SEP, DEC, SEP]) == SEP
    assert bv.current(SEP, [DEC, SEP, DEC, SEP]) == SEP


def test_the_swapping_stays_visible_once_it_is_corrected(db):
    path = db([SEP] * 20 + [DEC, SEP, DEC])
    for k in range(20):
        date = str((pd.Timestamp(TODAY) + pd.Timedelta(days=k)).date())
        day = raw(DEC if k % 3 == 0 else SEP)
        bv.settle(day, path, date)
        assert used(day) == pytest.approx(DEC)
        conn = sqlite3.connect(path)
        conn.execute("INSERT INTO stock_snapshots VALUES ('MMG.V', ?, 0.145, ?)", (date, float(day.loc["MMG.V", "priceToBook"])))
        conn.commit()
        conn.close()


def test_rows_without_a_book_value_are_left_alone(db):
    path = db([SEP] * 20 + [DEC, SEP, DEC])
    assert bv.settle(raw(None), path, TODAY) == {}
    negative = raw(SEP)
    negative["priceToBook"] = -2.0
    assert bv.settle(negative, path, TODAY) == {}


def test_the_refresh_corrects_the_book_value_before_it_scores():
    code = (Path(__file__).resolve().parent.parent / "scheduler" / "jobs.py").read_text(encoding="utf-8")
    assert code.index("settle_book_values(raw_df") < code.index("compute_scores(raw_df")
