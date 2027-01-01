"""Weekly look for companies that changed exchange: the old code freezes, the station calls it halted, and a company that
trades normally drops out of the screen (Santacruz Silver, C$1.2bn, was missing from 2026-09-21 to 2026-12-25).

For every name whose price has not moved for STALE_DAYS snapshots: ask Yahoo for the same symbol on the market's other
exchanges. A sibling with a fresh price near the frozen one is a likely move; the rest is listed as "still frozen" when
it is large enough to matter (acquired, renamed or really halted: a person has to look). Read-only on the DBs; writes
reports/moved_listings.md. Nothing is changed by itself: a confirmed move goes into universe_review.MOVED.

    python scripts/moved_listings.py            (Weekly IC report workflow; needs the station DBs)
"""
import datetime as dt
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

REPORT = ROOT / "reports" / "moved_listings.md"
# .IL: London's international order book. Yahoo's KAP.L (Kazatomprom) has stood at 29.4 since 2026-11-17 while it trades.
SUFFIXES = {"ca": (".TO", ".V", ".CN", ".NE"), "uk": (".L", ".IL"), "us": ("",), "za": (".JO",), "id": (".JK",),
            "hk": (".HK",), "cn": (".SS", ".SZ")}
STALE_DAYS = 10           # snapshots with the same price (jobs.STALE_HARD_LOOKBACK)
FRESH_DAYS = 7            # the sibling traded within a week
NEAR = (0.4, 2.5)         # sibling price / frozen price; another company with the same letters is usually far off
MIN_CAP_USD = 20e6        # "still frozen" lists only names this large
MAX_PROBES = 600          # per run, all markets


def frozen(conn: sqlite3.Connection) -> list[dict]:
    """Names of the newest snapshot whose price is the same in the last STALE_DAYS snapshots, largest first."""
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        WITH d AS (SELECT DISTINCT snap_date FROM stock_snapshots ORDER BY snap_date DESC LIMIT ?),
             n AS (SELECT * FROM stock_snapshots WHERE snap_date = (SELECT MAX(snap_date) FROM d))
        SELECT n.ticker, n.name, n.price, n.market_cap, n.currency,
               (SELECT MAX(h.snap_date) FROM stock_snapshots h WHERE h.ticker = n.ticker AND h.price <> n.price) AS moved
        FROM n JOIN stock_snapshots s ON s.ticker = n.ticker AND s.snap_date IN (SELECT snap_date FROM d)
        WHERE n.price > 0
        GROUP BY n.ticker HAVING COUNT(s.price) = ? AND MIN(s.price) = MAX(s.price)
        ORDER BY n.market_cap DESC""", (STALE_DAYS, STALE_DAYS)).fetchall()
    # Yahoo drops some old codes instead of freezing them: no price in the newest snapshot, one before
    lost = conn.execute("""
        SELECT n.ticker, n.name, h.price, h.market_cap, n.currency, h.snap_date AS moved
        FROM stock_snapshots n JOIN stock_snapshots h ON h.ticker = n.ticker
             AND h.snap_date = (SELECT MAX(x.snap_date) FROM stock_snapshots x WHERE x.ticker = n.ticker AND x.price > 0)
        WHERE n.snap_date = (SELECT MAX(snap_date) FROM stock_snapshots) AND COALESCE(n.price, 0) = 0""").fetchall()
    return sorted((dict(r) for r in [*rows, *lost]), key=lambda r: -(r["market_cap"] or 0))


def never_priced(conn: sqlite3.Connection) -> list[str]:
    """Codes on the station that never had a price: written wrong, or gone before the first snapshot."""
    return [t for (t,) in conn.execute("""
        SELECT ticker FROM stock_snapshots GROUP BY ticker
        HAVING MAX(COALESCE(price, 0)) = 0 AND MAX(snap_date) = (SELECT MAX(snap_date) FROM stock_snapshots) ORDER BY ticker""")]


def siblings(ticker: str, market: str) -> list[str]:
    for suffix in sorted(SUFFIXES[market], key=len, reverse=True):
        if suffix and ticker.endswith(suffix):
            base = ticker[: -len(suffix)]
            for tail in (".H", "-H"):                    # NEX board: AGH-H.V came from AGH.V
                base = base.removesuffix(tail)
            return [base + s for s in SUFFIXES[market] if base + s != ticker]
    return []


def new_home(row: dict, market: str, known: set[str], history, today: dt.date) -> str | None:
    """The first sibling code with a fresh price near the frozen one. `history(symbol)` -> [(unix time, close)]."""
    for symbol in siblings(row["ticker"], market):
        if symbol in known:                              # a different company, already on the station
            continue
        prices = history(symbol)
        if not prices:
            continue
        ts, close = prices[-1]
        age = (today - dt.datetime.fromtimestamp(ts, dt.timezone.utc).date()).days
        if age <= FRESH_DAYS and NEAR[0] <= close / row["price"] <= NEAR[1]:
            return symbol
    return None


def render(found: list[tuple], still: list[tuple], notes: list[str], today: dt.date) -> str:
    money = lambda usd: f"US${usd / 1e6:,.0f}M"
    return "\n".join([
        f"# 换了交易所的公司 · {today}", "",
        "由 scripts/moved_listings.py 每周生成。价格连续 10 次不动、或已经取不到价格的公司，去同市场的其他交易所找同名代码。", "",
        "## 很可能已经转板（核对公司公告后，加进 data/universe_review.py 的 MOVED）", "",
        *(["| 站 | 旧代码 | 新代码 | 公司 | 停在哪天 | 市值 |", "|---|---|---|---|---|---|",
           *(f"| {m} | {r['ticker']} | {n} | {r['name']} | {r['moved'] or '—'} | {money(usd)} |" for m, r, n, usd in found)]
          if found else ["没有。"]), "",
        f"## 还停着、市值 {money(MIN_CAP_USD)} 以上（可能被收购、改名或真的停牌）", "",
        *(["| 站 | 代码 | 公司 | 停在哪天 | 市值 |", "|---|---|---|---|---|",
           *(f"| {m} | {r['ticker']} | {r['name']} | {r['moved'] or '—'} | {money(usd)} |" for m, r, usd in still)]
          if still else ["没有。"]), "", *(f"- {n}" for n in notes), ""])


def main(history=None, today: dt.date | None = None, root: Path = ROOT, report: Path = REPORT) -> int:
    from config import MARKETS
    if history is None:
        from data.yahoo_client import get_price_history
        history = lambda s: get_price_history(s, "1mo")
    today = today or dt.datetime.now(dt.timezone.utc).date()
    found, still, notes, probes, skipped = [], [], [], 0, 0
    for market in SUFFIXES:
        db = root / f"screener_{market}.db"
        if not db.is_file():
            notes.append(f"{market}：没有数据库，这次没查")
            continue
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            rows = frozen(conn)
            if blank := never_priced(conn):
                notes.append(f"{market}：{len(blank)} 个代码从来没取到过价格，多半写错了：{'、'.join(blank[:20])}{' …' if len(blank) > 20 else ''}")
            known = {t for (t,) in conn.execute(
                "SELECT ticker FROM stock_snapshots WHERE snap_date = (SELECT MAX(snap_date) FROM stock_snapshots)")}
        finally:
            conn.close()
        for row in rows:
            usd = (row["market_cap"] or 0) * MARKETS[market]["fx_to_usd"]
            options = len(siblings(row["ticker"], market))
            home = None
            if options and probes + options <= MAX_PROBES:
                probes += options
                home = new_home(row, market, known, history, today)
            elif options:
                skipped += 1
            if home:
                found.append((market, row, home, usd))
            elif usd >= MIN_CAP_USD:
                still.append((market, row, usd))
    if skipped:
        notes.append(f"超过每次 {MAX_PROBES} 次查询的上限，市值最小的 {skipped} 家这次没查")
    text = render(found, still, notes, today)
    report.parent.mkdir(exist_ok=True)
    report.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
