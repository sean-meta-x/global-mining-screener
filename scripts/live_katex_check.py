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
import time

URL = "https://meta-mining-screener.streamlit.app/"
STATION = "AU"
READY = "当前筛选"                    # text on the home view once the app has rendered (every station)
MAX_EXPANDERS = 40
KINDS = {"katex": "text rendered as a formula", "load": "live page did not load"}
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


def open_issue(body: str, day: str, run=subprocess.run, kind: str = "katex", station: str = STATION) -> str:
    """Open one GitHub issue per station + kind + day (gh CLI, GH_TOKEN from the workflow).
    -> 'opened' / 'exists' / 'failed: …'."""
    title = issue_title(day, kind, station)
    try:
        r = run(["gh", "issue", "list", "--state", "all", "--search", f'"{title}" in:title', "--json", "title",
                 "--limit", "20"], capture_output=True, text=True, check=True)
        if any(i.get("title") == title for i in json.loads(r.stdout or "[]")):
            return "exists"
        run(["gh", "issue", "create", "--title", title, "--body", body], capture_output=True, text=True, check=True)
        return "opened"
    except Exception as e:                      # alert only: never fail the job; say why (token, permission)
        why = getattr(e, "stderr", "") or str(e)
        return f"failed: {type(e).__name__}: {str(why).strip()[:200]}"


def hkt_today() -> str:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date().isoformat()


def parse_sites(specs: list[str] | None) -> list[tuple[str, str]]:
    """['CA=https://…', …] -> [('CA', 'https://…'), …]; none given -> this repo's own station."""
    if not specs:
        return [(STATION, URL)]
    out = []
    for s in specs:
        name, _, url = s.partition("=")
        if not name or not url:
            raise SystemExit(f"--site wants NAME=URL, got {s!r}")
        out.append((name.strip(), url.strip()))
    return out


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


def page_state(text: str) -> str:
    """'ready' / 'over' (over capacity) / 'sleeping' / '' (still loading)."""
    if READY in text:
        return "ready"
    if "over its resource limits" in text:
        return "over"
    if SLEEPING in text:
        return "sleeping"
    return ""


def app_frame(page):
    """The Streamlit app runs in an iframe on Community Cloud; wait until one frame shows READY. An idle app
    sleeps: press the public wake button once and wait up to WAKE_WAIT_S for it to come back."""
    woke, deadline = False, time.time() + 120
    while time.time() < deadline:
        time.sleep(3)
        for f in page.frames:
            try:
                state = page_state(f.locator("body").inner_text(timeout=3000))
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


def check_once(browser, url: str) -> tuple[dict | None, str]:
    """Home and every other tab the page has (the stations do not all have the same tabs)."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    try:
        page = ctx.new_page()
        page.goto(url, timeout=90000, wait_until="domcontentloaded")
        f, why = app_frame(page)
        if f is None:
            return None, why
        counts = {"home": count_katex(f, "home")}
        tabs = f.locator("[role=tablist]").first.get_by_role("tab")     # the page's own tabs, not nested ones
        names = [t.strip() for t in tabs.all_inner_texts()]
        for i, name in enumerate(names[1:], start=1):
            try:
                tabs.nth(i).click(timeout=10000)
            except Exception as e:                  # one tab that will not open is not "the page did not load"
                print(f"  {name}: could not open ({type(e).__name__})", flush=True)
                continue
            time.sleep(12)
            counts[name if name not in counts else f"{name} #{i}"] = count_katex(f, name)
        return counts, ""
    finally:
        ctx.close()


def check_site(browser, url: str, attempts: int) -> tuple[dict | None, str, int]:
    counts, why, fails = None, "", 0
    for k in range(attempts):
        try:
            counts, why = check_once(browser, url)
        except Exception as e:                  # a flaky load is retried, not a crash
            counts, why = None, f"{type(e).__name__}: {str(e)[:120]}"
        print(f"  attempt {k + 1}: {'ok' if counts is not None else why}", flush=True)
        if counts is not None:
            break
        fails += 1
        if k + 1 < attempts:
            time.sleep(60)
    return counts, why, fails


def report_result(counts: dict | None, why: str, fails: int, attempts: int, in_actions: bool,
                  run=subprocess.run, day: str | None = None, station: str = STATION) -> str:
    """Warn, and in GitHub Actions open the day's issue for this station: formulas on the page, or the page
    not loading on LOAD_FAILS_FOR_ISSUE consecutive attempts. -> 'ok' / 'katex: …' / 'load: …' / 'warned'."""
    run_url = (f"{os.environ.get('GITHUB_SERVER_URL', '')}/{os.environ.get('GITHUB_REPOSITORY', '')}"
               f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")
    day = day or hkt_today()
    if counts is None:
        warn(f"[{station}] live page not checked ({why}) after {attempts} attempts")
        if fails >= LOAD_FAILS_FOR_ISSUE and in_actions:
            r = open_issue(f"[{station}] live page did not load on {fails} consecutive attempts, 60 s apart "
                           f"(last: {why})\n\nRun: {run_url}", day, run=run, kind="load", station=station)
            print("  issue:", r, flush=True)
            return f"load: {r}"
        return "warned"
    bad = {k: n for k, n in counts.items() if n}
    if not bad:
        print(f"  OK [{station}]: .katex = 0 on home and {len(counts) - 1} tabs", flush=True)
        return "ok"
    msg = (f"[{station}] text rendered as a formula (two $ in one markdown string): "
           + ", ".join(f"{k} {n}" for k, n in bad.items()))
    warn(msg)
    if not in_actions:
        return "warned"
    r = open_issue(f"{msg}\n\nRun: {run_url}\n\nSee README, \"$\" read as a formula.", day, run=run, station=station)
    print("  issue:", r, flush=True)
    return f"katex: {r}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", action="append", help="NAME=URL, repeatable; default: this repo's station")
    ap.add_argument("--url", help="(old form) one URL for this repo's station")
    ap.add_argument("--attempts", type=int, default=3)
    a = ap.parse_args()
    sites = [(STATION, a.url)] if a.url and not a.site else parse_sites(a.site)
    from playwright.sync_api import sync_playwright
    results = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        try:
            for name, url in sites:
                print(f"[{name}] {url}", flush=True)
                counts, why, fails = check_site(b, url, a.attempts)
                results[name] = report_result(counts, why, fails, a.attempts, bool(os.environ.get("GITHUB_ACTIONS")),
                                              station=name)
        finally:
            b.close()
    print("summary: " + ", ".join(f"{k} {v}" for k, v in results.items()), flush=True)


if __name__ == "__main__":
    main()
