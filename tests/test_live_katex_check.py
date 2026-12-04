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
        out = json.dumps([{"title": t} for t in self.titles]) if cmd[:3] == ["gh", "issue", "list"] else ""
        return subprocess.CompletedProcess(cmd, 0, out, "")


def test_sites():
    assert k.parse_sites(None) == [(k.STATION, k.URL)]
    assert k.parse_sites(["CA=https://ca/", "US=https://us/"]) == [("CA", "https://ca/"), ("US", "https://us/")]
    with pytest.raises(SystemExit):
        k.parse_sites(["https://no-name/"])


def test_issue_key_is_station_kind_and_day():
    t = {k.issue_title("2026-12-05", kind, st) for kind in k.KINDS for st in ("CA", "US")}
    assert len(t) == 4 and k.issue_title("2026-12-05", "katex", "CA") == \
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
