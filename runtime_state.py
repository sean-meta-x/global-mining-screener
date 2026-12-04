"""State that must survive module reloads (fix30 C): the DB file this process reads.

The cloud app switches to the db-latest release copy at start; that used to be written into config.DB_PATH, so
config could not be reloaded (a reload reset it). It lives here now; this module is the one that is never reloaded
(tests/test_reload_own_modules.py). Everything reads the path through db_path().
"""
import config

_db_path = None


def db_path():
    """The DB this process reads: the release copy once use() was called, else config.DB_PATH."""
    return _db_path or config.DB_PATH


def use(path) -> None:
    global _db_path
    _db_path = path
