"""fix32 D: an issue labelled 连续两天 / escalated may only be closed with a reason or a commit (shared by the AU and
global repos). Run by .github/workflows/escalation-close.yml when such an issue is closed; without a reason it is
reopened with a comment. If the problem is still there the next day, the live check escalates again (yesterday's
issue counts whether open or closed).

    python scripts/escalation_close_guard.py <issue number>
"""
import json
import re
import subprocess
import sys

REASON = re.compile(r"(原因|理由|reason|because|fixed in|fixes|修复于|已修复|#\d+|\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b)", re.I)
ESCALATED = "连续两天 / escalated"


def close_ok(timeline: list[dict], comments: list[dict]) -> tuple[bool, str]:
    """(ok, why). OK when the closing event references a commit, or a comment made at or after the last
    escalation states a reason (原因 / reason / a PR or commit reference)."""
    closes = [e for e in timeline if e.get("event") == "closed"]
    if closes and closes[-1].get("commit_id"):
        return True, f"closed by commit {closes[-1]['commit_id'][:7]}"
    # review: only comments since the last escalation / reopen count (an old reason does not cover a new close)
    since = max((e.get("created_at") or "" for e in timeline if e.get("event") in ("labeled", "reopened")), default="")
    for c in reversed([c for c in comments if (c.get("created_at") or "") >= since]):
        body = c.get("body") or ""
        if "escalated (fix29 D3)" in body or "fix32 D:" in body:      # the bots' own comments are not reasons
            continue
        if REASON.search(body):
            return True, f"reason in a comment: {body[:80]!r}"
    return False, "closed without a reason or a commit"


def main(number: str, run=subprocess.run) -> int:
    def gh(*args):
        r = run(["gh", *args], capture_output=True, text=True, check=True)
        return json.loads(r.stdout or "[]")

    def gh_all(path):                          # review: --paginate prints pages back to back; --slurp + flatten
        pages = gh("api", path, "--paginate", "--slurp")
        return [x for p in pages for x in (p if isinstance(p, list) else [p])]
    issue = gh("issue", "view", number, "--json", "labels,state")
    if ESCALATED not in [lb["name"] for lb in issue.get("labels", [])]:
        print("not an escalated issue: nothing to check")
        return 0
    repo = run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"], capture_output=True,
               text=True, check=True).stdout.strip()
    timeline = gh_all(f"repos/{repo}/issues/{number}/timeline")
    comments = gh_all(f"repos/{repo}/issues/{number}/comments")
    ok, why = close_ok(timeline, comments)
    print(why)
    if not ok:
        if issue.get("state") != "OPEN":                 # review: a human may already have reopened it
            run(["gh", "issue", "reopen", number], check=True)
        run(["gh", "issue", "comment", number, "--body",
             "fix32 D: an escalated issue (the same problem two days in a row) is closed only with a reason or a "
             "commit. Reopened — close it again with a comment that says why (原因 / reason / the fixing PR or "
             "commit)."], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
