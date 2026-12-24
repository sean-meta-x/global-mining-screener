"""scripts/station_monitor.py — the stations' own daily watcher (split from the fund-hq heartbeat)."""
import datetime as dt
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import station_monitor as sm  # noqa: E402

TODAY = dt.date(2026, 12, 24)
OK_RUN = {"conclusion": "success", "createdAt": "2026-12-23T22:47:16Z", "displayTitle": "Live katex check",
          "url": "https://github.com/o/r/actions/runs/1"}


class GH:
    """A stand-in for the gh CLI that keeps its issues, so a sequence of days can be replayed."""

    def __init__(self, runs=(OK_RUN,), escalated=(), fail=()):
        self.runs, self.escalated, self.fail, self.issues, self.calls = list(runs), list(escalated), fail, [], []

    def __call__(self, cmd, **kw):
        verb, arg = tuple(cmd[1:3]), lambda k: cmd[cmd.index(k) + 1]
        self.calls.append(verb)
        if verb in self.fail:
            raise subprocess.CalledProcessError(1, cmd)
        out = ""
        if verb == ("run", "list"):
            out = json.dumps(self.runs)
        elif verb == ("issue", "list"):
            out = json.dumps(self.escalated if "--label" in cmd else [i for i in self.issues if i["open"]])
        elif verb == ("issue", "create"):
            self.issues.append(dict(number=len(self.issues) + 1, title=arg("--title"), body=arg("--body"), comments=[], open=True))
        elif verb == ("issue", "comment"):
            self.issues[int(cmd[3]) - 1]["comments"].append({"body": arg("--body")})
        elif verb == ("issue", "close"):
            self.issues[int(cmd[3]) - 1]["open"] = False
        return subprocess.CompletedProcess(cmd, 0, out, "")


@pytest.fixture
def db(tmp_path):
    def make(day, name="ca.db"):
        p = tmp_path / name
        p.unlink(missing_ok=True)
        conn = sqlite3.connect(p)
        conn.execute("CREATE TABLE stock_snapshots (ticker TEXT, snap_date TEXT)")
        if day:
            conn.execute("INSERT INTO stock_snapshots VALUES ('X', ?)", (day,))
        conn.commit()
        conn.close()
        return p
    return make


def test_normal_day_touches_no_issue(db):
    gh = GH()
    assert sm.main(["--repo", "o/r", "--db", f"CA={db('2026-12-23')}"], run=gh, today=TODAY) == 0
    assert gh.issues == []


def test_stale_missing_and_empty_dbs_are_problems(db, tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a database at all")
    got = sm.db_problems({"CA": db("2026-12-22"), "US": db("2026-12-21", "us.db"), "UK": tmp_path / "none.db",
                          "ZA": db(None, "za.db"), "ID": bad}, TODAY)
    assert [p.split("：")[0] for p in got] == ["US", "UK", "ZA", "ID"]           # CA is 2 days old: allowed


@pytest.mark.parametrize("runs,word", [
    ([], "没有运行记录"),
    ([dict(OK_RUN, createdAt="2026-12-21T22:47:16Z")], "没有运行"),
    ([dict(OK_RUN, conclusion="failure")], "failure"),
    ([dict(OK_RUN, conclusion="failure", displayTitle="DRILL live check (1-min limit)"), OK_RUN], None),
    ([dict(OK_RUN, displayTitle="DRILL live check (1-min limit)")], "没有运行记录"),      # only drills
    ([dict(OK_RUN, conclusion="failure", displayTitle="Live katex check - DRILL notes")], "failure"),
    ([{k: v for k, v in OK_RUN.items() if k != "displayTitle"}], "未核"),
])
def test_live_check(runs, word):
    got = sm.live_check_problems(runs, TODAY)
    assert (got == []) if word is None else (len(got) == 1 and word in got[0])


def test_what_cannot_be_read_is_a_problem(db):
    got = sm.collect("o/r", {"CA": db("2026-12-23")}, TODAY, GH(fail=[("run", "list"), ("issue", "list")]))
    assert len(got) == 2 and all("读不到" in p for p in got)


def test_escalated_issues_count_but_drills_do_not(db):
    gh = GH(escalated=[{"number": 45, "title": "Live check [US]: live page did not load"},
                       {"number": 46, "title": "Live check [DRILL-US]: x"}])
    assert sm.collect("o/r", {"CA": db("2026-12-23")}, TODAY, gh) == ["连续两天同一问题：#45 Live check [US]: live page did not load"]


def test_one_issue_from_the_first_problem_to_the_recovery():
    gh = GH()
    assert sm.sync_issue("o/r", ["A"], gh) == "opened"
    assert sm.sync_issue("o/r", ["A"], gh) == "unchanged"            # the same problem next day: no new mail
    assert sm.sync_issue("o/r", ["A", "B"], gh) == "updated"
    assert sm.sync_issue("o/r", ["B", "A"], gh) == "unchanged"
    gh.issues[0]["comments"].append({"body": "- 我看过了"})           # a person's comment is not the last list
    assert sm.sync_issue("o/r", ["A", "B"], gh) == "unchanged"
    assert sm.sync_issue("o/r", ["A"], gh) == "updated"              # back to the first list is a change too
    assert sm.sync_issue("o/r", [], gh) == "closed"
    assert len(gh.issues) == 1 and "原因" in gh.issues[0]["comments"][-1]["body"]
    assert sm.sync_issue("o/r", ["A"], gh) == "opened" and len(gh.issues) == 2      # a new incident is a new issue


def test_an_alarm_that_cannot_be_delivered_fails_the_run(db):
    with pytest.raises(subprocess.CalledProcessError):
        sm.main(["--repo", "o/r", "--db", f"CA={db('2026-12-01')}"], run=GH(fail=[("issue", "create")]), today=TODAY)


def _live_issue(gh, title="Live check [CA]: live page did not load (2026-12-08)", created="2026-12-08T00:00:00Z"):
    gh.issues.append(dict(number=len(gh.issues) + 1, title=title, body="", comments=[], open=True, createdAt=created))


def test_a_recovered_live_issue_is_closed_with_its_reason():
    import escalation_close_guard as guard
    gh = GH(runs=[OK_RUN, dict(OK_RUN, createdAt="2026-12-22T22:48:43Z")])
    _live_issue(gh)
    _live_issue(gh, title="universe review 2026-Q3")                               # not a live-check issue
    _live_issue(gh, title="Live check [DRILL-CA]: x (2026-12-08)")
    assert sm.close_recovered("o/r", gh) == [1]
    assert [i["open"] for i in gh.issues] == [False, True, True]
    assert guard.close_ok([{"event": "closed", "commit_id": None}], gh.issues[0]["comments"])[0] is True


@pytest.mark.parametrize("runs", [
    [OK_RUN],                                                                       # one green run is not enough
    [OK_RUN, dict(OK_RUN, createdAt="2026-12-22T22:48:43Z", conclusion="failure")],
    [OK_RUN, dict(OK_RUN, createdAt="2026-12-07T22:48:43Z")],                       # the older run is before the issue
])
def test_not_closed_before_two_green_runs_after_it(runs):
    gh = GH(runs=runs)
    _live_issue(gh)
    assert sm.close_recovered("o/r", gh) == [] and gh.issues[0]["open"]


def test_a_failure_while_closing_is_not_an_alarm():
    assert sm.close_recovered("o/r", GH(fail=[("run", "list")])) == []
