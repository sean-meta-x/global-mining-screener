"""AI notes going stale (brief_fundops_global_katex_v2_20261204 §3) — same file in the AU and global stations.

The AI steps of the daily refresh keep `|| true` (a model outage must not stop the refresh), so the page can
show yesterday's notes without saying so. This module:
- gives the generation date to show next to the AI notes;
- says "今日未更新" when the notes are more than MAX_TRADING_DAYS trading days (weekdays) old;
- finds reviewed names whose stored grade changed after the notes were generated ("生成后档位已变").
Display / alerts only. `python ai_freshness.py FILE.json ...` prints a ::warning:: per stale file (exit 0),
for the refresh workflow.
"""
import datetime as dt
import html
import json
import os
import sqlite3
import sys

MAX_TRADING_DAYS = 1
HKT = dt.timezone(dt.timedelta(hours=8))
STALE_TEXT = "今日未更新"
CHANGED_TEXT = "生成后档位已变"


def gen_date(generated_at) -> dt.date | None:
    """'2026-12-03T22:45Z' -> 2026-12-03 (the UTC date the refresh that wrote it ran on)."""
    try:
        return dt.date.fromisoformat(str(generated_at)[:10])
    except ValueError:
        return None


def trading_days_after(d0: dt.date, d1: dt.date) -> int:
    """Weekdays in (d0, d1]."""
    n, d = 0, d0
    while d < d1:
        d += dt.timedelta(days=1)
        n += d.weekday() < 5
    return n


def today_hkt() -> dt.date:
    return dt.datetime.now(HKT).date()


def staleness(generated_at, today: dt.date | None = None) -> tuple[int | None, bool]:
    """(trading days since generation, stale?). Unknown date counts as stale."""
    g = gen_date(generated_at)
    if g is None:
        return None, True
    age = trading_days_after(g, today or today_hkt())
    return age, age > MAX_TRADING_DAYS


def caption(generated_at, today: dt.date | None = None) -> str:
    """'AI 点评生成于 2026-12-03 22:45 UTC' (+ '；已 N 个交易日未更新（今日未更新）')."""
    age, stale = staleness(generated_at, today)
    when = str(generated_at or "未知").replace("T", " ").replace("Z", " UTC")
    if not stale:
        return f"AI 点评生成于 {when}"
    return f"AI 点评生成于 {when}；" + (f"已 {age} 个交易日未更新" if age is not None else "生成日期未知") + f"（{STALE_TEXT}）"


def grade_changes(db_path, tickers, generated_at) -> dict[str, tuple[str, str]]:
    """{ticker: (stored grade on the last snapshot on/before the generation date, stored grade on the latest
    snapshot)} for reviewed names whose grade changed since. {} when the DB cannot be read."""
    g = gen_date(generated_at)
    tickers = [t for t in tickers if t]
    if g is None or not tickers:
        return {}
    marks = ",".join("?" * len(tickers))
    try:
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as c:
            then_day = c.execute("SELECT MAX(snap_date) FROM stock_snapshots WHERE snap_date <= ?",
                                 [g.isoformat() + " 23:59:59"]).fetchone()[0]
            last_day = c.execute("SELECT MAX(snap_date) FROM stock_snapshots").fetchone()[0]
            if not then_day or then_day == last_day:
                return {}
            q = f"SELECT ticker, grade FROM stock_snapshots WHERE snap_date = ? AND ticker IN ({marks})"
            then = dict(c.execute(q, [then_day, *tickers]).fetchall())
            now = dict(c.execute(q, [last_day, *tickers]).fetchall())
    except sqlite3.Error:
        return {}
    return {t: (then[t], now[t]) for t in tickers if t in then and t in now and then[t] != now[t]}


def changed_note(change: tuple[str, str] | None) -> str:
    return f" · ⚠️ {CHANGED_TEXT}（{change[0]} → {change[1]}）" if change else ""


# ── fix27: model text is shown as plain text, verbatim ─────────────────────────────────────────────────
AI_DISCLAIMER = "AI 生成，事实未经核对 / AI-generated, facts not verified"
READY_TEXT = "AI 点评生成于"          # the live check counts a station as checked only when this is on the page


def one_line(text) -> str:
    """Whitespace collapsed to single spaces (a blank line would end the HTML block)."""
    return " ".join(str(text or "").split())


def plain(text) -> str:
    """Model text for an HTML block: one line, HTML-escaped. Inside a raw HTML block Streamlit's markdown
    plugins (math, emoji shortcodes, :red[...] directives, *, _, ~~, [](...), leading # or -) do not run, so the
    text renders as written."""
    return html.escape(one_line(text), quote=False)


def review_line_html(emoji: str, ticker, adj, note, changed: str = "") -> str:
    """One AI Review line as a raw HTML block (fix27 B2)."""
    try:
        a = int(adj or 0)
    except (TypeError, ValueError):
        a = 0
    color = "#C8102E" if a < 0 else "#1A7F37" if a > 0 else "#5F6B7A"
    return (f"<div class='ai-line'>{emoji} <b>{plain(ticker)}</b>&nbsp;&nbsp;"
            f"<span style='color:{color};font-weight:700'>{a:+d}</span>&nbsp;&nbsp;"
            f"<span style='color:#5F6B7A;font-size:13px'>{plain(note)}{plain(changed)}</span></div>")


def outlook_line_html(name, multiplier, note) -> str:
    """One AI Commodity Outlook line as a raw HTML block (fix27 B2)."""
    try:
        m = float(multiplier)
    except (TypeError, ValueError):
        m = 1.0
    color = "#1A7F37" if m > 1.02 else "#C8102E" if m < 0.98 else "#5F6B7A"
    return (f"<div class='ai-line'><b>{plain(name)}</b> <span style='color:{color};font-weight:700'>{m:.2f}</span> "
            f"<span style='color:#5F6B7A;font-size:13px'>{plain(note)}</span></div>")


def render_mismatches(panel_text: str, notes: list[str]) -> list[str]:
    """fix27 B1: each source note must appear verbatim (whitespace collapsed) in the rendered panel text."""
    shown = one_line(panel_text)
    return [one_line(n) for n in notes if one_line(n) and one_line(n) not in shown]


def source_notes(review_path=None, outlook_path=None) -> dict[str, list[str]]:
    """{'review': [notes], 'outlook': [notes]} from the station's AI JSON files ([] when missing)."""
    out = {"review": [], "outlook": []}
    for key, path, pick in (("review", review_path, lambda d: [i.get("ai_note") for i in d.get("items", [])]),
                            ("outlook", outlook_path, lambda d: [o.get("note") for o in d.get("outlook", {}).values()])):
        if not path:
            continue
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            out[key] = [n for n in pick(d) if n] if isinstance(d, dict) else []
        except (OSError, ValueError):
            pass
    return out


def caption_when(generated_at) -> str:
    """'2026-12-03T22:45Z' -> '2026-12-03 22:45 UTC' (the form caption() puts on the page)."""
    return str(generated_at or "未知").replace("T", " ").replace("Z", " UTC")


def source_meta(review_path=None, outlook_path=None) -> dict:
    """fix30 B: {'n_lines': entries the page renders as .ai-line, 'dates': sorted caption dates} from the JSON."""
    n, dates = 0, []
    for path, key in ((review_path, "items"), (outlook_path, "outlook")):
        if not path:
            continue
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(d, dict):
            n += len(d.get(key) or [])
            dates.append(caption_when(d.get("generated_at")))
    out = {"n_lines": n, "dates": sorted(dates)}
    if review_path:                                     # fix33 C: the reference JSON itself may be old
        try:
            with open(review_path, encoding="utf-8") as f:
                gen = json.load(f).get("generated_at")
            age, stale = staleness(gen)
            if stale:
                out["stale"] = f"AI 点评过期：参照 JSON 生成于 {caption_when(gen)}，" + (
                    f"已 {age} 个交易日未更新" if age is not None else "生成日期未知")
        except (OSError, ValueError, AttributeError):
            pass
    return out


def ai_line_problems(lines: list[str], page_dates: list[str], notes: dict) -> list[str]:
    """fix30 B: (a) the count of .ai-line == JSON entries; (b) the page's 'AI 点评生成于' dates == the JSON's;
    (c) each note found verbatim in the .ai-line text only (not anywhere on the page)."""
    out = []
    if "n_lines" in notes and len(lines) != notes["n_lines"]:
        out.append(f"count: {len(lines)} .ai-line on the page vs {notes['n_lines']} entries in the JSON")
    shown = sorted({d.strip() for d in page_dates})          # review: a stale day repeats the caption in a warning
    if "dates" in notes and shown != sorted(set(notes["dates"])):
        out.append(f"date: page {shown} vs JSON {sorted(set(notes['dates']))}")
    out += render_mismatches("\n".join(lines), notes.get("review", []) + notes.get("outlook", []))
    if notes.get("stale"):                               # fix33 C: verbatim but old is still a finding
        out.append(notes["stale"])
    return out


def main(paths: list[str]) -> int:
    for p in paths:
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            at = data.get("generated_at") if isinstance(data, dict) else None
        except (OSError, ValueError):
            at = None
        age, stale = staleness(at)
        line = f"{os.path.basename(p)}: generated_at {at or 'missing'}, {age} trading day(s) old"
        print(f"::warning title=AI notes stale::{line} ({STALE_TEXT})" if stale else f"ok {line}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
