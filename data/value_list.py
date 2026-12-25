"""The value list: companies that are cheap on at least two different measures (2026-12-25).

Only for looking: no score or grade is made or changed here. A company is on the list when
  - it is graded, not Avoid, and big and traded enough to buy (the scoring's own `tradable_mask`);
  - at least two of P/B, EV/EBITDA and P/CF are at least 10% below the median of its metal in this station, so a low
    P/B alone is not enough;
  - its valuation score is at least MIN_SCORE. That score also orders the list.

EV/EBITDA is left out where Yahoo's EV looks like it adds a debt in one currency to a market cap in another: what is on
top of the market cap should be about the net debt.
"""
import numpy as np
import pandas as pd

from data.scorer import tradable_mask

LIMIT = 30
MIN_SCORE = 60.0
CHEAP = 0.9                         # of the median
MIN_PEERS = 5                       # fewer names with a value than this: compared with the whole station
MEASURES = {"price_to_book": "市净率", "ev_ebitda": "EV/EBITDA", "p_cf": "市价/经营现金流"}
SKIP = "Avoid|Stale|Scale-break|实物持有|副上市"
EV_DEBT_RATIO = (0.85, 1.15)
PB_MAX = 1000                       # no company trades there: a rupiah price over a dollar book value (22 Jakarta names)
WEAK_HEALTH = 35.0


def _ev_in_doubt(df: pd.DataFrame) -> pd.Series:
    debt, cap = df["net_debt_m"] * 1e6, df["market_cap"]
    ratio = (df["enterprise_value"] - cap) / debt.where(debt != 0)
    return (debt.abs() > 0.05 * cap) & ~ratio.between(*EV_DEBT_RATIO)


def _medians(df: pd.DataFrame, col: str) -> pd.Series:
    metal = df["commodity"].fillna("").str.split("/").str[0]
    good = df[col].where(df[col] > 0)
    by = good.groupby(metal)
    return by.transform("median").where(by.transform("count") >= MIN_PEERS, good.median())


def _why(row: pd.Series) -> str:
    cheap = sorted((row[f"{c}_vs"], c) for c in MEASURES if row[f"{c}_vs"] <= CHEAP)
    text = "；".join(f"{MEASURES[c]} {row[c]:.2f}，比同类低 {(1 - vs) * 100:.0f}%" for vs, c in cheap)
    fcf = row.get("fcf_yield")
    if pd.notna(fcf) and fcf >= 5:
        text += f"；自由现金流收益率 {fcf:.0f}%"
    if pd.notna(row.get("score_health")) and row["score_health"] < WEAK_HEALTH:
        text += "；财务偏弱"
    return text


def value_list(df: pd.DataFrame, limit: int = LIMIT) -> pd.DataFrame:
    """`df`: one station's newest snapshot, one row per ticker. -> the list, cheapest first, with `why` in one line."""
    d = df.copy()
    num = [*MEASURES, "enterprise_value", "market_cap", "net_debt_m", "free_cf", "score_valuation", "score_health", "avg_turnover"]
    for c in num:
        d[c] = pd.to_numeric(d[c], errors="coerce") if c in d.columns else np.nan
    ranked = ~d["grade"].fillna("Stale").str.contains(SKIP) & tradable_mask(d)
    d.loc[_ev_in_doubt(d), "ev_ebitda"] = np.nan
    d.loc[d["price_to_book"] > PB_MAX, "price_to_book"] = np.nan
    pool = d[~d["grade"].fillna("Stale").str.contains("Stale|Scale-break|实物持有|副上市")]
    for c in MEASURES:
        d[f"{c}_vs"] = (d[c].where(d[c] > 0) / _medians(pool, c).reindex(d.index))
    d["n_cheap"] = sum((d[f"{c}_vs"] <= CHEAP).astype(int) for c in MEASURES)
    d["fcf_yield"] = d["free_cf"] / d["market_cap"] * 100
    out = d[ranked & (d["n_cheap"] >= 2) & (d["score_valuation"] >= MIN_SCORE)]
    out = out.sort_values(["score_valuation", "n_cheap"], ascending=False).head(limit)
    return out.assign(why=out.apply(_why, axis=1) if len(out) else pd.Series(dtype=str))
