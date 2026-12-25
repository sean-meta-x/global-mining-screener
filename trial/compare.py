"""What the open pull requests change in today's snapshot, on the same answers from Yahoo.   compare.py OLD.db NEW.db"""
import sqlite3
import sys
from collections import Counter


def load(p):
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    days = [r[0] for r in c.execute("SELECT DISTINCT snap_date FROM stock_snapshots ORDER BY 1 DESC LIMIT 2")]
    rows = [{r["ticker"]: dict(r) for r in c.execute("SELECT * FROM stock_snapshots WHERE snap_date = ?", (d,))} for d in days]
    return days, rows, c


days_o, (old, prev), _ = load(sys.argv[1])
days_n, (new, _), cn = load(sys.argv[2])
short = lambda r: (r.get("grade") or "none").split(" ", 1)[-1].strip()
print("snapshots", days_o, days_n, "names old/new", len(old), len(new))
print("same price as the day before:", sum(1 for t in new if t in prev and new[t]["price"] == prev[t]["price"]), "of", len(new))
print("no price, new:", sorted(t for t in new if not new[t]["price"]))
print("added:", [(t, new[t]["price"], round((new[t]["market_cap"] or 0) / 1e6, 1), short(new[t])) for t in sorted(set(new) - set(old))])
print("removed:", sorted(set(old) - set(new)))
print("grades old:", dict(Counter(map(short, old.values()))))
print("grades new:", dict(Counter(map(short, new.values()))))
ch = [(t, short(old[t]), short(new[t])) for t in sorted(new) if t in old and short(old[t]) != short(new[t])]
print("changed grades:", len(ch), dict(Counter((a, b) for _, a, b in ch)))
print("  not Stale:", [c for c in ch if "Stale" not in c[1] + c[2]])
day_change = lambda side: sum(1 for t in side if t in prev and short(side[t]) != short(prev[t]))
print("grades that differ from the day before: old", day_change(old), "new", day_change(new))
for name, f in (("market cap", "market_cap"), ("P/B", "price_to_book")):
    print(name, "corrected:", [(t, round(old[t][f] or 0, 2), round(new[t][f] or 0, 2)) for t in sorted(new)
                               if t in old and (old[t][f] or 0) != (new[t][f] or 0)])
for t in ("yahoo_share_counts", "yahoo_book_values"):
    print(t, cn.execute(f"SELECT count(*), min(snap_date), max(snap_date) FROM {t}").fetchone())
