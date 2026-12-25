"""The page's composite and grade, as one function for today and for the day it is compared with (2026-12-25).

The page recomputes scores with the weights in the sidebar. It left out one rule of the daily refresh: a company worth
less than 10M (in the station's currency) is too small to rank and scores a flat 50. So the page and the database
disagreed on 255 Canadian micro caps, 115 of them shown as Buy, and "grade changes since last refresh" compared the
two with each other: 93 downgrades on 2026-12-24, 24 real ones. The ASX station had the same bug (fixed there 12-02).
"""
import pandas as pd

from data.scorer import (MICRO_FLOOR_MCAP, MICRO_FLOOR_SCORE, NOT_GRADED, apply_grade_rules, effective_weights, grade_label,
                         share_cutoffs, tradable_mask)
from scheduler.jobs import STALE_GRADE, STALE_SCORE_CAP

SUB = {"valuation": "score_valuation", "health": "score_health", "momentum": "score_momentum", "mining": "score_mining",
       "commodity": "score_commodity", "stage": "score_stage"}


def page_grade(frame: pd.DataFrame, weights: dict[str, float], coverage: dict[str, float]):
    """-> (frame with score_composite / grade / micro_cap, grade cutoffs, excluded factors, effective weights).
    `frame` needs the sub-scores, market_cap, avg_turnover, ticker and the stored grade (a halt found by the refresh
    stays a halt). `weights` must not sum to 0."""
    f = frame.copy()
    halted = f["grade"].astype(str).str.contains("Stale", na=False) if "grade" in f.columns else pd.Series(False, index=f.index)
    ew, excluded = effective_weights(dict(weights), coverage)
    score = sum((pd.to_numeric(f[col], errors="coerce").fillna(50) if factor == "mining" else f[col]) * ew[factor]
                if col in f.columns else 50 * ew[factor] for factor, col in SUB.items())
    score = (score / sum(weights.values())).round(1)
    mcap = pd.to_numeric(f["market_cap"], errors="coerce") if "market_cap" in f.columns else pd.Series(float("nan"), index=f.index)
    f["score_composite"] = score.where(~(mcap < MICRO_FLOOR_MCAP), MICRO_FLOOR_SCORE)
    # Grades by rank among tradable, graded names (data/scorer.py GRADE_SHARES; Sean 2026-11-17: micro caps do not set
    # the bar; halted names not counted either)
    ranked = ~halted & tradable_mask(f) & ~f["ticker"].isin(list(NOT_GRADED))
    cuts = share_cutoffs(f.loc[ranked, "score_composite"]) if ranked.any() else None
    f["grade"] = f["score_composite"].apply(lambda s: grade_label(s, cuts))
    f = apply_grade_rules(f, f["ticker"])                # micro caps ≤ Buy; physical / secondary not graded
    f.loc[halted, "score_composite"] = f.loc[halted, "score_composite"].clip(upper=STALE_SCORE_CAP)
    f.loc[halted, "grade"] = STALE_GRADE
    return f, cuts, excluded, ew
