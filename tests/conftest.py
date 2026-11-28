"""Run the whole test suite against PostgreSQL as well as SQLite.

    FAYDASCORE_TEST_PG=embedded python -m pytest -q      # starts a throwaway PostgreSQL (needs `pip install pgserver`)
    FAYDASCORE_TEST_PG=postgresql://user:pw@host/db python -m pytest -q    # an existing server (CI does this)

Every database the tests open (":memory:" or a file path) becomes its own PostgreSQL schema, so
tests stay apart from each other exactly as they do with SQLite files. Without the variable,
tests use SQLite.
"""
import hashlib
import os
import secrets
import tempfile
import weakref

import pytest

PG = os.environ.get("FAYDASCORE_TEST_PG")

if PG:
    from faydascore import db as _db

    if PG == "embedded":
        import pgserver
        _server = pgserver.get_server(tempfile.mkdtemp(prefix="faydascore-pg-"), cleanup_mode="delete")
        PG = _server.get_uri()

    _open: "weakref.WeakSet[_db.PgDatabase]" = weakref.WeakSet()
    _original_new = _db.Database.__new__

    def _new(cls, path=":memory:", *args, **kwargs):
        if cls is _db.Database and not _db._is_pg(path):
            name = "t_" + (secrets.token_hex(8) if path == ":memory:" else hashlib.sha1(str(path).encode()).hexdigest()[:16])
            obj = object.__new__(_db.PgDatabase)
            obj.__init__(PG, schema=name)
            _open.add(obj)
            return obj
        return _original_new(cls, path, *args, **kwargs)

    _db.Database.__new__ = _new

    @pytest.fixture(autouse=True)
    def _close_databases():
        yield
        for d in list(_open):
            try:
                d.close()
            except Exception:
                pass
