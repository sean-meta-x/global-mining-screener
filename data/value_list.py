"""The value list: companies that are cheap on at least two different measures (2026-12-25).

Only for looking: no score or grade is made or changed here. A company is on the list when
  - it is graded, not Avoid, and big and traded enough to buy (the scoring's own `tradable_mask`);
  - at least two of P/B, EV/EBITDA and P/CF are at least 10% below the median of its metal in this station, so a low
    P/B alone is not enough;
  - its valuation score is at least MIN_SCORE. That score also orders the list.

What a measure needs before it counts:
  - EV is at least market cap plus net debt. Yahoo's own EV often leaves a foreign-currency debt unconverted; the larger
    of the two is used, so a doubtful EV can only make a company look dearer.
  - EBITDA and operating cash flow are not more than the revenue. More means an impairment written back, or the cash of a
    business since sold.
"""
import numpy as np
import pandas as pd

from data.scorer import tradable_mask

try:
    from config import FX_TO_USD
except ImportError:                 # ASX station: no P/B there needs it
    FX_TO_USD = 1.0

LIMIT = 30
MIN_SCORE = 60.0
CHEAP = 0.9                         # of the median
MIN_PEERS = 5                       # fewer names with a value than this: compared with the whole station
MEASURES = {"price_to_book": "市净率", "ev_ebitda": "EV/EBITDA", "p_cf": "市价/经营现金流"}
SKIP = "Avoid|Stale|Scale-break|实物持有|副上市"
PB_MAX = 1000                       # no company trades there: a rupiah price over a dollar book value (22 Jakarta names)


def _usable(d: pd.DataFrame) -> pd.DataFrame:
    """The three measures, each blank where it cannot be trusted."""
    ev, sales = d["enterprise_value"], d["revenue"]
    ebitda = ev / d["ev_ebitda"]
    ev = pd.concat([ev, d["market_cap"] + d["net_debt_m"] * 1e6], axis=1).max(axis=1)
    return pd.DataFrame({
        "price_to_book": d["price_to_book"].where(d["price_to_book"] <= PB_MAX, d["price_to_book"] * FX_TO_USD),
        "ev_ebitda": (ev / ebitda).where((ebitda > 0) & (ebitda <= sales) & (ev > 0)),
        "p_cf": d["p_cf"].where((d["operating_cf"] > 0) & (d["operating_cf"] <= sales)),
    })


def _medians(df: pd.DataFrame, col: str) -> tuple[pd.Series, pd.Series]:
    """-> what each company is compared with, and whether that is its own metal (else the whole station)."""
    metal = df["commodity"].fillna("").str.split("/").str[0]
    good = df[col].where(df[col] > 0)
    by = good.groupby(metal)
    own = by.transform("count") >= MIN_PEERS
    return by.transform("median").where(own, good.median()), own


def _why(row: pd.Series) -> str:
    cheap = sorted((row[f"{c}_vs"], c) for c in MEASURES if row[f"{c}_vs"] <= CHEAP)
    text = "；".join(f"{MEASURES[c]} {row[c]:.2f}，比{'同类' if row[f'{c}_own'] else '全站'}低 {(1 - vs) * 100:.0f}%" for vs, c in cheap)
    ocf, fcf = row["operating_cf"], row["free_cf"]
    if 0 < fcf <= ocf and fcf / row["market_cap"] >= 0.05:
        text += f"；自由现金流收益率 {fcf / row['market_cap'] * 100:.0f}%"
    return text


def _watch(row: pd.Series) -> str:
    """What the cheap measures do not show, from the same snapshot."""
    out = []
    if row["profit_margins"] < 0:
        out.append("最近一年亏损")
    if row["operating_cf"] < 0:
        out.append("经营现金流为负")
    elif row["free_cf"] < 0:
        out.append("自由现金流为负")
    if row["net_debt_m"] * 1e6 > row["market_cap"]:
        out.append("净债务比市值大")
    if row["current_ratio"] < 1:
        out.append("短期债比流动资产多")
    missing = [MEASURES[c] for c in MEASURES if not row[c] > 0]
    if missing:
        out.append("缺" + "、".join(missing))
    return "；".join(out)


def value_list(df: pd.DataFrame, limit: int = LIMIT) -> pd.DataFrame:
    """`df`: one station's newest snapshot, one row per ticker.
    -> the list, cheapest first, with `why` (what is cheap) and `watch` (what to look out for)."""
    d = df.copy()
    for c in [*MEASURES, "enterprise_value", "market_cap", "net_debt_m", "revenue", "operating_cf", "free_cf", "profit_margins",
              "current_ratio", "score_valuation", "avg_turnover"]:
        d[c] = pd.to_numeric(d[c], errors="coerce") if c in d.columns else np.nan
    d[[*MEASURES]] = _usable(d)
    grade = d["grade"].fillna("Stale")
    pool = d[~grade.str.contains("Stale|Scale-break|实物持有|副上市")]
    for c in MEASURES:
        median, own = _medians(pool, c)
        d[f"{c}_vs"] = d[c].where(d[c] > 0) / median.reindex(d.index)
        d[f"{c}_own"] = own.reindex(d.index, fill_value=False)
    d["n_cheap"] = sum((d[f"{c}_vs"] <= CHEAP).astype(int) for c in MEASURES)
    out = d[~grade.str.contains(SKIP) & tradable_mask(d) & (d["n_cheap"] >= 2) & (d["score_valuation"] >= MIN_SCORE)]
    out = out.sort_values(["score_valuation", "n_cheap"], ascending=False).head(limit)
    text = lambda f: [f(r) for _, r in out.iterrows()]
    return out.assign(why=text(_why), watch=text(_watch))
