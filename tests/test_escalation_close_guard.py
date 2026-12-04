"""fix32 D: an escalated issue is closed only with a reason or a commit (scripts/escalation_close_guard.py)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import escalation_close_guard as g  # noqa: E402


def test_close_needs_a_reason_or_a_commit():
    closed = [{"event": "labeled"}, {"event": "closed", "commit_id": None}]
    assert g.close_ok(closed, []) == (False, "closed without a reason or a commit")
    assert g.close_ok(closed, [{"body": "looks fine now"}])[0] is False
    assert g.close_ok(closed, [{"body": "原因：Yahoo 当天回填，次日已恢复"}])[0] is True
    assert g.close_ok(closed, [{"body": "fixed in #96"}])[0] is True
    assert g.close_ok(closed, [{"body": "see 03befee1"}])[0] is True
    assert g.close_ok(closed, [{"body": "defaced"}])[0] is False                 # review: a hex word needs a digit
    old = [{"event": "labeled", "created_at": "2026-12-06T00:00:00Z"}, {"event": "closed", "commit_id": None}]
    assert g.close_ok(old, [{"body": "原因：x", "created_at": "2026-12-05T00:00:00Z"}])[0] is False   # before
    assert g.close_ok([{"event": "closed", "commit_id": "abcdef1234567"}], []) == (True, "closed by commit abcdef1")
    bot = [{"body": "x\n\nSame issue yesterday (y): escalated (fix29 D3)."}]
    assert g.close_ok(closed, bot)[0] is False                               # the bot's own text is not a reason


def test_reopened_when_closed_without_a_reason():
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        out = {"view": json.dumps({"labels": [{"name": g.ESCALATED}], "state": "CLOSED"}), "repo": "o/r\n",
               "timeline": json.dumps([[{"event": "closed", "commit_id": None}]]), "comments": "[[]]"}
        key = ("view" if cmd[1:3] == ["issue", "view"] else "repo" if cmd[1:3] == ["repo", "view"]
               else "timeline" if "timeline" in " ".join(cmd) else "comments" if "comments" in " ".join(cmd) else "")
        return subprocess.CompletedProcess(cmd, 0, out.get(key, ""), "")
    assert g.main("7", run=run) == 0
    assert ["gh", "issue", "reopen", "7"] in calls
    assert any(c[:3] == ["gh", "issue", "comment"] and "fix32 D" in c[-1] for c in calls)
