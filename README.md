# Global Mining Stock Screener

Multi-market mining stock undervaluation screener (Streamlit). One codebase,
one deployment per market — the market is selected with the `MARKET` env var.

| Market | Code | Universe | Exchanges |
|---|---|---|---|
| Canada | `ca` | ~1,456 | TSX · TSXV · CSE |
| United States | `us` | ~274 | NYSE · NASDAQ |
| United Kingdom | `uk` | ~154 | LSE · AIM |
| South Africa | `za` | ~36 | JSE |
| Indonesia | `id` | ~56 | IDX |
| Hong Kong | `hk` | ~78 | HKEX |
| China A-shares | `cn` | ~165 | SSE · SZSE |

Sister project: the (private) Australia screener this codebase derives from.

## How it works

- **Universe**: full Yahoo-screener sweep of every Basic Materials mining
  industry per region (`scripts/build_universe.py`), merged with hand-curated
  lists (`scripts/merge_curated.py`). Curated rows carry trusted
  commodity/stage labels; screen-sourced rows get revenue-based stage
  refinement during the daily refresh.
- **Scoring**: multi-factor undervaluation score (valuation 30%, balance-sheet
  health 20%, momentum 15%, mining metrics 25%, commodity outlook 5%, stage 5%).
- **Refresh**: GitHub Actions daily at 21:30 UTC (matrix over all markets).
  The databases are **not in git**: each `screener_{market}.db` is an asset of
  the private `db-latest` release. A job downloads its DB, refreshes it and
  uploads it back (plus a `weekly_` copy on Sundays). The apps download
  their DB at start and re-check every 30 minutes (`data/release_db.py`).
  A new market needs its first DB uploaded by hand.
- **Optional CIQ overlay**: drop a `spg_{market}.json` (S&P Capital IQ Pro
  Excel add-in export, same schema as the AU screener) into the repo root to
  light up P/NAV, AISC and reserve metrics; `commodity_spots.json` overrides
  spot prices.

## Run locally

```bash
pip install -r requirements.txt
gh release download db-latest -p "screener_*.db" --clobber   # the station DBs
MARKET=ca python serve.py     # http://localhost:8502
```

## Deploy (Streamlit Community Cloud)

Main file `app.py`, Python 3.12, secrets:

```toml
MARKET = "ca"
DISABLE_SCHEDULER = "true"
STATION_PAT = "<fine-grained token: Contents read on this repo>"
```

### AI notes: "$", freshness, and the live check (global katex v2, 2026-12-04)

- Model-written text (AI Review notes, AI Commodity Outlook notes) is rendered as markdown; `_md()` escapes
  `$` so a note like "$1.20 vs $0.95" is not read as a formula. `tests/test_no_formula_dollars.py` runs each of the 7 stations with synthetic notes full of `$` (needs the station DBs from the db-latest release).
- `ai_freshness.py` (same file in the AU and global stations): the page shows when the AI notes were
  generated, says "今日未更新" (and warns) when they are more than 1 trading day old, and marks a reviewed name
  whose stored grade changed after the notes were generated ("生成后档位已变"). The AI steps of the daily
  refresh keep `|| true`; a following step runs `python ai_freshness.py <files>` and prints a warning
  annotation when a file is stale.
- `scripts/live_katex_check.py` (same file in both repos) counts `.katex` on the live pages after each daily
  refresh (`.github/workflows/live-katex-check.yml`: CA, US, UK, ZA, ID, HK, CN), one station after another in one browser; a count > 0, or a page that does not load
  twice, is a warning plus one GitHub issue per station + kind + HKT day. Re-run it after a Streamlit upgrade.

### Station monitor (2026-12-24)

`scripts/station_monitor.py` (same file in the AU station; `.github/workflows/station-monitor.yml`, daily 02:00 UTC) is
the stations' own alarm: newest snapshot of each DB, last live check, open escalated issues. While something is wrong
there is one open issue "选股站巡检：有问题"; it closes itself when a later check is clean. It replaces the screener items
that used to turn the fund-hq heartbeat red. It also closes "Live check […]" issues once the last two
live checks after them were green, with the reason in a comment.
