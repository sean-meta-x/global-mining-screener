"""ai_freshness (brief_fundops_global_katex_v2_20261204 §3) — same test in the AU and global stations."""
import datetime as dt
import json
import sqlite3

import ai_freshness as af

D = dt.date.fromisoformat


def test_trading_days_and_staleness():
    assert af.trading_days_after(D("2026-12-03"), D("2026-12-04")) == 1          # Thu -> Fri
    assert af.trading_days_after(D("2026-12-04"), D("2026-12-07")) == 1          # Fri -> Mon: the weekend is free
    assert af.staleness("2026-12-03T22:45Z", D("2026-12-04")) == (1, False)       # today's refresh (HKT)
    assert af.staleness("2026-12-03T22:45Z", D("2026-12-07")) == (2, True)
    assert af.staleness(None, D("2026-12-04")) == (None, True)


def test_caption_says_not_updated_today():
    assert af.caption("2026-12-03T22:45Z", D("2026-12-04")) == "AI 点评生成于 2026-12-03 22:45 UTC"
    assert af.caption("2026-12-01T22:45Z", D("2026-12-04")) == \
        "AI 点评生成于 2026-12-01 22:45 UTC；已 3 个交易日未更新（今日未更新）"


def _db(tmp_path):
    p = tmp_path / "s.db"
    with sqlite3.connect(p) as c:
        c.execute("CREATE TABLE stock_snapshots (ticker TEXT, snap_date TEXT, grade TEXT)")
        c.executemany("INSERT INTO stock_snapshots VALUES (?,?,?)", [
            ("A", "2026-12-01", "🟡 Watch"), ("B", "2026-12-01", "🔵 Buy"),
            ("A", "2026-12-03", "🔵 Buy"), ("B", "2026-12-03", "🔵 Buy")])
    return str(p)


def test_grade_changed_since_generation(tmp_path):
    db = _db(tmp_path)
    assert af.grade_changes(db, ["A", "B", "C"], "2026-12-01T22:45Z") == {"A": ("🟡 Watch", "🔵 Buy")}
    assert af.grade_changes(db, ["A"], "2026-12-03T22:45Z") == {}                  # generated on the latest
    assert af.grade_changes(str(tmp_path / "missing.db"), ["A"], "2026-12-01") == {}
    assert af.changed_note(("🟡 Watch", "🔵 Buy")) == " · ⚠️ 生成后档位已变（🟡 Watch → 🔵 Buy）"
    assert af.changed_note(None) == ""


def test_cli_warns_on_a_stale_file(tmp_path, capsys, monkeypatch):
    f = tmp_path / "ai_overlay_x.json"
    f.write_text(json.dumps({"generated_at": "2026-11-20T22:00Z"}), encoding="utf-8")
    g = tmp_path / "ai_outlook.json"
    g.write_text(json.dumps({"generated_at": af.today_hkt().isoformat() + "T00:00Z"}), encoding="utf-8")
    assert af.main([str(f), str(g), str(tmp_path / "none.json")]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("::warning title=AI notes stale::ai_overlay_x.json") and out[1].startswith("ok ai_outlook.json")
    assert out[2].startswith("::warning") and "missing" in out[2]


def test_cli_survives_a_file_that_is_not_an_object(tmp_path, capsys):
    f = tmp_path / "ai_overlay_x.json"
    f.write_text("null", encoding="utf-8")
    assert af.main([str(f)]) == 0
    assert capsys.readouterr().out.startswith("::warning")


# ── fix27 B2: model text renders verbatim ─────────────────────────────────────────────────────────────
EVERY_SPECIAL = ("Cost $1.20 vs $0.95; *bold* _it_ ~~strike~~ [link](http://x) `code` # head - item + 1. "
                 ":red[warn] :smile: <b>tag</b> & | \ {x} !note")


def _text_of(html_block):
    from html.parser import HTMLParser
    out = []

    class P(HTMLParser):
        def handle_data(self, d):
            out.append(d)
    P(convert_charrefs=True).feed(html_block)
    return "".join(out).replace("\xa0", " ")


def test_ai_lines_are_one_html_block_with_the_text_verbatim():
    line = af.review_line_html("🔴", "ABC.AX", -8, EVERY_SPECIAL + "\n\n second paragraph", af.changed_note(None))
    assert line.startswith("<div") and line.endswith("</div>") and "\n" not in line   # one raw HTML block
    assert af.one_line(EVERY_SPECIAL + " second paragraph") in af.one_line(_text_of(line))
    out = af.outlook_line_html("Gold", 1.1, EVERY_SPECIAL)
    assert out.startswith("<div") and af.one_line(EVERY_SPECIAL) in af.one_line(_text_of(out))
    assert "<b>tag</b>" not in line and "&lt;b&gt;tag&lt;/b&gt;" in line                # escaped, not markup


# ── fix27 B1: rendered vs source ──────────────────────────────────────────────────────────────────────
def test_ai_line_checks_count_date_and_only_ai_lines(tmp_path, monkeypatch):
    """fix30 B (a) count, (b) date, (c) notes only inside .ai-line."""
    monkeypatch.setattr(af, "today_hkt", lambda: D("2026-12-04"))      # the fixtures are dated: with the real clock they go stale on 12-07
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"generated_at": "2026-12-03T22:45Z", "items": [{"ai_note": "a"}, {"ai_note": "b"}]}),
                 encoding="utf-8")
    g = tmp_path / "o.json"
    g.write_text(json.dumps({"generated_at": "2026-12-03T22:22Z", "outlook": {"Gold": {"note": "c"}}}), encoding="utf-8")
    meta = af.source_meta(f, g)
    assert meta == {"n_lines": 3, "dates": ["2026-12-03 22:22 UTC", "2026-12-03 22:45 UTC"]}
    notes = {**af.source_notes(f, g), **meta}
    lines, dates = ["🔴 A -8 a", "⚪ B 0 b", "Gold 1.10 c"], ["2026-12-03 22:45 UTC", "2026-12-03 22:22 UTC"]
    assert af.ai_line_problems(lines, dates, notes) == []
    assert af.ai_line_problems(lines + ["⚪ OLD 0 stale"], dates, notes) == [
        "count: 4 .ai-line on the page vs 3 entries in the JSON"]                       # (a) a stale extra line
    assert af.ai_line_problems(lines, ["2026-12-02 22:45 UTC", "2026-12-03 22:22 UTC"], notes)[0].startswith("date:")
    assert af.ai_line_problems(lines, dates + ["2026-12-03 22:45 UTC"], notes) == []   # review: a stale warning repeats it
    assert af.ai_line_problems(["🔴 A -8 a", "⚪ B 0 b", "Gold 1.10 x"], dates, notes) == ["c"]   # (c) only .ai-line
    assert af.source_meta(tmp_path / "none.json") == {"n_lines": 0, "dates": []}


def test_an_old_reference_json_is_reported_stale(tmp_path):
    """fix33 C: the page can match its JSON exactly while the JSON itself is days old."""
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"generated_at": "2026-11-20T22:45Z", "items": [{"ai_note": "a"}]}), encoding="utf-8")
    meta = af.source_meta(f)
    assert meta["stale"].startswith("AI 点评过期：参照 JSON 生成于 2026-11-20 22:45 UTC")
    assert af.ai_line_problems(["🔴 A -8 a"], ["2026-11-20 22:45 UTC"], {**af.source_notes(f), **meta}) == [meta["stale"]]
    f.write_text(json.dumps({"generated_at": af.dt.datetime.now(af.dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                             "items": []}), encoding="utf-8")
    assert "stale" not in af.source_meta(f)


def test_render_mismatches_item_by_item(tmp_path):
    panel = "🔴 ABC.AX  -8  " + EVERY_SPECIAL + "\n⚪ XYZ.AX  0  ok note"
    assert af.render_mismatches(panel, [EVERY_SPECIAL, "ok note"]) == []
    assert af.render_mismatches(panel.replace("*bold*", "bold"), [EVERY_SPECIAL]) == [af.one_line(EVERY_SPECIAL)]
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"items": [{"ai_note": "a"}, {"ai_note": ""}]}), encoding="utf-8")
    g = tmp_path / "o.json"
    g.write_text(json.dumps({"outlook": {"Gold": {"note": "b"}}}), encoding="utf-8")
    assert af.source_notes(f, g) == {"review": ["a"], "outlook": ["b"]}
    assert af.source_notes(tmp_path / "none.json") == {"review": [], "outlook": []}
