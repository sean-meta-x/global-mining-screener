"""site_version.py (fix30 C): the version read from .git, dependency-first reload, caches cleared once per version."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import site_version as sv  # noqa: E402


def test_sha7_from_ref_packed_refs_and_detached(tmp_path):
    g = tmp_path / ".git"
    (g / "refs" / "heads").mkdir(parents=True)
    (g / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (g / "refs" / "heads" / "main").write_text("0123456789abcdef\n", encoding="utf-8")
    assert sv.sha7(tmp_path) == "0123456"
    assert sv.caption(tmp_path, env={}) == "版本 0123456 · 已加载 未知"                 # fix33 B
    assert sv.caption(tmp_path, env={sv._STATE_KEY: "0123456"}) == "版本 0123456 · 已加载 0123456"
    (g / "refs" / "heads" / "main").unlink()
    (g / "packed-refs").write_text("# pack\nfedcba9876543210 refs/heads/main\n", encoding="utf-8")
    assert sv.sha7(tmp_path) == "fedcba9"
    (g / "HEAD").write_text("aaaabbbbcccc\n", encoding="utf-8")
    assert sv.sha7(tmp_path) == "aaaabbb"
    assert sv.sha7(tmp_path / "none") == "未知"


def test_from_import_sees_the_new_value_after_an_ordered_reload(tmp_path, monkeypatch):
    """`from A import x` in B: reloading B before A would keep the old x; reload_in_order reloads A first."""
    pkg = tmp_path / "fx30pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "a_mod.py").write_text("x = 1\n", encoding="utf-8")
    (pkg / "b_mod.py").write_text("from fx30pkg.a_mod import x\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    a = importlib.import_module("fx30pkg.a_mod")
    b = importlib.import_module("fx30pkg.b_mod")
    assert b.x == 1
    (pkg / "a_mod.py").write_text("x = 22  # new size: a same-size rewrite in the same second reuses the .pyc\n",
                                  encoding="utf-8")
    importlib.invalidate_caches()
    assert [m.__name__ for m in sv.reload_order([b, a])] == ["fx30pkg.a_mod", "fx30pkg.b_mod"]
    sv.reload_in_order([b, a])
    assert sys.modules["fx30pkg.b_mod"].x == 22
    assert {m.__name__ for m in sv.own_loaded(tmp_path)} >= {"fx30pkg", "fx30pkg.a_mod", "fx30pkg.b_mod"}


def test_caches_cleared_once_per_version(tmp_path):
    class C:
        n = 0

        def clear(self):
            C.n += 1

    class St:
        cache_data, cache_resource = C(), C()
    env = {}
    assert sv.new_version("abc1234", env) and not sv.new_version("abc1234", env) and sv.new_version("def5678", env)
    import os
    os.environ.pop(sv._STATE_KEY, None)
    assert sv.on_new_version(St, tmp_path) is True and C.n == 2          # both caches, once
    assert sv.on_new_version(St, tmp_path) is False and C.n == 2         # same version: nothing
    env = {}
    assert sv.on_new_version(St, tmp_path, reload_modules=False, env=env) and env[sv._STATE_KEY] == sv.sha7(tmp_path)
