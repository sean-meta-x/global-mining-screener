"""Count rendered formulas (.katex) on the live station pages — alert only, never fails the run.

Same file in the AU station (australia-mining-screener) and the global stations (global-mining-screener).
Two "$" in one markdown string are read by Streamlit as a formula ("US$5,000" showed as "US5,000" on 12-03,
fix15). The tests check the markdown the app builds; this checks what the live page actually renders, on home
and every tab, with every expander opened. Run by .github/workflows/live-katex-check.yml after each daily
refresh, and by hand after a Streamlit upgrade (README).

    python scripts/live_katex_check.py [--site NAME=URL ...] [--attempts N]

Stations are checked one after another in one browser, one page at a time (Streamlit Community Cloud: no
parallel sessions); a station's attempts are 60 s apart. Prints one line per view. In GitHub Actions a count
> 0 (fix17), or a page that does not load on 2 consecutive attempts (fix19), is a ::warning:: annotation and
opens a GitHub issue keyed on station + kind + HKT day (global katex v2): if an issue with that title exists
(open or closed), none is opened. Exit code is always 0.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import re
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ai_freshness as af  # noqa: E402  (shared with the station repos: render helpers, READY_TEXT)

URL = "https://meta-mining-screener.streamlit.app/"
STATION = "AU"
READY = "当前筛选"                    # text on the home view once the app has rendered (every station)
MAX_EXPANDERS = 40
KINDS = {"katex": "text rendered as a formula", "load": "live page did not load",
         "ai": "AI text not rendered verbatim / AI panel not checked",
         "apperror": "the app shows an error / traceback",
         "version": "page version differs from origin/main (not deployed / stale process / failed start)",
         "timeout": "未检查（超时） / not checked before the workflow timeout"}
VERSION_RE = r"版本 ([0-9a-f]{7}|未知)"
LOADED_RE = r"已加载 ([0-9a-f]{7}|未知)"           # fix33 B
VERSION_WAIT_S, VERSION_POLL_S = 600, 60          # review: Cloud may still be redeploying
PROGRESS = "live_check_progress.json"
ESCALATED = "连续两天 / escalated"          # fix29 D3: the same issue (station + kind) on two days in a row
APP_ERROR_TEXT = ("This app has encountered an error", "Traceback (most recent call last)")
LOAD_FAILS_FOR_ISSUE = 2


def warn(msg: str) -> None:
    print(f"::warning title=live katex check::{msg}" if os.environ.get("GITHUB_ACTIONS") else f"WARNING {msg}",
          flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"- ⚠️ {msg}\n")


def issue_title(day: str, kind: str = "katex", station: str = STATION) -> str:
    """One issue per station, kind and HKT day: the title is the dedupe key."""
    return f"Live check [{station}]: {KINDS[kind]} ({day})"


ISSUE_LIMIT = 200                       # fix34d: issues listed per lookup (explicit; no search index)
ISSUE_URL = re.compile(r"^https://github\.com/[^/\s]+/[^/\s]+/issues/\d+$")   # fix34e 3
UNSURE = "升级判断未核"                  # fix34d/e: the escalation could not be decided -> the run is red


def _list_issues(run) -> list[dict]:
    """The newest ISSUE_LIMIT issues (open and closed; no search index), with createdAt and url."""
    r = run(["gh", "issue", "list", "--state", "all", "--limit", str(ISSUE_LIMIT), "--json", "title,createdAt,url"],
            capture_output=True, text=True, check=True)
    return json.loads(r.stdout or "[]")


def covers_yesterday(items: list[dict], day: str) -> bool:
    """fix34f: True when the oldest listed issue was created before the start of yesterday (HKT): then every
    issue of yesterday is in the list, so no match really means no issue yesterday."""
    start = dt.datetime.combine(dt.date.fromisoformat(day) - dt.timedelta(days=1), dt.time(0, 0),
                                tzinfo=dt.timezone(dt.timedelta(hours=8)))
    stamps = []
    for i in items:
        try:
            stamps.append(dt.datetime.fromisoformat(str(i.get("createdAt", "")).replace("Z", "+00:00")))
        except ValueError:
            return False                               # a list we cannot date does not prove coverage
    return bool(stamps) and min(stamps) < start


def _create(run, title: str, body: str, label: str | None) -> str:
    """gh issue create (with --label when given) -> the new issue's URL, or '' when gh printed none."""
    made = run(["gh", "issue", "create", "--title", title, "--body", body] + (["--label", label] if label else []),
               capture_output=True, text=True, check=True)
    out = (made.stdout or "").strip().splitlines()
    return out[-1].strip() if out else ""


def open_issue(body: str, day: str, run=subprocess.run, kind: str = "katex", station: str = STATION) -> str:
    """Open one GitHub issue per station + kind + day (gh CLI, GH_TOKEN from the workflow).
    -> 'opened' / 'opened, escalated' / 'exists' / '…升级判断未核…' / 'failed: …'. Any answer but 'opened' /
    'opened, escalated' / 'exists' makes the run red (exit_code).
    fix33 F / fix34d: the newest ISSUE_LIMIT issues are listed (no search index, which lags) and matched here; a
    full list without a match cannot rule yesterday's issue out -> 升级判断未核.
    fix34e: an escalation is created with --label in one step (the label is made at job start, ensure_label); if
    that fails the issue is still opened without the label -> 升级判断未核; the new issue's URL is checked."""
    title = issue_title(day, kind, station)
    yday = issue_title((dt.date.fromisoformat(day) - dt.timedelta(days=1)).isoformat(), kind, station)
    try:
        items = _list_issues(run)
        titles = {i.get("title") for i in items}
        if title in titles:
            return "exists"
        repeat = yday in titles
        # fix34f: a full list is fine when it reaches back before yesterday (HKT); only a full list that does not
        # cover yesterday leaves the escalation undecided (else every repo with 200+ issues would stay red)
        full = (not repeat) and len(items) >= ISSUE_LIMIT and not covers_yesterday(items, day)
        text = body + (f"\n\nSame issue yesterday ({yday}): escalated (fix29 D3)." if repeat else "")
        notes = []
        if repeat:
            try:
                url = _create(run, title, text, ESCALATED)
            except Exception as e:                     # the issue must still be opened — once
                notes.append(f"{UNSURE}: label step failed ({type(e).__name__})")
                again = {i.get("title"): i for i in _list_issues(run)}
                # fix34f: real gh rejects an unknown label before creating (drill #108/#109: one issue); should a
                # gh ever create first and fail after, the issue exists now and must not be opened twice
                url = again[title].get("url", "") if title in again else _create(run, title, text, None)
        else:
            url = _create(run, title, text, None)
        if not ISSUE_URL.match(url):
            notes.append(f"{UNSURE}: gh issue create gave no issue URL ({url[:60]!r})")
        if full:
            notes.append(f"{UNSURE}: {ISSUE_LIMIT} issues listed, none matched — yesterday's may lie beyond the list")
        if notes:
            return "opened, " + "; ".join(notes)
        return "opened, escalated" if repeat else "opened"
    except Exception as e:                      # alert only: never fail the job; say why (token, permission)
        why = getattr(e, "stderr", "") or str(e)
        return f"failed: {type(e).__name__}: {str(why).strip()[:200]}"


def ensure_label(run=subprocess.run) -> str:
    """fix34e 2: make sure the escalation label exists before any issue is created (job start)."""
    try:
        run(["gh", "label", "create", ESCALATED, "--force", "--color", "B60205",
             "--description", "fix29 D3: the same live-check issue two days in a row"],
            capture_output=True, text=True, check=True)
        return "ok"
    except Exception as e:
        return f"failed: {type(e).__name__}"


def exit_code(results: dict) -> int:
    """fix34b/d/e: the step is red when any site / page has a finding, was not checked, or an escalation is
    未核 — only 'ok' is green."""
    return 0 if all(v == "ok" for v in results.values()) else 1


def hkt_today() -> str:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date().isoformat()


AI_JSON = "ai_overlay_au.json"


def parse_sites(specs: list[str] | None) -> list[tuple[str, str]]:
    """['CA=https://…', …] -> [('CA', 'https://…'), …]; none given -> this repo's own station.
    A site may carry its AI file: 'CA=https://…|ai_overlay_ca.json' (fix27) — see ai_file()."""
    if not specs:
        return [(STATION, URL)]
    out = []
    for s in specs:
        name, _, url = s.partition("=")
        if not name or not url:
            raise SystemExit(f"--site wants NAME=URL, got {s!r}")
        out.append((name.strip(), url.strip()))
    return out


def ai_file(url: str, name: str) -> tuple[str, str | None]:
    """'https://…|ai_overlay_ca.json' -> (url, path); the repo's own station defaults to AI_JSON."""
    u, _, f = url.partition("|")
    return u, (f or (AI_JSON if name == STATION else None))


def app_error(frame) -> bool:
    """fix29 D4: the view shows Streamlit's error box or a traceback (e.g. a stale module after a deploy)."""
    try:
        text = frame.locator("body").inner_text()
    except Exception:
        return False
    return any(t in text for t in APP_ERROR_TEXT)


def count_katex(frame, where: str) -> int:
    """Open the expanders on the current view, then count rendered formulas; print the text around them."""
    for s in frame.locator("details:not([open]) > summary").all()[:MAX_EXPANDERS]:
        try:
            s.click(timeout=2000)
        except Exception:
            pass
    time.sleep(3)
    n = frame.locator(".katex").count()
    print(f"  {where}: .katex = {n}", flush=True)
    for i in range(min(n, 5)):
        try:
            txt = frame.locator(".katex").nth(i).locator("xpath=ancestor::*[self::p or self::div][1]").inner_text()
            print(f"    -> {txt[:160]!r}", flush=True)
        except Exception:
            pass
    return n


SLEEPING = "gone to sleep"                 # Community Cloud's page for an idle app
WAKE_BUTTON = "Yes, get this app back up!"   # the public button any visitor sees (not Manage app, no login)
WAKE_WAIT_S = 300


def page_state(text: str, ready: str = READY) -> str:
    """'ready' / 'over' (over capacity) / 'sleeping' / '' (still loading). fix34b: an empty `ready` never matches
    ("" is a substring of every text)."""
    if ready and ready in text:
        return "ready"
    if "over its resource limits" in text:
        return "over"
    if SLEEPING in text:
        return "sleeping"
    return ""


def app_frame(page, ready: str = READY):
    """The Streamlit app runs in an iframe on Community Cloud; wait until one frame shows `ready`. An idle app
    sleeps: press the public wake button once and wait up to WAKE_WAIT_S for it to come back."""
    woke, deadline = False, time.time() + 120
    while time.time() < deadline:
        time.sleep(3)
        for f in page.frames:
            try:
                state = page_state(f.locator("body").inner_text(timeout=3000), ready)
            except Exception:
                continue
            if state == "ready":
                return f, ""
            if state == "over":
                return None, "over capacity"
            if state == "sleeping" and not woke:
                try:
                    f.get_by_role("button", name=WAKE_BUTTON).click(timeout=10000)
                    print("  app was asleep: pressed the wake button", flush=True)
                    woke, deadline = True, time.time() + WAKE_WAIT_S
                except Exception:
                    pass
    return None, ("did not wake up" if woke else "did not load")


def ai_panel_check(frame, notes: dict) -> dict:
    """fix27 B1/B3: open the AI panels on the home view; the site counts as checked only if READY_TEXT is on
    the page; every source note must be rendered verbatim."""
    out = {"found": False, "mismatch": [], "panels": 0}
    panels = frame.locator("details").filter(has=frame.locator("summary", has_text=AI_SUMMARY)).all()
    out["panels"] = len(panels)
    for d in panels:
        try:
            if d.get_attribute("open") is None:                  # never close a panel that is already open
                d.locator("summary").first.click(timeout=3000)
        except Exception:
            pass
    time.sleep(3)
    text = frame.locator("body").inner_text()
    out["found"] = af.READY_TEXT in text
    if out["found"]:                       # fix30 B: count, dates, and only the .ai-line text
        lines = frame.locator(".ai-line").all_inner_texts()
        dates = re.findall(re.escape(af.READY_TEXT) + r" ([^；\n]+)", text)
        out["mismatch"] = af.ai_line_problems(lines, dates, notes)
    return out


# not anchored: a Streamlit expander summary's text starts with its icon name ("keyboard_arrow_right"); the
# 🤖 emoji keeps "Chain of AI…"/"Fair…" out (fix27, found on the live page)
AI_SUMMARY = re.compile(r"🤖 AI ")


def check_once(browser, url: str, notes: dict | None = None) -> tuple[dict | None, str]:
    """Home and every other tab the page has (the stations do not all have the same tabs). fix27: the AI
    panels are checked on home first; without READY_TEXT the attempt counts as not checked."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    try:
        page = ctx.new_page()
        page.goto(url, timeout=90000, wait_until="domcontentloaded")
        f, why = app_frame(page)
        if f is None:
            return None, why
        import re as _re
        _body = f.locator("body").inner_text()
        version = (_re.search(VERSION_RE, _body) or [None, ""])[1]                         # fix30 C
        loaded = (_re.search(LOADED_RE, _body) or [None, ""])[1]                           # fix33 B
        ai = ai_panel_check(f, notes or {})
        if not ai["found"]:
            return None, ("no AI panel on page" if not ai["panels"] else f"AI panel opened but no '{af.READY_TEXT}'")
        counts = {"home": count_katex(f, "home")}
        errors = ["home"] if app_error(f) else []
        tabs = f.locator("[role=tablist]").first.get_by_role("tab")     # the page's own tabs, not nested ones
        names = [t.strip() for t in tabs.all_inner_texts()]
        checked = 1
        for i, name in enumerate(names[1:], start=1):
            try:
                tabs.nth(i).click(timeout=10000)
            except Exception as e:                  # one tab that will not open is not "the page did not load"
                print(f"  {name}: could not open ({type(e).__name__})", flush=True)
                continue
            time.sleep(12)
            counts[name if name not in counts else f"{name} #{i}"] = count_katex(f, name)
            if app_error(f):
                errors.append(name)
            checked += 1
        print(f"  tabs checked {checked}/{len(names)}; AI notes not rendered verbatim: {len(ai['mismatch'])}",
              flush=True)
        return {"counts": counts, "tabs_checked": checked, "tabs_total": len(names), "ai_mismatch": ai["mismatch"],
                "app_errors": errors, "version": version, "loaded": loaded}, ""
    finally:
        ctx.close()


def check_site(browser, url: str, attempts: int, notes: dict | None = None) -> tuple[dict | None, str, int]:
    counts, why, fails, retried = None, "", 0, False
    for k in range(attempts):
        try:
            counts, why = check_once(browser, url, notes)
        except Exception as e:                  # a flaky load is retried, not a crash
            counts, why = None, f"{type(e).__name__}: {str(e)[:120]}"
        print(f"  attempt {k + 1}: {'ok' if counts is not None else why}", flush=True)
        if counts is not None and counts.get("ai_mismatch") and k + 1 < attempts and not retried:
            retried = True                      # the deploy may still be on yesterday's JSON: look once more
            time.sleep(120)
            continue
        if counts is not None:
            break
        fails += 1
        if k + 1 < attempts:
            time.sleep(60)
    return counts, why, fails


def main_sha7(root=None, run=subprocess.run) -> str:
    """fix30 C: origin/main's head (7 chars) — what every station should be running."""
    try:
        r = run(["git", "ls-remote", "origin", "refs/heads/main"], capture_output=True, text=True, check=True,
                cwd=root, timeout=60)
        return r.stdout.split()[0][:7] if r.stdout.strip() else ""
    except Exception:
        return ""


def page_version(browser, url: str, pattern: str = VERSION_RE) -> str:
    """Only the 版本 (or, with LOADED_RE, the 已加载 version) on the page (a light reload, for the re-polls)."""
    import re as _re
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    try:
        page = ctx.new_page()
        page.goto(url, timeout=90000, wait_until="domcontentloaded")
        f, _why = app_frame(page)
        return (_re.search(pattern, f.locator("body").inner_text()) or [None, ""])[1] if f else ""
    except Exception:
        return ""
    finally:
        ctx.close()


def settle_version(seen: str, expected: str, reread_page, reread_main, wait_s: int = VERSION_WAIT_S,
                   poll_s: int = VERSION_POLL_S, sleep=time.sleep) -> tuple[str, str]:
    """(page version, origin/main) after polling while they differ, up to wait_s; origin/main is re-read too."""
    waited = 0
    while expected and seen != expected and waited < wait_s:
        sleep(poll_s)
        waited += poll_s
        expected = reread_main() or expected
        seen = reread_page() or seen
    return seen, expected


def version_problem(page: str, expected: str, loaded: str) -> str:
    """'' only when the page runs origin/main on disk AND (fix33 B) finished loading it. fix34c: origin/main not
    read is 未核 (never a pass); the loaded version is required and '未知' / missing fails."""
    if not expected:
        return "版本未核: origin/main not read"
    if not page:
        return f"no '版本' on the page (origin/main {expected})"
    if page != expected:
        return f"page runs {page}, origin/main is {expected} (not deployed / stale process / failed start)"
    if loaded != expected:
        return f"code on disk is {page} but the process loaded {loaded or '(none shown)'} (partial / no reload)"
    return ""


def report_result(counts: dict | None, why: str, fails: int, attempts: int, in_actions: bool,
                  run=subprocess.run, day: str | None = None, station: str = STATION,
                  expected_version: str | None = None) -> str:
    """Warn, and in GitHub Actions open the day's issue for this station: formulas on the page, AI text not
    rendered verbatim, or the page / AI panel not checked on LOAD_FAILS_FOR_ISSUE consecutive attempts.
    -> 'ok' / 'katex: …' / 'ai: …' / 'load: …' / 'warned'. A site that was not checked is never reported as 0.
    `counts` is the check_once result ({'counts', 'tabs_checked', 'ai_mismatch'}) or a bare {view: n} (tests)."""
    ai_out = ""
    if counts is not None and "counts" in counts:
        res, counts = counts, counts["counts"]
        vp = (version_problem(res.get("version", ""), expected_version, res.get("loaded", ""))
              if expected_version is not None else "")            # None: no version check asked (other pages)
        if vp:                                                        # fix30 C
            msg = f"[{station}] version: {vp}"
            warn(msg)
            if in_actions:
                print("  issue:", open_issue(msg, day or hkt_today(), run=run, kind="version", station=station),
                      flush=True)
            ai_out = "version"
        if res.get("app_errors"):                                     # fix29 D4
            msg = f"[{station}] the app shows an error / traceback on: {', '.join(res['app_errors'])}"
            warn(msg)
            if in_actions:
                print("  issue:", open_issue(msg, day or hkt_today(), run=run, kind="apperror", station=station),
                      flush=True)
            ai_out = "apperror"
        if res.get("ai_mismatch"):
            msg = (f"[{station}] {len(res['ai_mismatch'])} AI note(s) not rendered verbatim: "
                   + " | ".join(n[:80] for n in res["ai_mismatch"][:5]))
            warn(msg)
            if in_actions:
                r = open_issue(msg, day or hkt_today(), run=run, kind="ai", station=station)
                print("  issue:", r, flush=True)
                ai_out = f"ai: {r}"
            else:
                ai_out = "warned"
    run_url = (f"{os.environ.get('GITHUB_SERVER_URL', '')}/{os.environ.get('GITHUB_REPOSITORY', '')}"
               f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")
    day = day or hkt_today()
    if counts is None:
        warn(f"[{station}] 未检查 / not checked ({why}) after {attempts} attempts")
        if fails >= LOAD_FAILS_FOR_ISSUE and in_actions:
            r = open_issue(f"[{station}] live page did not load on {fails} consecutive attempts, 60 s apart "
                           f"(last: {why})\n\nRun: {run_url}", day, run=run, kind="load", station=station)
            print("  issue:", r, flush=True)
            return f"load: {r}"
        return "warned"
    bad = {k: n for k, n in counts.items() if n}
    if not bad:
        print(f"  OK [{station}]: .katex = 0 " + ("on the page" if list(counts) == ["page"] else
                                                   f"on home and {len(counts) - 1} tabs"), flush=True)
        return ai_out or "ok"
    msg = (f"[{station}] text rendered as a formula (two $ in one markdown string): "
           + ", ".join(f"{k} {n}" for k, n in bad.items()))
    warn(msg)
    if not in_actions:
        return "warned"
    if ai_out:
        print(f"  also: {ai_out}", flush=True)
    r = open_issue(f"{msg}\n\nRun: {run_url}\n\nSee README, \"$\" read as a formula.", day, run=run, station=station)
    print("  issue:", r, flush=True)
    return f"katex: {r}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", action="append", help="NAME=URL, repeatable; default: this repo's station")
    ap.add_argument("--url", help="(old form) one URL for this repo's station")
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--page", action="append", help="fix32 D: NAME=URL|marker — another fund site page (load, "
                    "no app error, no formula); repeatable; no station checks")
    ap.add_argument("--finalize", action="store_true",
                    help="fix30 D: after the check step (if: always()), mark every site not yet checked 未检查（超时）")
    a = ap.parse_args()
    in_actions = bool(os.environ.get("GITHUB_ACTIONS"))
    if in_actions and not a.finalize:
        lab = ensure_label()                                             # fix34e 2
        print("escalation label:", lab, flush=True)
        if lab != "ok":                                                  # fix34f 3: visible in the run summary
            print(f"::warning title=escalation label::gh label create {ESCALATED!r} {lab} — escalations will be "
                  f"opened without the label and reported as {UNSURE}", flush=True)
    drill = drill_prefix()
    if a.page:
        sys.exit(exit_code(check_pages([(drill + n, u, m) for n, u, m in parse_pages(a.page)], a.attempts, in_actions)))
    sites = [(drill + n, u) for n, u in ([(STATION, a.url)] if a.url and not a.site else parse_sites(a.site))]
    root = Path(__file__).resolve().parent.parent
    if a.finalize:
        sys.exit(finalize([n for n, _ in sites], root / PROGRESS, in_actions))
    (root / PROGRESS).write_text("{}", encoding="utf-8")
    expected = main_sha7(root)
    print(f"origin/main: {expected or '(not read)'}", flush=True)
    from playwright.sync_api import sync_playwright
    results = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        try:
            for name, spec in sites:
                url, ai_json = ai_file(spec, name.removeprefix(drill))
                paths = (root / ai_json if ai_json else None, root / "ai_outlook.json")
                notes = {**af.source_notes(*paths), **af.source_meta(*paths)}         # fix30 B
                print(f"[{name}] {url}  (AI notes to compare: {len(notes['review']) + len(notes['outlook'])})", flush=True)
                counts, why, fails = check_site(b, url, a.attempts, notes)
                if counts is not None and expected and counts.get("version") != expected:
                    counts["version"], expected = settle_version(
                        counts.get("version", ""), expected, lambda: page_version(b, url), lambda: main_sha7(root))
                if counts is not None and expected and counts.get("loaded") != expected:     # fix34: loaded too
                    counts["loaded"], expected = settle_version(
                        counts.get("loaded", ""), expected, lambda: page_version(b, url, LOADED_RE),
                        lambda: main_sha7(root))
                results[name] = report_result(counts, why, fails, a.attempts, in_actions,
                                              station=name, expected_version=expected)
                (root / PROGRESS).write_text(json.dumps(results), encoding="utf-8")      # fix30 D
        finally:
            b.close()
    print("summary: " + ", ".join(f"{k} {v}" for k, v in results.items()), flush=True)
    sys.exit(exit_code(results))                                       # fix34b: findings make the step red


def drill_prefix(env=os.environ) -> str:
    """fix34c B: a drill run (workflow_dispatch check_minutes=1 sets DRILL=1) names every station 'DRILL-<name>',
    so its issues and results never count as a real station's (escalation, heartbeat)."""
    return "DRILL-" if env.get("DRILL") else ""


def parse_pages(specs: list[str] | None) -> list[tuple[str, str, str]]:
    """fix32 D: ['HQ=https://…|marker', …] -> [(name, url, marker)]; the marker is text the page shows once loaded."""
    out = []
    for s in specs or []:
        name, _, rest = s.partition("=")
        url, _, marker = rest.partition("|")
        if not name or not url or not marker:
            raise SystemExit(f"--page wants NAME=URL|marker, got {s!r}")
        out.append((name.strip(), url.strip(), marker.strip()))
    return out


def check_page(browser, url: str, marker: str) -> tuple[dict | None, str]:
    """fix32 D: a page of another fund site — it loads (waking it if asleep), shows no app error, renders no
    formula. -> ({'counts': {'page': n}, 'app_errors': [...], ...}, '') or (None, why)."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    try:
        page = ctx.new_page()
        page.goto(url, timeout=90000, wait_until="domcontentloaded")
        f, why = app_frame(page, marker)
        if f is None:
            return None, why
        time.sleep(5)
        return {"counts": {"page": count_katex(f, "page")}, "tabs_checked": 1, "tabs_total": 1, "ai_mismatch": [],
                "app_errors": ["page"] if app_error(f) else []}, ""
    finally:
        ctx.close()


def check_pages(pages: list[tuple[str, str, str]], attempts: int, in_actions: bool) -> dict:
    from playwright.sync_api import sync_playwright
    results = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        try:
            for name, url, marker in pages:
                print(f"[{name}] {url}  (ready when it shows {marker!r})", flush=True)
                res, why, fails = None, "", 0
                for k in range(attempts):
                    try:
                        res, why = check_page(b, url, marker)
                    except Exception as e:
                        res, why = None, f"{type(e).__name__}: {str(e)[:120]}"
                    print(f"  attempt {k + 1}: {'ok' if res is not None else why}", flush=True)
                    if res is not None:
                        break
                    fails += 1
                    if k + 1 < attempts:
                        time.sleep(60)
                results[name] = report_result(res, why, fails, attempts, in_actions, station=name)
        finally:
            b.close()
    print("pages: " + ", ".join(f"{k} {v}" for k, v in results.items()), flush=True)
    return results


def finalize(names: list[str], progress: Path, in_actions: bool, run=subprocess.run, day: str | None = None) -> int:
    """fix30 D: every site without a result in the progress file is 未检查（超时） and gets an issue; never 0."""
    try:
        done = json.loads(progress.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        done = {}
    missing = [n for n in names if n not in done]
    for n in missing:
        msg = f"[{n}] 未检查（超时） / not checked before the workflow timeout"
        warn(msg)
        if in_actions:
            print("  issue:", open_issue(msg, day or hkt_today(), run=run, kind="timeout", station=n), flush=True)
    print(f"finalize: {len(names) - len(missing)}/{len(names)} sites checked; not checked: {', '.join(missing) or '-'}",
          flush=True)
    return 1 if missing else 0


if __name__ == "__main__":
    main()
