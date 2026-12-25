"""The 低估值名单 tab: cheap on at least two measures against the same metal, and nothing that cannot be bought."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data.value_list import LIMIT, value_list
from value_tab import table

BASE = dict(name="Peer", commodity="Gold", grade="🟠 Neutral", price=1.0, market_cap=1e9, enterprise_value=1.1e9, net_debt_m=100.0,
            price_to_book=2.0, ev_ebitda=8.0, p_cf=10.0, free_cf=1e7, score_valuation=50.0, score_health=60.0, avg_turnover=1e9)


def _df(*rows):
    peers = [dict(BASE, ticker=f"P{i}") for i in range(8)]
    return pd.DataFrame(peers + [dict(BASE, ticker=f"X{i}", score_valuation=80.0, **r) for i, r in enumerate(rows)])


def _listed(*rows):
    return list(value_list(_df(*rows))["ticker"])


def test_two_cheap_measures_are_needed():
    assert _listed(dict(price_to_book=0.5)) == []
    assert _listed(dict(price_to_book=0.5, p_cf=5.0)) == ["X0"]
    assert _listed(dict(price_to_book=0.5, p_cf=None, ev_ebitda=None)) == []


def test_a_hair_under_the_median_is_not_cheap():
    assert _listed(dict(price_to_book=0.5, p_cf=9.8)) == []


def test_a_negative_book_value_is_not_cheap():
    assert _listed(dict(price_to_book=-0.5, p_cf=5.0)) == []


def test_not_listed_when_it_cannot_be_bought_or_is_not_graded_here():
    cheap = dict(price_to_book=0.5, p_cf=5.0)
    for grade in ("🔴 Avoid", "⚪ Stale/Halted", "⚪ Scale-break", "⚪ 副上市", "⚪ 实物持有", None):
        assert _listed(dict(cheap, grade=grade)) == [], grade
    assert _listed(dict(cheap, market_cap=1e6, enterprise_value=1e6, net_debt_m=0.0)) == []
    assert _listed(dict(cheap, avg_turnover=10.0)) == []


def test_values_in_two_currencies_do_not_count():
    # Net debt of 100m sits in the EV as 2,000m: another currency.
    assert _listed(dict(price_to_book=0.5, ev_ebitda=4.0, enterprise_value=3e9)) == []
    assert _listed(dict(price_to_book=0.5, ev_ebitda=4.0)) == ["X0"]
    # A rupiah price over a dollar book value does not move the median the others are compared with.
    df = _df(*[dict(price_to_book=18000.0)] * 9, dict(price_to_book=2.1, p_cf=5.0))
    assert "X9" not in list(value_list(df)["ticker"])


def test_reason_names_the_cheapest_measure_first():
    why = value_list(_df(dict(price_to_book=1.0, p_cf=2.0, free_cf=2e8, score_health=20.0)))["why"].iloc[0]
    assert why == "市价/经营现金流 2.00，比同类低 80%；市净率 1.00，比同类低 50%；自由现金流收益率 20%；财务偏弱"


def test_a_metal_with_few_names_is_compared_with_the_station():
    assert _listed(dict(commodity="Tin", price_to_book=0.5, p_cf=5.0)) == ["X0"]


def test_at_most_thirty_best_score_first():
    rows = [dict(price_to_book=0.5, p_cf=5.0)] * 40
    df = _df(*rows)
    df.loc[df["ticker"] == "X39", "score_valuation"] = 99.0
    # So many cheap names would move the median itself: add as many ordinary peers.
    df = pd.concat([df, pd.DataFrame([dict(BASE, ticker=f"Q{i}") for i in range(60)])], ignore_index=True)
    v = value_list(df)
    assert len(v) == LIMIT and v["ticker"].iloc[0] == "X39"


def test_empty_table_keeps_its_columns():
    t = table(_df(), "C$")
    assert t.empty and "便宜在哪里" in t.columns
