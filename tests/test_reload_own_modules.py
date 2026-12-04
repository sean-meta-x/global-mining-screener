"""A push reruns the new app.py in the running process, which keeps the modules it imported before. Every
repo module app.py imports must therefore be importlib.reload-ed, or a new function in it is an AttributeError
on the live page (2026-11-17 site_theme; 2026-12-04 ai_freshness.review_line_html, fix27)."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOT_RELOADED = {"runtime_state"}        # fix30 C: holds the runtime DB path (config is reloaded now)


def test_every_repo_module_app_imports_is_reloaded():
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    own = {p.stem for p in ROOT.glob("*.py")}
    imported = {a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names if a.name in own}
    reloaded = {c.args[0].id for c in ast.walk(tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                and c.func.attr == "reload" and c.args and isinstance(c.args[0], ast.Name)}
    assert imported, "app.py imports no repo module? the test no longer looks at the right thing"
    # runtime_state holds the release DB path chosen at start: a reload would reset it, so it is exempt
    assert imported - reloaded - NOT_RELOADED == set(), f"imported but not reloaded: {sorted(imported - reloaded)}"


def test_the_release_db_path_survives_a_config_reload(tmp_path):
    """fix30 C: the path chosen at start lives in runtime_state, so reloading config no longer resets it."""
    import importlib
    import sys
    sys.path.insert(0, str(ROOT))
    import config
    import runtime_state
    before = runtime_state._db_path
    try:
        runtime_state.use(tmp_path / "release.db")
        importlib.reload(config)
        assert runtime_state.db_path() == tmp_path / "release.db"
        runtime_state.use(None)
        assert runtime_state.db_path() == config.DB_PATH
    finally:
        runtime_state.use(before)
