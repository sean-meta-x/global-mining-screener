"""The deployed version of a station and what changes with it (fix30 C; shared by the AU and global repos).

- sha7(): the git commit the app runs (read from .git, no git binary needed); the page shows "版本 <sha7>" and the
  live check compares it with origin/main (catches a deploy that did not happen, a stale process, a failed start).
- reload_in_order(): a push reruns the new app.py in the old process, which keeps the modules it imported before.
  Reload the station's own modules dependencies first, so `from A import x` in B sees the new x.
- new_version(): True once per process per version — then clear st.cache_data / st.cache_resource, so no object
  of an old class survives in a cache.
Standard library only.
"""
from __future__ import annotations

import ast
import importlib
import os
import sys
from pathlib import Path

LABEL = "版本"
_STATE_KEY = "SITE_VERSION_SEEN"           # os.environ: survives reruns and module reloads within the process


def sha7(root: str | os.PathLike | None = None) -> str:
    """The 7-char commit of the checkout at `root` (HEAD -> ref file or packed-refs), or '未知'."""
    git = Path(root or Path(__file__).resolve().parent) / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head[:7]
        ref = head[5:]
        f = git / ref
        if f.exists():
            return f.read_text(encoding="utf-8").strip()[:7]
        for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split()[0][:7]
    except OSError:
        pass
    return "未知"


LOADED = "已加载"


def loaded(env=os.environ) -> str:
    """fix33 B: the version whose reload (and cache clear) completed in this process — '未知' before the first."""
    return env.get(_STATE_KEY) or "未知"


def caption(root=None, env=os.environ) -> str:
    """'版本 <disk sha7> · 已加载 <loaded sha7>': the code on disk, and the code this process finished loading."""
    return f"{LABEL} {sha7(root)} · {LOADED} {loaded(env)}"


def _deps(mod, names: set[str]) -> set[str]:
    """Names in `names` that `mod`'s source imports (import a / from a import x / from a.b import y)."""
    try:
        tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, TypeError, ValueError):
        return set()
    out = set()
    for n in ast.walk(tree):
        found = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
        for name in found:
            parts = name.split(".")
            out |= {".".join(parts[:k]) for k in range(1, len(parts) + 1)} & names
    return out - {mod.__name__}


def reload_order(mods: list) -> list:
    """`mods` sorted so that every module comes after the modules (of `mods`) it imports; cycles keep input order."""
    by_name = {m.__name__: m for m in mods}
    names = set(by_name)
    deps = {n: _deps(m, names) for n, m in by_name.items()}
    done, order = set(), []

    def visit(n, path=()):
        if n in done or n in path:
            return
        for d in sorted(deps[n]):
            visit(d, path + (n,))
        done.add(n)
        order.append(by_name[n])
    for m in mods:
        visit(m.__name__)
    return order


def reload_in_order(mods: list, log=None) -> list:
    """Reload `mods` dependencies first; a module that fails to reload is logged, the rest still reload."""
    out = []
    for m in reload_order(mods):
        try:
            out.append(importlib.reload(m))
        except Exception as e:
            if log:
                log(f"reload of {m.__name__} failed: {e}")
    return out


def own_loaded(root: str | os.PathLike, skip: set[str] = frozenset()) -> list:
    """Loaded modules whose file is under `root` (the station's own code), except `skip` and __main__."""
    base = Path(root).resolve()
    out = []
    for name, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None)
        if not f or name in skip or name == "__main__" or "site-packages" in f:
            continue
        try:
            p = Path(f).resolve()
            # fix34f: never the test suite — reloading tests/conftest.py re-ran it inside a pytest session and
            # emptied the CI skip guard's list (fix34 B1 drill, run 47301152571)
            if not p.is_relative_to(base) or p.name == "conftest.py" or p.relative_to(base).parts[0] == "tests":
                continue
            if p.exists():
                out.append(m)
        except OSError:
            continue
    return out


def new_version(sha: str, env=os.environ) -> bool:
    """True the first time this process sees `sha` (a fresh process, or the first run after a deploy)."""
    if env.get(_STATE_KEY) == sha:
        return False
    env[_STATE_KEY] = sha
    return True


def on_new_version(st, root, skip: set[str] = frozenset(), log=None, reload_modules: bool = True,
                   env=os.environ) -> bool:
    """Once per process per version: reload the station's own modules in order (unless the app has its own
    reloader) and clear Streamlit's caches. The marker is set after the work (review: a concurrent session must
    not run on half-reloaded modules believing the reload is done)."""
    sha = sha7(root)
    if env.get(_STATE_KEY) == sha:
        return False
    if reload_modules:
        reload_in_order(own_loaded(root, skip), log)
    for c in (getattr(st, "cache_data", None), getattr(st, "cache_resource", None)):
        try:
            c.clear()
        except Exception as e:
            if log:
                log(f"cache clear failed: {e}")
    env[_STATE_KEY] = sha
    return True
