"""fix29 C1: every protected test (tools/protected.py) ran and passed in this pytest run, read from the junit
report. Missing, skipped, xfailed, failed or errored = exit 1.

    python -m pytest --junitxml=junit.xml && python tools/check_protected.py junit.xml
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.protected import PROTECTED  # noqa: E402


def results(junit: str) -> dict[str, str]:
    """{'tests/test_x.py::test_y': 'passed' | 'skipped' | 'failed' | 'error'} (parametrised cases: worst wins)."""
    rank = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}
    out: dict[str, str] = {}
    for tc in ET.parse(junit).getroot().iter("testcase"):
        cls, name = tc.get("classname", ""), tc.get("name", "").split("[")[0]
        nodeid = cls.replace(".", "/") + ".py::" + name
        st = ("error" if tc.find("error") is not None else "failed" if tc.find("failure") is not None
              else "skipped" if tc.find("skipped") is not None else "passed")
        if rank[st] >= rank.get(out.get(nodeid, "passed"), 0) or nodeid not in out:
            out[nodeid] = st
    return out


def problems(junit: str) -> list[str]:
    got = results(junit)
    return [f"{n}: {got.get(n, 'did not run')}" for n in PROTECTED if got.get(n) != "passed"]


def main() -> int:
    junit = sys.argv[1] if len(sys.argv) > 1 else "junit.xml"
    if not Path(junit).is_file():                      # fix34 B2: no report is a failure, never a pass
        print(f"::error title=protected test::no junit report at {junit}: protected tests not shown to have run")
        return 1
    try:
        got = results(junit)
    except ET.ParseError as e:
        print(f"::error title=protected test::junit report unreadable ({e})")
        return 1
    for n in PROTECTED:                                # fix31b: one junit line per protected test in the CI log
        print(f"junit {got.get(n, 'did not run')}: {n}")
    bad = problems(junit)
    print(f"protected tests: {len(PROTECTED)}, not passed: {len(bad)}")
    for b in bad:
        print(f"::error title=protected test::{b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
