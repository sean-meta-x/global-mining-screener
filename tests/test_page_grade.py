"""The page grades like the refresh, and compares a day with the day before by the same rule (2026-12-25)."""
import pandas as pd
import pytest

import grading
from data import scorer

W = {"valuation": 50, "health": 50, "momentum": 0, "mining": 0, "commodity": 0, "stage": 0}
COV = {k: 1.0 for k in W}


def frame(rows):
    """rows: (ticker, valuation, health, market cap, stored grade)"""
    return pd.DataFrame([dict(ticker=t, score_valuation=v, score_health=h, score_momentum=50, score_mining=None, score_commodity=50,
                              score_stage=50, market_cap=mc, avg_turnover=1e6, price=1.0, grade=g) for t, v, h, mc, g in rows])


@pytest.fixture
def day():
    return frame([(f"T{i:02d}", 90 - i, 90 - i, 1e9, "🟡 Watch") for i in range(40)]
                 + [("TINY", 95, 95, 5e6, "🟠 Neutral"), ("HALT", 95, 95, 1e9, "⏸️ Stale/Halted")])


def test_a_company_too_small_to_rank_scores_50_on_the_page_too(day):
    out = grading.page_grade(day, W, COV)[0].set_index("ticker")
    assert out.loc["TINY", "score_composite"] == scorer.MICRO_FLOOR_SCORE
    assert "Buy" not in out.loc["TINY", "grade"]
    assert out.loc["T00", "score_composite"] == 90.0 and out.loc["T00", "grade"] == "🟢 Strong Buy"


def test_a_halt_stays_a_halt_whatever_the_weights(day):
    out = grading.page_grade(day, {**W, "health": 0}, COV)[0].set_index("ticker")
    assert out.loc["HALT", "grade"] == "⏸️ Stale/Halted" and out.loc["HALT", "score_composite"] == 40.0


def test_the_page_agrees_with_the_grades_the_refresh_stores():
    raw = pd.DataFrame({"marketCap": [1e9 - i * 2.4e7 for i in range(40)] + [5e6], "avg_turnover": 1e6, "price": 1.0,
                        "enterpriseValue": 1e9, "ebitda": [1e8 + i * 1e7 for i in range(41)], "totalRevenue": 3e8, "totalCash": 1e8,
                        "totalDebt": [i * 1e7 for i in range(41)], "operatingCashflow": [5e7 + i * 5e6 for i in range(41)],
                        "priceToBook": [0.5 + i / 20 for i in range(41)], "currentRatio": 2.0}, index=[f"T{i:02d}" for i in range(41)])
    stored = scorer.compute_scores(raw, {t: dict(name=t, commodity="Gold", stage="Producer") for t in raw.index})
    day = stored.rename(columns={"marketCap": "market_cap"}).rename_axis("ticker").reset_index()
    page = grading.page_grade(day, scorer.SCORE_WEIGHTS, scorer.factor_coverage(day))[0]
    assert page["grade"].tolist() == day["grade"].tolist()
    assert page["score_composite"].tolist() == day["score_composite"].tolist()
    assert page["score_composite"].iloc[-1] == 50.0


def test_an_unchanged_day_shows_no_grade_change(day):
    a, b = (grading.page_grade(d, W, COV)[0] for d in (day, day.assign(grade="🟠 Neutral").assign(
        grade=lambda d: d["grade"].where(d["ticker"] != "HALT", "⏸️ Stale/Halted"))))
    assert a["grade"].tolist() == b["grade"].tolist()


def test_the_alert_bar_counts_only_moves_between_the_five_grades():
    from pathlib import Path
    src = (Path(__file__).parent.parent / "app.py").read_text(encoding="utf-8")
    bar = src[src.index("Grade-transition alert bar"):src.index("Top movers since last refresh")]
    assert bar.count("df[_graded_both &") == 3 and "newly halted" in bar
