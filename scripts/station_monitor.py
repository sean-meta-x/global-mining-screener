"""Daily self-check of the screener stations, with their own alarm (split from fund-hq, 2026-12-24).

Until now the only place that noticed "a station's data stopped" or "the live check did not run" was the fund-hq
heartbeat, so a screener fault turned the fund red and nothing in this repo said so. This is the stations' own
watcher. Same file in the AU station and the global stations; standard library + gh only.

Checks: the newest snapshot in each station DB; the last finished live check (drills skipped) ran in time and
succeeded; no open escalated issue. Something that cannot be read is a problem, never a pass.

Alarm: ONE GitHub issue (TITLE) for as long as there is a problem. It is opened once, gets a comment only when the
list of problems changes, and is closed with a comment when a later check finds everything normal. The run itself is
red only when the alarm could not be delivered (gh failed) - then GitHub's own failure mail is the fallback.

    python scripts/station_monitor.py --repo owner/name --db ca=screener_ca.db [--db ...]
"""
import argparse
import datetime as dt
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

TITLE = "选股站巡检：有问题 / station monitor"
ESCALATED = "连续两天 / escalated"
LIVE_WORKFLOW = "live-katex-check.yml"
DB_MAX_AGE = 2          # days: the refresh runs every day, weekends included
LIVE_MAX_AGE = 2
MARK = "<!-- station-monitor -->"


def _gh(run, *args) -> str:
    return run(["gh", *args], capture_output=True, text=True, check=True).stdout or ""


def db_problems(dbs: dict[str, Path], today: dt.date) -> list[str]:
    out = []
    for name, path in dbs.items():
        try:
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                day = dt.date.fromisoformat(str(conn.execute(
                    "SELECT MAX(snap_date) FROM stock_snapshots").fetchone()[0])[:10])
            finally:
                conn.close()
        except Exception as e:                                       # missing, not a DB, empty
            out.append(f"{name}：数据库读不到（{type(e).__name__}）")
            continue
        age = (today - day).days
        if age > DB_MAX_AGE:
            out.append(f"{name}：最新快照 {day}，超过 {DB_MAX_AGE} 天没有更新")
    return out


def live_check_problems(runs: list[dict], today: dt.date) -> list[str]:
    if any("displayTitle" not in r for r in runs):                     # drills cannot be told apart (fix34g 5)
        return ["线上核对：运行记录没有标题，分不出演练（未核）"]
    real = [r for r in runs if not str(r.get("displayTitle", "")).startswith("DRILL")]
    if not real:
        return ["线上核对：没有运行记录"]
    day = dt.datetime.fromisoformat(real[0]["createdAt"].replace("Z", "+00:00")).date()
    if (today - day).days > LIVE_MAX_AGE:
        return [f"线上核对：最近一次是 {day}，超过 {LIVE_MAX_AGE} 天没有运行"]
    if real[0].get("conclusion") != "success":
        return [f"线上核对：最近一次（{day}）结果 {real[0].get('conclusion') or '未知'}"]
    return []


def collect(repo: str, dbs: dict[str, Path], today: dt.date, run=subprocess.run) -> list[str]:
    out = db_problems(dbs, today)
    try:
        out += live_check_problems(json.loads(_gh(
            run, "run", "list", "-R", repo, "--workflow", LIVE_WORKFLOW, "--status", "completed", "-L", "10",
            "--json", "conclusion,createdAt,displayTitle")), today)
    except Exception as e:
        out.append(f"线上核对：运行记录读不到（{type(e).__name__}）")
    try:
        out += [f"连续两天同一问题：#{i['number']} {i['title']}" for i in json.loads(_gh(
            run, "issue", "list", "-R", repo, "--label", ESCALATED, "--state", "open", "--json", "number,title"))
            if not str(i["title"]).startswith("Live check [DRILL")]
    except Exception as e:
        out.append(f"升级问题清单读不到（{type(e).__name__}）")
    return out


LIVE_ISSUE = re.compile(r"^Live check \[(?!DRILL)[^\]]+\]: .+ \(\d{4}-\d{2}-\d{2}\)$")
GREEN_RUNS = 2


def close_recovered(repo: str, run=subprocess.run) -> list[int]:
    """Close live-check issues whose problem is over: the last GREEN_RUNS finished checks (drills skipped) all
    succeeded and all ran after the issue was opened. A green run means every station and page was checked and fine
    (live_katex_check.exit_code). The reason goes in a comment first, which escalation_close_guard.py asks for.
    Best effort: a failure here is printed, it is not an alarm."""
    try:
        runs = [r for r in json.loads(_gh(run, "run", "list", "-R", repo, "--workflow", LIVE_WORKFLOW, "--status",
                                          "completed", "-L", "10", "--json", "conclusion,createdAt,displayTitle,url"))
                if not str(r.get("displayTitle", "")).startswith("DRILL")][:GREEN_RUNS]
        if len(runs) < GREEN_RUNS or any(r.get("conclusion") != "success" for r in runs):
            return []
        since, closed = min(r["createdAt"] for r in runs), []
        for i in json.loads(_gh(run, "issue", "list", "-R", repo, "--state", "open", "--limit", "200", "--json",
                                "number,title,createdAt")):
            if LIVE_ISSUE.match(i["title"]) and i["createdAt"] < since:
                _gh(run, "issue", "comment", str(i["number"]), "-R", repo, "--body",
                    f"原因：页面已恢复，此后连续 {GREEN_RUNS} 次线上核对全部通过，自动关闭。\n" +
                    "\n".join(f"- {r['createdAt'][:10]} {r['url']}" for r in runs))
                _gh(run, "issue", "close", str(i["number"]), "-R", repo)
                closed.append(i["number"])
        return closed
    except Exception as e:
        print(f"::warning::recovered issues not closed: {type(e).__name__}", flush=True)
        return []


def body(problems: list[str]) -> str:
    return "\n".join([MARK, *(f"- {p}" for p in problems), "",
                      "由 scripts/station_monitor.py 自动维护：问题清单变了会补一条评论，全部恢复后自动关闭。"])


def _listed(text: str) -> list[str]:
    return sorted(x[2:] for x in (text or "").splitlines() if x.startswith("- "))


def sync_issue(repo: str, problems: list[str], run=subprocess.run) -> str:
    """-> 'ok' | 'opened' | 'updated' | 'unchanged' | 'closed'. A gh failure raises: the run must go red."""
    found = [i for i in json.loads(_gh(run, "issue", "list", "-R", repo, "--state", "open", "--limit", "200",
                                       "--json", "number,title,body,comments")) if i["title"] == TITLE]
    if not found:
        if not problems:
            return "ok"
        _gh(run, "issue", "create", "-R", repo, "--title", TITLE, "--body", body(problems))
        return "opened"
    issue, number = found[0], str(found[0]["number"])
    if not problems:
        _gh(run, "issue", "comment", number, "-R", repo, "--body", f"{MARK}\n原因：本次巡检全部正常，自动关闭。")
        _gh(run, "issue", "close", number, "-R", repo)
        return "closed"
    said = [issue.get("body") or ""] + [c["body"] for c in issue.get("comments") or [] if c["body"].startswith(MARK)]
    if _listed(said[-1]) == sorted(problems):
        return "unchanged"
    _gh(run, "issue", "comment", number, "-R", repo, "--body", body(problems))
    return "updated"


def main(argv=None, run=subprocess.run, today: dt.date | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--db", action="append", required=True, metavar="NAME=PATH")
    a = ap.parse_args(argv)
    dbs = {n: Path(p) for n, p in (s.split("=", 1) for s in a.db)}
    print("closed as recovered:", close_recovered(a.repo, run), flush=True)       # first: a closed one is no problem
    problems = collect(a.repo, dbs, today or dt.datetime.now(dt.timezone.utc).date(), run)
    print("\n".join(problems) or "选股站全部正常", flush=True)
    print("issue:", sync_issue(a.repo, problems, run), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
