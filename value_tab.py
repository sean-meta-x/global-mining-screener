"""The 低估值名单 tab. What gets on the list is decided in data/value_list.py."""
import pandas as pd
import streamlit as st

from data.value_list import LIMIT, value_list


def table(df: pd.DataFrame, currency: str) -> pd.DataFrame:
    v = value_list(df)
    return pd.DataFrame({
        "公司": v["name"].fillna(v["ticker"]).str.title().where(v["name"].fillna("").str.isupper(), v["name"]),
        "代码": v["ticker"],
        "金属": v["commodity"],
        "便宜在哪里": v["why"],
        "要留意": v["watch"],
        "估值分": v["score_valuation"].round(0),
        "评级": v["grade"],
        f"股价 {currency}": v["price"],
        f"市值 {currency} 百万": (v["market_cap"] / 1e6).round(0),
    }).reset_index(drop=True)


def render(df: pd.DataFrame, currency: str) -> None:
    t = table(df, currency)
    st.markdown(f"#### 低估值名单 · {len(t)} 家")
    if t.empty:
        st.info("今天没有公司同时在两项估值上比同类便宜。")
        return
    st.caption(f"市净率、EV/EBITDA、市价/经营现金流三项里，至少两项比本站同类金属的中位数低 10% 以上；同类不到 5 家的，和全站比。按估值分从高到低排，最多 {LIMIT} 家。"
               "停牌、评级为 Avoid、成交太少和在别的站评级的公司不列。")
    t.index += 1
    st.dataframe(t, width="stretch", height=min(1120, 38 + 35 * len(t)),
                 column_config={"公司": st.column_config.TextColumn(pinned=True),
                                "便宜在哪里": st.column_config.TextColumn(width="large"),
                                "要留意": st.column_config.TextColumn(width="medium"),
                                "估值分": st.column_config.NumberColumn(format="%d")})
