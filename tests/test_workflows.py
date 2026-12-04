"""fix34g/h: the global live-check workflow — drill input, DRILL marker, issues: write, orphan-proof timeouts;
the test-count script."""
import os
import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _wf(name):
    return yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8"))


def test_drill_input_is_a_fixed_choice_and_marked():
    """fix34h 4: only the normal limit (185 — seven stations need it) or 1; 1 => run-name DRILL and DRILL=1."""
    wf = _wf("live-katex-check.yml")
    on = wf.get("on", wf.get(True))
    inp = on["workflow_dispatch"]["inputs"]["check_minutes"]
    assert inp["type"] == "choice" and inp["options"] == ["185", "1"] and inp["default"] == "185"
    assert wf["run-name"].startswith("${{ inputs.check_minutes == '1' && 'DRILL")
    assert wf["jobs"]["katex"]["env"]["DRILL"] == "${{ inputs.check_minutes == '1' && '1' || '' }}"
    assert wf["permissions"]["issues"] == "write"


def test_checkers_are_killed_inside_the_step_limit():
    steps = {s.get("name"): s for s in _wf("live-katex-check.yml")["jobs"]["katex"]["steps"]}
    assert steps["Count .katex on home and every tab, 7 stations"]["run"].startswith(
        'timeout -s KILL "$(( CHECK_MINUTES * 60 - 10 ))"')
    post = {s.get("name"): s for s in _wf("post-deploy.yml")["jobs"]["check"]["steps"]}
    assert post["Check the 7 stations (incl. version)"]["run"].startswith("timeout -s KILL 11090 ")


def test_test_count_script_rejects_bad_counts():
    bash = shutil.which("bash")
    assert bash, "bash is needed"
    script = str(ROOT / "tools" / "test_count_check.sh")
    for head, base in [("120", "0"), ("120", ""), ("120", "12\n13"), ("120", "abc"), ("119", "120"), ("", "120")]:
        r = subprocess.run([bash, script], env={**os.environ, "HEAD_N": head, "BASE_N": base},
                           capture_output=True, text=True, encoding="utf-8")
        assert r.returncode != 0, (head, base)
    r = subprocess.run([bash, script], env={**os.environ, "HEAD_N": "120", "BASE_N": "118"},
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0
