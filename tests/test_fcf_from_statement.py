"""Free cash flow = operating cash flow - capital expenditure, from the same cash-flow statement period.

Yahoo's quoteSummary financialData.freeCashflow is computed on a different basis from financialData.operatingCashflow
and can be larger than it (e.g. ALOY: OCF -26.3M, "FCF" +72.1M), which is impossible for OCF - capex. The fetcher now
takes both inputs from Yahoo's fundamentals-timeseries cash-flow statement and computes FCF itself, in this order:
  1. trailing (TTM) OCF and capex with the same asOfDate;
  2. else the four latest consecutive quarters that have both, summed;
  3. else the latest fiscal year that has both.
Every basis must be no older than about 18 months (a TTM dated 2022 is skipped). A statement in another currency is
converted to financialCurrency with the same FX helper; without a rate the value is missing.
Capex is an outflow whatever its sign in the data: FCF = OCF - |capex|. If none of these exist, or no FX rate is
available, free cash flow is missing (None); Yahoo's own freeCashflow is never used.
No network: the Yahoo calls are replaced."""
import datetime as dt

import pytest

from data import fetcher

TODAY = dt.date(2026, 12, 29)


def _s(**kw):
    """series in the shape get_cashflow_series returns: {type: [(asOfDate, value)]}, plus currency."""
    out = {k: v for k, v in kw.items() if k != "currency"}
    out["currency"] = kw.get("currency", "USD")
    return out


def test_ttm_wins_when_both_trailing_values_share_a_date():
    s = _s(trailingOperatingCashFlow=[("2026-09-30", 1000.0)], trailingCapitalExpenditure=[("2026-09-30", -300.0)],
           quarterlyOperatingCashFlow=[("2026-09-30", 1.0)], quarterlyCapitalExpenditure=[("2026-09-30", -1.0)])
    assert fetcher.statement_fcf(s, TODAY) == (700.0, "ttm 2026-09-30")


def test_four_consecutive_quarters_are_summed_when_there_is_no_ttm():
    q = ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
    s = _s(trailingOperatingCashFlow=[("2026-06-30", 999.0)], trailingCapitalExpenditure=[("2026-09-30", -1.0)],
           quarterlyOperatingCashFlow=[(d, 100.0) for d in q], quarterlyCapitalExpenditure=[(d, -30.0) for d in q])
    assert fetcher.statement_fcf(s, TODAY) == (280.0, "4q 2026-09-30")       # 400 - 120; TTM dates differ


def test_a_gap_in_the_quarters_is_not_bridged_and_old_annuals_are_not_used():
    # ALOY-like: 2025-12-31 missing in both series, no annual figures
    s = _s(quarterlyOperatingCashFlow=[("2025-09-30", -1929000.0), ("2026-03-31", -10550000.0),
                                       ("2026-06-30", -7170000.0), ("2026-09-30", -5711000.0)],
           quarterlyCapitalExpenditure=[("2025-09-30", -43000.0), ("2026-03-31", -2000.0),
                                        ("2026-06-30", -8392000.0), ("2026-09-30", -464000.0)])
    fcf, why = fetcher.statement_fcf(s, TODAY)
    assert fcf is None and "missing" in why
    old = _s(annualOperatingCashFlow=[("2023-12-31", 238.0)], annualCapitalExpenditure=[("2023-12-31", -100.0)])
    assert fetcher.statement_fcf(old, TODAY)[0] is None                     # older than 18 months


def test_the_latest_recent_fiscal_year_is_the_last_resort():
    s = _s(annualOperatingCashFlow=[("2024-12-31", 50.0), ("2025-12-31", 80.0)],
           annualCapitalExpenditure=[("2024-12-31", -10.0), ("2025-12-31", -20.0)])
    assert fetcher.statement_fcf(s, TODAY) == (60.0, "fy 2025-12-31")


def test_capex_is_an_outflow_whatever_its_sign():
    pos = _s(trailingOperatingCashFlow=[("2026-09-30", 100.0)], trailingCapitalExpenditure=[("2026-09-30", 40.0)])
    assert fetcher.statement_fcf(pos, TODAY)[0] == 60.0
    zero = _s(trailingOperatingCashFlow=[("2026-09-30", 100.0)], trailingCapitalExpenditure=[("2026-09-30", 0.0)])
    assert fetcher.statement_fcf(zero, TODAY)[0] == 100.0


def test_fcf_never_exceeds_ocf_and_nothing_means_missing():
    assert fetcher.statement_fcf(_s(), TODAY) == (None, "missing: no aligned OCF and capex in the cash-flow statement")
    s = _s(trailingOperatingCashFlow=[("2026-09-30", -26.0)], trailingCapitalExpenditure=[("2026-09-30", -5.0)])
    fcf, _ = fetcher.statement_fcf(s, TODAY)
    assert fcf == -31.0 and fcf <= -26.0


def test_the_batch_fetch_uses_the_statement_and_never_yahoos_freecashflow(monkeypatch):
    info = {"ALOY": dict(operatingCashflow=-26313000.0, freeCashflow=72133504.0, currency="USD", financialCurrency="USD",
                         marketCap=353331712.0),
            "BVN": dict(operatingCashflow=1372881024.0, freeCashflow=407102752.0, currency="USD", financialCurrency="USD")}
    series = {"ALOY": _s(),                                                  # nothing usable
              "BVN": _s(trailingOperatingCashFlow=[("2026-09-30", 1300.0)],
                        trailingCapitalExpenditure=[("2026-09-30", -500.0)])}
    monkeypatch.setattr(fetcher, "get_info", lambda tk: dict(info[tk]))
    monkeypatch.setattr(fetcher, "get_cashflow_series", lambda tk: series[tk])
    monkeypatch.setattr(fetcher, "FETCH_DELAY", 0)
    monkeypatch.setattr(fetcher.time, "sleep", lambda s: None)
    out = fetcher._fetch_info_batch(["ALOY", "BVN"])
    assert out["ALOY"]["freeCashflow"] is None and out["ALOY"]["operatingCashflow"] == -26313000.0
    assert out["BVN"]["freeCashflow"] == 800.0
    assert out["ALOY"]["fcfBasis"].startswith("missing") and out["BVN"]["fcfBasis"] == "ttm 2026-09-30"


def test_a_stale_ttm_is_not_used_and_the_next_basis_is_tried():
    s = _s(trailingOperatingCashFlow=[("2022-09-30", 100.0)], trailingCapitalExpenditure=[("2022-09-30", -10.0)],
           annualOperatingCashFlow=[("2025-12-31", 80.0)], annualCapitalExpenditure=[("2025-12-31", -20.0)])
    assert fetcher.statement_fcf(s, TODAY) == (60.0, "fy 2025-12-31")              # LAR-like: TTM dated 2022
    only_old = _s(trailingOperatingCashFlow=[("2022-09-30", 100.0)], trailingCapitalExpenditure=[("2022-09-30", -10.0)])
    assert fetcher.statement_fcf(only_old, TODAY)[0] is None
    old_q = ["2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31"]
    stale = _s(quarterlyOperatingCashFlow=[(d, 10.0) for d in old_q], quarterlyCapitalExpenditure=[(d, -1.0) for d in old_q])
    assert fetcher.statement_fcf(stale, TODAY)[0] is None


def test_a_statement_in_another_currency_is_converted_to_the_financial_currency(monkeypatch):
    s = _s(trailingOperatingCashFlow=[("2026-09-30", 100.0)], trailingCapitalExpenditure=[("2026-09-30", -10.0)],
           currency="AUD")
    monkeypatch.setattr(fetcher, "get_info", lambda tk: dict(freeCashflow=5.0, currency="USD", financialCurrency="USD"))
    monkeypatch.setattr(fetcher, "get_cashflow_series", lambda tk: s)
    monkeypatch.setattr(fetcher, "_fx_rate", lambda a, b: 0.65 if (a, b) == ("AUD", "USD") else None)
    monkeypatch.setattr(fetcher, "FETCH_DELAY", 0)
    monkeypatch.setattr(fetcher.time, "sleep", lambda s: None)
    out = fetcher._fetch_info_batch(["X"])
    assert out["X"]["freeCashflow"] == pytest.approx(90.0 * 0.65) and "AUD→USD" in out["X"]["fcfBasis"]


def test_no_fx_rate_for_the_statement_currency_means_missing(monkeypatch):
    s = _s(trailingOperatingCashFlow=[("2026-09-30", 100.0)], trailingCapitalExpenditure=[("2026-09-30", -10.0)],
           currency="CAD")
    monkeypatch.setattr(fetcher, "get_info", lambda tk: dict(freeCashflow=5.0, currency="USD", financialCurrency="USD"))
    monkeypatch.setattr(fetcher, "get_cashflow_series", lambda tk: s)
    monkeypatch.setattr(fetcher, "_fx_rate", lambda a, b: None)
    monkeypatch.setattr(fetcher, "FETCH_DELAY", 0)
    monkeypatch.setattr(fetcher.time, "sleep", lambda s: None)
    out = fetcher._fetch_info_batch(["X"])
    assert out["X"]["freeCashflow"] is None and "currency" in out["X"]["fcfBasis"]


# ── fcf_fill (2026-12-29): the statement's own FreeCashFlow series as a same-period fallback ─────────────────────


def test_bvn_like_ttm_without_ocf_uses_the_statement_fcf_of_that_period():
    s = _s(trailingCapitalExpenditure=[("2024-12-31", -337.7), ("2026-09-30", -514.0)],
           trailingFreeCashFlow=[("2024-12-31", 148.3), ("2026-09-30", 858.9)],
           annualFreeCashFlow=[("2025-12-31", 104.3)], annualCapitalExpenditure=[("2025-12-31", -473.0)])
    assert fetcher.statement_fcf(s, TODAY) == (858.9, "ttm 2026-09-30 statement-fcf")


def test_nrp_like_fcf_equal_to_ocf_without_capex_is_accepted():
    s = _s(trailingOperatingCashFlow=[("2026-09-30", 162.7)], trailingFreeCashFlow=[("2026-09-30", 162.7)])
    assert fetcher.statement_fcf(s, TODAY) == (162.7, "ttm 2026-09-30 statement-fcf")


def test_lar_like_newer_ttm_fcf_beats_a_stale_pair_and_the_fiscal_year():
    s = _s(trailingOperatingCashFlow=[("2022-09-30", -67.4), ("2026-09-30", -24.8)],
           trailingCapitalExpenditure=[("2022-09-30", -6.4)],
           trailingFreeCashFlow=[("2022-09-30", -73.8), ("2026-09-30", -25.1)],
           annualOperatingCashFlow=[("2025-12-31", -30.0)], annualCapitalExpenditure=[("2025-12-31", -0.2)])
    assert fetcher.statement_fcf(s, TODAY) == (-25.1, "ttm 2026-09-30 statement-fcf")


def test_a_pair_wins_over_the_fcf_series_in_the_same_period():
    s = _s(trailingOperatingCashFlow=[("2026-09-30", 100.0)], trailingCapitalExpenditure=[("2026-09-30", -30.0)],
           trailingFreeCashFlow=[("2026-09-30", 65.0)])
    assert fetcher.statement_fcf(s, TODAY) == (70.0, "ttm 2026-09-30")


def test_a_statement_fcf_above_the_same_period_ocf_is_rejected_and_the_next_basis_is_tried():
    s = _s(trailingOperatingCashFlow=[("2026-09-30", 100.0)], trailingFreeCashFlow=[("2026-09-30", 120.0)],
           annualOperatingCashFlow=[("2025-12-31", 80.0)], annualCapitalExpenditure=[("2025-12-31", -20.0)])
    assert fetcher.statement_fcf(s, TODAY) == (60.0, "fy 2025-12-31")
    only = _s(trailingOperatingCashFlow=[("2026-09-30", 100.0)], trailingFreeCashFlow=[("2026-09-30", 120.0)])
    assert fetcher.statement_fcf(only, TODAY)[0] is None


def test_a_stale_statement_fcf_is_not_used():
    s = _s(trailingFreeCashFlow=[("2024-12-31", 148.3)])
    assert fetcher.statement_fcf(s, TODAY)[0] is None


def test_quarters_mix_pairs_and_statement_fcf_per_quarter():
    q = ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
    s = _s(quarterlyOperatingCashFlow=[(d, 100.0) for d in q[1:]], quarterlyCapitalExpenditure=[(d, -30.0) for d in q[1:]],
           quarterlyFreeCashFlow=[(q[0], 50.0)])
    assert fetcher.statement_fcf(s, TODAY) == (260.0, "4q 2026-09-30 statement-fcf x1")   # 50 + 3 × 70


def test_aloy_like_gap_stays_missing_even_with_fcf_series():
    s = _s(quarterlyOperatingCashFlow=[("2025-06-30", -0.3), ("2025-09-30", -1.9), ("2026-03-31", -10.6),
                                       ("2026-06-30", -7.2), ("2026-09-30", -5.7)],
           quarterlyCapitalExpenditure=[("2025-09-30", -0.04), ("2026-03-31", -0.002), ("2026-06-30", -8.4),
                                        ("2026-09-30", -0.46)],
           quarterlyFreeCashFlow=[("2025-06-30", -0.4), ("2025-09-30", -2.0), ("2026-03-31", -10.6),
                                  ("2026-06-30", -15.6), ("2026-09-30", -6.2)])
    assert fetcher.statement_fcf(s, TODAY)[0] is None


def test_the_three_fcf_series_come_in_the_same_single_request(monkeypatch):
    from data import yahoo_client as yc
    calls = []

    class R:
        status_code = 200

        def json(self):
            return {"timeseries": {"result": [
                {"meta": {"type": ["trailingFreeCashFlow"]},
                 "trailingFreeCashFlow": [{"asOfDate": "2026-09-30", "currencyCode": "USD", "reportedValue": {"raw": 5.0}}]}]}}

    class Sess:
        def get(self, url, timeout=None):
            calls.append(url)
            return R()

    monkeypatch.setattr(yc, "_session", lambda: Sess())
    out = yc.get_cashflow_series("X")
    assert len(calls) == 1
    for t in ("trailingFreeCashFlow", "quarterlyFreeCashFlow", "annualFreeCashFlow", "trailingOperatingCashFlow"):
        assert t in calls[0]
    assert out["trailingFreeCashFlow"] == [("2026-09-30", 5.0)] and out["currency"] == "USD"


def test_the_refresh_reports_the_missing_share_and_warns_when_it_is_high(caplog):
    low = {f"T{i}": {"fcfBasis": "ttm 2026-09-30"} for i in range(9)} | {"M": {"fcfBasis": "missing: x"}, "E": {}}
    n_miss, n, share, warn = fetcher.fcf_missing_summary(low)
    assert (n_miss, n, warn) == (1, 10, False) and share == pytest.approx(0.1)          # {} (no info) is not counted
    high = {f"M{i}": {"fcfBasis": "missing: x"} for i in range(8)} | {"T": {"fcfBasis": "fy 2025-12-31"}}
    with caplog.at_level("WARNING"):
        assert fetcher.fcf_missing_summary(high)[3] is True
    assert any("free cash flow missing" in r.getMessage() for r in caplog.records if r.levelname == "WARNING")


def test_the_batch_fetch_calls_the_missing_share_summary(monkeypatch):
    seen = []
    monkeypatch.setattr(fetcher, "get_info", lambda tk: dict(operatingCashflow=1.0, currency="USD", financialCurrency="USD"))
    monkeypatch.setattr(fetcher, "get_cashflow_series", lambda tk: _s())
    monkeypatch.setattr(fetcher, "fcf_missing_summary", lambda res: seen.append(len(res)) or (0, 0, 0.0, False))
    monkeypatch.setattr(fetcher, "FETCH_DELAY", 0)
    monkeypatch.setattr(fetcher.time, "sleep", lambda s: None)
    fetcher._fetch_info_batch(["A", "B"])
    assert seen == [2]
