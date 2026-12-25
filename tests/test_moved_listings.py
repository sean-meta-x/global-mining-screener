"""A company that changes exchange must stay on the station (2026-12-25: Santacruz Silver missing for three months)."""
import datetime as dt
import importlib
import os
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import moved_listings as ml  # noqa: E402

TODAY = dt.date(2026, 12, 25)
FRESH = int(dt.datetime(2026, 12, 24, 21, tzinfo=dt.timezone.utc).timestamp())
OLD = int(dt.datetime(2026, 9, 18, 21, tzinfo=dt.timezone.utc).timestamp())


def _station(market):
    os.environ["MARKET"] = market
    import config
    importlib.reload(config)
    import data.universe as u
    return importlib.reload(u)


@pytest.fixture(autouse=True)
def _back_to_ca():
    yield
    _station("ca")


@pytest.fixture
def db(tmp_path):
    def make(rows, market="ca", days=12):
        conn = sqlite3.connect(tmp_path / f"screener_{market}.db")
        conn.execute("CREATE TABLE stock_snapshots (ticker TEXT, name TEXT, snap_date TEXT, price REAL, market_cap REAL, currency TEXT)")
        for ticker, price, cap, moving in rows:
            for i in range(days):
                day = str(TODAY - dt.timedelta(days=i + 1))
                conn.execute("INSERT INTO stock_snapshots VALUES (?,?,?,?,?,?)",
                             (ticker, ticker, day, price * (1 + i / 100 if moving else 1), cap, "CAD"))
        conn.commit()
        conn.close()
        return tmp_path
    return make


def _run(root, prices):
    asked = []

    def history(symbol):
        asked.append(symbol)
        return prices.get(symbol, [])
    report = root / "moved.md"
    assert ml.main(history, TODAY, root, report) == 0
    return report.read_text(encoding="utf-8"), asked


def test_moved_codes_replace_the_old_ones_and_keep_their_source():
    u = _station("ca")
    meta = u.get_ticker_meta()
    for old, new in u._review.MOVED["ca"].items():
        assert old not in meta and new in meta, old
        assert u.UNIVERSE_SRC[new] == u.UNIVERSE_SRC[old], old
    assert len(meta) == len(u.MINING_UNIVERSE)                  # no code twice


def test_a_move_does_not_duplicate_a_code_the_list_already_has(monkeypatch):
    from data import universe_review as r
    monkeypatch.setattr(r, "MOVED", {"ca": {"A.V": "A.TO"}})
    rows = [("A.V", "A", "Gold", "Producer"), ("A.TO", "A", "Gold", "Producer"), ("B.V", "B", "Gold", "Producer")]
    assert [t for t, *_ in r.apply(rows, "ca") if t[0] in "AB" and len(t) < 5] == ["A.TO", "B.V"]


def test_every_secondary_listing_points_to_a_company_its_station_has():
    from data import universe_review as r
    have = {m: set(_station(m).get_ticker_meta()) for m in ("ca", "us", "uk", "za", "id", "hk", "cn")}
    lost = [f"{m}:{t} -> {st}:{primary}" for m, d in r.SECONDARY.items() for t, (st, primary) in d.items()
            if t in have[m] and st != "au" and primary not in have[st]]
    assert lost == []                                          # else the company is graded nowhere (NovaGold)


def test_frozen_name_with_a_fresh_sibling_is_reported_as_moved(db):
    text, asked = _run(db([("SCZ.V", 12.66, 1.2e9, False), ("OK.V", 5.0, 1e9, True)]), {"SCZ.TO": [(FRESH, 13.1)]})
    assert "| ca | SCZ.V | SCZ.TO |" in text and asked == ["SCZ.TO"]          # a moving price is never looked up


@pytest.mark.parametrize("prices", [
    {"X.TO": [(OLD, 10.0)]},                                   # the sibling does not trade either
    {"X.TO": [(FRESH, 90.0)]},                                 # another company with the same letters
    {},                                                        # Yahoo knows no sibling
])
def test_no_move_is_claimed_without_a_fresh_price_near_the_old_one(db, prices):
    text, _ = _run(db([("X.V", 10.0, 1e9, False)]), prices)
    moved, still = text.split("## 还停着")
    assert "X.V" not in moved and "| ca | X.V |" in still


def test_a_sibling_the_station_already_has_is_another_company(db):
    text, asked = _run(db([("Y.V", 1.0, 1e9, False), ("Y.TO", 1.1, 1e9, True)]), {"Y.TO": [(FRESH, 1.1)]})
    assert "Y.TO" not in asked and "| Y.V | Y.TO |" not in text


def test_siblings_of_a_nex_code():
    assert ml.siblings("AGH-H.V", "ca") == ["AGH.TO", "AGH.V", "AGH.CN", "AGH.NE"]


def test_the_probe_limit_drops_the_smallest_and_says_so(db, monkeypatch):
    monkeypatch.setattr(ml, "MAX_PROBES", 3)
    text, asked = _run(db([("BIG.V", 1.0, 2e9, False), ("SMALL.V", 1.0, 1e9, False)]), {})
    assert {a.split(".")[0] for a in asked} == {"BIG"} and "这次没查" in text
