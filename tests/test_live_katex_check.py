"""scripts/live_katex_check.py — same script and same test in the AU and global stations (global katex v2 §2)."""
import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import live_katex_check as k  # noqa: E402


class _Gh:
    def __init__(self, titles=()):
        self.titles, self.calls = list(titles), []

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        out = (json.dumps([{"title": t} for t in self.titles]) if cmd[:3] == ["gh", "issue", "list"]
               else "https://github.com/o/r/issues/123\n" if cmd[:3] == ["gh", "issue", "create"] else "")
        return subprocess.CompletedProcess(cmd, 0, out, "")


def test_sites():
    assert k.parse_sites(None) == [(k.STATION, k.URL)]
    assert k.parse_sites(["CA=https://ca/", "US=https://us/"]) == [("CA", "https://ca/"), ("US", "https://us/")]
    with pytest.raises(SystemExit):
        k.parse_sites(["https://no-name/"])


def test_issue_key_is_station_kind_and_day():
    t = {k.issue_title("2026-12-05", kind, st) for kind in k.KINDS for st in ("CA", "US")}
    assert len(t) == 2 * len(k.KINDS) and k.issue_title("2026-12-05", "katex", "CA") == \
        "Live check [CA]: text rendered as a formula (2026-12-05)"


def test_one_issue_per_station_and_day():
    gh = _Gh([k.issue_title("2026-12-05", "katex", "CA")])
    assert k.report_result({"home": 1}, "", 0, 3, True, run=gh, day="2026-12-05", station="CA") == "katex: exists"
    assert k.report_result({"home": 1}, "", 0, 3, True, run=gh, day="2026-12-05", station="US") == "katex: opened"
    assert k.report_result(None, "timeout", 2, 3, True, run=_Gh(), day="2026-12-05", station="HK") == "load: opened"
    assert k.report_result(None, "timeout", 1, 3, True, run=_Gh(), day="2026-12-05", station="HK") == "warned"
    assert k.report_result({"home": 0, "Analytics": 0}, "", 0, 3, True, run=_Gh(), station="ZA") == "ok"


def test_page_state_recognises_a_sleeping_app():
    assert k.page_state("Zzzz This app has gone to sleep due to inactivity.") == "sleeping"
    assert k.page_state("… 当前筛选 …") == "ready"
    assert k.page_state("This app is over its resource limits") == "over"
    assert k.page_state("Please wait...") == ""


# ── fix27 B3: a site counts as checked only with the AI panel; never a 0 for an unchecked site ─────────
class _Frame:
    def __init__(self, text, lines=None):
        self.text, self.lines = text, lines

    def locator(self, sel, **kw):
        frame = self

        class L:
            def filter(self, **kw):
                return self

            def all(self):
                return []

            def all_inner_texts(self):
                return frame.lines if frame.lines is not None else [frame.text]

            def inner_text(self):
                return frame.text
        return L()


def test_ai_panel_check_needs_the_ready_text(monkeypatch):
    monkeypatch.setattr(k.time, "sleep", lambda s: None)
    assert k.ai_panel_check(_Frame("no AI here"), {"review": ["x"]}) == {"found": False, "mismatch": [], "panels": 0}
    got = k.ai_panel_check(_Frame("AI 点评生成于 2026-12-03 … ABC note one"), {"review": ["note one", "note two"]})
    assert got == {"found": True, "mismatch": ["note two"], "panels": 0}


def test_ai_summary_pattern_only_matches_the_ai_panels():
    assert k.AI_SUMMARY.search("🤖 AI Review — top 20 candidates checked")
    assert k.AI_SUMMARY.search("  🤖 AI Commodity Outlook — 2026-12-03")
    assert k.AI_SUMMARY.search("keyboard_arrow_right\n\n🤖 AI Review — top 20 candidates checked")   # live text
    for other in ("Chain of AI notes", "Fair value", "Explain AI", "📊 AI-free table"):
        assert not k.AI_SUMMARY.search(other), other


def test_ai_mismatch_and_formulas_are_both_reported():
    gh = _Gh()
    res = {"counts": {"home": 2}, "tabs_checked": 1, "tabs_total": 1, "ai_mismatch": ["note two"]}
    assert k.report_result(res, "", 0, 3, True, run=gh, day="2026-12-05", station="CA") == "katex: opened"
    titles = " ".join(" ".join(map(str, c)) for c in gh.calls)
    assert "AI text not rendered verbatim" in titles and "text rendered as a formula" in titles


def test_check_site_looks_once_more_on_a_mismatch(monkeypatch):
    monkeypatch.setattr(k.time, "sleep", lambda s: None)
    seq = iter([{"counts": {"home": 0}, "ai_mismatch": ["x"]}, {"counts": {"home": 0}, "ai_mismatch": []}])
    monkeypatch.setattr(k, "check_once", lambda b, u, n=None: (next(seq), ""))
    counts, why, fails = k.check_site(None, "u", 3, {})
    assert counts["ai_mismatch"] == [] and fails == 0


def test_unchecked_site_is_not_a_zero_and_a_mismatch_is_an_issue(capsys):
    assert k.report_result(None, "AI panel not found (AI 点评生成于)", 3, 3, False, day="2026-12-05", station="CA") == "warned"
    assert "未检查 / not checked" in capsys.readouterr().out
    res = {"counts": {"home": 0}, "tabs_checked": 5, "tabs_total": 5, "ai_mismatch": ["note two"]}
    assert k.report_result(res, "", 0, 3, True, run=_Gh(), day="2026-12-05", station="CA") == "ai: opened"
    ok = {"counts": {"home": 0, "Analytics": 0}, "tabs_checked": 2, "tabs_total": 2, "ai_mismatch": []}
    assert k.report_result(ok, "", 0, 3, True, run=_Gh(), day="2026-12-05", station="CA") == "ok"


def test_ai_file_per_site():
    assert k.ai_file("https://ca/|ai_overlay_ca.json", "CA") == ("https://ca/", "ai_overlay_ca.json")
    assert k.ai_file("https://x/", k.STATION) == ("https://x/", k.AI_JSON)
    assert k.ai_file("https://x/", "ZZ") == ("https://x/", None)


# ── fix32 D: other fund sites ────────────────────────────────────────────────────────────────────────
def test_pages_parsed_and_ready_marker():
    assert k.parse_pages(["HQ=https://hq/|净值 · US$", "Brief=https://hq/brief|今日结论"]) == [
        ("HQ", "https://hq/", "净值 · US$"), ("Brief", "https://hq/brief", "今日结论")]
    import pytest
    with pytest.raises(SystemExit):
        k.parse_pages(["HQ=https://hq/"])                                  # a marker is required
    assert k.page_state("… 净值 · US$ 116,862", "净值 · US$") == "ready" and k.page_state("loading", "净值 · US$") == ""


def test_an_app_error_on_another_site_is_reported():
    gh = _Gh()
    res = {"counts": {"page": 0}, "tabs_checked": 1, "tabs_total": 1, "ai_mismatch": [], "app_errors": ["page"]}
    assert k.report_result(res, "", 0, 2, True, run=gh, day="2026-12-05", station="HQ-radar") == "apperror"
    assert any("[HQ-radar] the app shows an error" in " ".join(map(str, c)) for c in gh.calls)


def test_a_closed_escalation_re_escalates_if_the_problem_persists():
    """fix32 D: yesterday's escalated issue was closed; the same problem today opens a new issue, escalated again."""
    yday = k.issue_title("2026-12-04", "katex", "CA")
    gh = _Gh([yday])                                     # found by `gh issue list --state all` although closed
    assert k.open_issue("body", "2026-12-05", run=gh, station="CA") == "opened, escalated"
    assert any(c[:4] == ["gh", "issue", "list", "--state"] and c[4] == "all" for c in gh.calls)


# ── fix30 C/D ────────────────────────────────────────────────────────────────────────────────────────
def test_version_must_match_origin_main():
    assert k.version_problem("abc1234", "abc1234") == ""
    assert "page runs 0000000, origin/main is abc1234" in k.version_problem("0000000", "abc1234")
    assert k.version_problem("", "abc1234").startswith("no '版本' on the page")
    assert k.version_problem("未知", "abc1234").startswith("page runs 未知")
    assert k.version_problem("abc1234", "") == ""
    assert k.version_problem("abc1234", "abc1234", "abc1234") == ""                       # fix33 B
    assert "process loaded 0000000" in k.version_problem("abc1234", "abc1234", "0000000")
    assert "process loaded (none shown)" in k.version_problem("abc1234", "abc1234", "")
    gh = _Gh()
    res = {"counts": {"home": 0}, "tabs_checked": 1, "tabs_total": 1, "ai_mismatch": [], "app_errors": [],
           "version": "0000000"}
    assert k.report_result(res, "", 0, 3, True, run=gh, day="2026-12-05", station="CA",
                           expected_version="abc1234") == "version"
    assert any("version: page runs 0000000" in " ".join(map(str, c)) for c in gh.calls)


def test_a_version_mismatch_is_polled_before_it_is_reported():
    """review: Cloud may still be redeploying, or a newer push landed; re-read both before calling it a fault."""
    pages, mains = iter(["0000000", "abc1234"]), iter(["abc1234", "abc1234"])
    seen, exp = k.settle_version("0000000", "abc1234", lambda: next(pages), lambda: next(mains), sleep=lambda s: None)
    assert (seen, exp) == ("abc1234", "abc1234")
    seen, exp = k.settle_version("0000000", "abc1234", lambda: "0000000", lambda: "abc1234", wait_s=120, poll_s=60,
                                 sleep=lambda s: None)
    assert (seen, exp) == ("0000000", "abc1234")                                  # still wrong after the wait
    assert k.settle_version("abc1234", "def5678", lambda: "abc1234", lambda: "abc1234", sleep=lambda s: None) == \
        ("abc1234", "abc1234")                                                     # a newer main read again


def test_main_sha7_from_ls_remote():
    def run(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 0, "abc1234deadbeef\trefs/heads/main\n", "")
    assert k.main_sha7(run=run) == "abc1234"

    def boom(cmd, **kw):
        raise subprocess.CalledProcessError(1, cmd)
    assert k.main_sha7(run=boom) == ""


def test_finalize_marks_unchecked_sites(tmp_path, capsys):
    p = tmp_path / "progress.json"
    p.write_text(json.dumps({"CA": "ok", "US": "ok"}), encoding="utf-8")
    gh = _Gh()
    assert k.finalize(["CA", "US", "UK", "ZA"], p, True, run=gh, day="2026-12-05") == 1
    out = capsys.readouterr().out
    assert "finalize: 2/4 sites checked; not checked: UK, ZA" in out and "[UK] 未检查（超时）" in out
    assert sum(c[:3] == ["gh", "issue", "create"] for c in gh.calls) == 2
    assert k.finalize(["CA"], p, True, run=_Gh()) == 0
    assert k.finalize(["CA"], tmp_path / "none.json", False) == 1                  # no progress file: not checked


# ── fix29 D3/D4 ──────────────────────────────────────────────────────────────────────────────────────
def test_a_repeat_on_the_next_day_is_escalated():
    yday = k.issue_title("2026-12-04", "katex", "CA")
    gh = _Gh([yday])
    assert k.open_issue("body", "2026-12-05", run=gh, station="CA") == "opened, escalated"
    create = next(c for c in gh.calls if c[:3] == ["gh", "issue", "create"])
    assert "--label" not in create and "escalated (fix29 D3)" in create[create.index("--body") + 1]
    edit = next(c for c in gh.calls if c[:3] == ["gh", "issue", "edit"])
    assert edit[-2:] == ["--add-label", k.ESCALATED]
    assert edit[3] == "https://github.com/o/r/issues/123"          # fix33 F drill: the URL, not the title

    def no_label(cmd, **kw):                                                 # label missing: the issue stays
        if cmd[:3] == ["gh", "issue", "edit"]:
            raise subprocess.CalledProcessError(1, cmd)
        return _Gh([yday])(cmd, **kw)
    assert k.open_issue("body", "2026-12-05", run=no_label, station="CA").startswith("opened, escalation label failed")
    gh = _Gh([k.issue_title("2026-12-03", "katex", "CA")])                  # two days back: not a repeat
    assert k.open_issue("body", "2026-12-05", run=gh, station="CA") == "opened"


def test_an_app_error_on_any_view_is_reported():
    gh = _Gh()
    res = {"counts": {"home": 0, "Analytics": 0}, "tabs_checked": 2, "tabs_total": 2, "ai_mismatch": [],
           "app_errors": ["home"]}
    assert k.report_result(res, "", 0, 3, True, run=gh, day="2026-12-05", station="CA") == "apperror"
    assert any("the app shows an error / traceback" in " ".join(map(str, c)) for c in gh.calls)
    assert k.app_error(_Frame("AttributeError: This app has encountered an error. …")) is True
    assert k.app_error(_Frame("当前筛选 171")) is False


def test_issue_lookup_does_not_use_the_search_index():
    """fix33 F drill: a just-created issue was not found by `gh issue list --search` (index lag), so the escalation
    was missed; the lookup lists the newest issues and matches titles locally."""
    gh = _Gh([k.issue_title("2026-12-04", "load", "DRILL")])
    assert k.open_issue("b", "2026-12-05", run=gh, kind="load", station="DRILL") == "opened, escalated"
    assert not any("--search" in c for c in gh.calls)
