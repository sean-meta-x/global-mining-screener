"""global katex v2 §1: model text (AI Review notes, AI Commodity Outlook notes) is rendered as markdown; a note
with several $ must not turn into a formula on any of the 7 stations (AU fixed the same bug in fix15).

Each station's real AI files are copied with every note replaced by a synthetic note full of $; the station's
entry file runs under AppTest in its own process (config.MARKET is fixed per process); no markdown AI line may
keep two unescaped $. Raw-HTML blocks (the Today cards) are not math-parsed and are not checked. Needs the
station DB (screener_<m>.db, from the db-latest release); skipped without it.
"""
import json
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKETS = ["ca", "us", "uk", "za", "id", "hk", "cn"]
DOLLAR_NOTE = "Target $1.20 vs spot $0.95; cash $12M covers 18 months, AISC US$2,450/oz"
UNESCAPED = re.compile(r"(?<!\\)\$")

RUNNER = r"""
import json, os, sys
from streamlit.testing.v1 import AppTest
at = AppTest.from_file(sys.argv[1], default_timeout=600)
at.run()
out = []
def walk(n):
    t = getattr(n, "type", "")
    v = getattr(n, "value", None) if t in ("markdown", "caption") else None
    if isinstance(v, str):
        out.append(v)
    ch = getattr(n, "children", None)
    if isinstance(ch, dict):
        for c in ch.values():
            walk(c)
walk(at.main)
print("@@" + json.dumps({"exc": [str(e.value)[:300] for e in at.exception], "md": out}))
"""


def _page_strings(market: str, ai_dir: str) -> dict:
    env = {**os.environ, "AI_OVERLAY_DIR": ai_dir, "DISABLE_SCHEDULER": "true"}
    r = subprocess.run([sys.executable, "-c", RUNNER, os.path.join(ROOT, f"app_{market}.py")], cwd=ROOT, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    line = next((ln for ln in r.stdout.splitlines() if ln.startswith("@@")), None)
    assert line, r.stderr[-2000:]
    return json.loads(line[2:])


@pytest.mark.parametrize("market", MARKETS)
def test_model_text_with_many_dollars(market, tmp_path):
    if not os.path.exists(os.path.join(ROOT, f"screener_{market}.db")):
        pytest.skip(f"screener_{market}.db not downloaded (gh release download db-latest)")
    review = json.load(open(os.path.join(ROOT, f"ai_overlay_{market}.json"), encoding="utf-8"))
    outlook = json.load(open(os.path.join(ROOT, "ai_outlook.json"), encoding="utf-8"))
    review["items"] = [{**it, "ai_note": DOLLAR_NOTE} for it in review["items"]]
    outlook["outlook"] = {k: {**v, "note": DOLLAR_NOTE} for k, v in outlook["outlook"].items()}
    (tmp_path / f"ai_overlay_{market}.json").write_text(json.dumps(review), encoding="utf-8")
    (tmp_path / "ai_outlook.json").write_text(json.dumps(outlook), encoding="utf-8")
    page = _page_strings(market, str(tmp_path))
    assert page["exc"] == []
    # fix27: every AI line is a raw HTML block with the note HTML-escaped — markdown (and so "$" math, *, _,
    # :red[], ...) never touches it; the note must be there verbatim
    import html
    lines = [s for s in page["md"] if s.startswith("<div class='ai-line'>")]
    assert len(lines) >= len(review["items"]) + len(outlook["outlook"]), "the synthetic notes did not reach the page"
    want = html.escape(DOLLAR_NOTE, quote=False)
    assert all(want in s and "\n" not in s for s in lines)
    stray = [s[:160] for s in page["md"] if "1.20" in s and "0.95" in s and not s.lstrip().startswith("<")]
    assert stray == []                                            # no AI text left in a markdown line
