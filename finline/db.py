"""One small storage interface, for SQLite or PostgreSQL.

Every part of the service stores data through `Database`. Give it a file path and it uses SQLite
(one server, the demo, the tests). Give it a postgresql:// address and it uses PostgreSQL, the
managed database a real service needs (backups, replicas, several servers at once).

Outside this file the statements are written in SQL that both understand (ON CONFLICT, CASE), with
"?" placeholders. The PostgreSQL class translates the rest: "?" becomes %s, SQLite's auto-numbered
keys become identity columns, REAL becomes double precision, and the two statements that differ
(tables, move_key) have their own versions. tests/ checks that no SQLite-only statement creeps
in elsewhere, and the whole test suite can run against PostgreSQL (see tests/conftest.py).

Why a wrapper: the web server answers requests on several threads at once. A bare SQLite
connection shared by threads can mix two writes, and the audit trail, where each entry carries
the hash of the one before, must never be written by two threads at once. Every call here holds
one lock, and results are read in full before the lock is released. `transaction()` also takes
SQLite's write lock, so a second process (for example `python -m finline.jobs`) waits its turn.
"""
from __future__ import annotations

import re
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Iterable, Iterator, Sequence


class Rows:
    """The result of one statement, already read in full."""

    def __init__(self, rows: list, rowcount: int, lastrowid: int | None) -> None:
        self._rows, self.rowcount, self.lastrowid = rows, rowcount, lastrowid

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list:
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


def _is_pg(path) -> bool:
    return isinstance(path, str) and path.startswith(("postgresql://", "postgres://"))


class Database:
    kind = "sqlite"

    def __new__(cls, path: str = ":memory:", *args, **kwargs):
        if cls is Database and _is_pg(path):
            return super().__new__(PgDatabase)
        return super().__new__(cls)

    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        # isolation_level=None: each statement outside transaction() is saved at once.
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=10)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._depth = 0
        if path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")      # readers do not wait for the writer
            self._conn.execute("PRAGMA synchronous=NORMAL")

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Rows:
        with self._lock:
            cur = self._conn.execute(sql, params)
            return Rows(cur.fetchall(), cur.rowcount, cur.lastrowid)

    def executemany(self, sql: str, seq: Iterable[Sequence[Any]]) -> Rows:
        with self.transaction():
            cur = self._conn.executemany(sql, seq)
            return Rows([], cur.rowcount, None)

    def executescript(self, script: str) -> None:
        with self._lock:
            self._conn.executescript(script)

    def commit(self) -> None:
        """Kept so older callers still work. Outside transaction() every statement is already saved."""

    @contextmanager
    def transaction(self) -> Iterator["Database"]:
        """The statements inside are saved together or not at all, and nothing else writes meanwhile."""
        with self._lock:
            outer = self._depth == 0
            if outer:
                self._conn.execute("BEGIN IMMEDIATE")
            self._depth += 1
            try:
                yield self
            except BaseException:
                self._depth -= 1
                if outer:
                    self._conn.execute("ROLLBACK")
                raise
            self._depth -= 1
            if outer:
                self._conn.execute("COMMIT")

    def iterdump(self) -> Iterator[str]:
        with self._lock:
            return iter(list(self._conn.iterdump()))

    # ---- the only SQLite-specific statements outside the table definitions ------------------
    # A PostgreSQL version of this class would write these two differently; nothing else changes.
    def tables(self) -> set[str]:
        return {r["name"] for r in self.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def move_key(self, table: str, column: str, new: str, old: list[str], extra: tuple[str, object] | None = None) -> None:
        """Point rows from any of the old values to the new one. Where a row with the new value already
        exists (a unique key would clash), the old row is dropped. extra narrows it, e.g. ("kind", "phone")."""
        if not old:
            return
        marks = ", ".join("?" * len(old))
        where, args = f"{column} IN ({marks})", list(old)
        if extra:
            where, args = f"{extra[0]} = ? AND " + where, [extra[1]] + args
        with self.transaction():
            self.execute(f"UPDATE OR IGNORE {table} SET {column} = ? WHERE {where}", [new] + args)
            self.execute(f"DELETE FROM {table} WHERE {where}", args)

    def add_column(self, table: str, column: str, declaration: str) -> None:
        """Bring a table made by an older version up to date."""
        with self._lock:
            have = {r["name"] for r in self.execute(f"PRAGMA table_info({table})")}
            if have and column not in have:   # no columns at all: the table is new and made complete
                self.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")


def connect(db: "str | Database") -> Database:
    """Accept either a path or an open Database, so modules can share one connection."""
    return db if isinstance(db, Database) else Database(db)


# ================================================================================ PostgreSQL
_WRITE_LOCK = 7_401_190   # one advisory lock: write transactions take turns, across threads and servers


def _translate_ddl(script: str) -> str:
    script = re.sub(r"\bINTEGER\s+PRIMARY\s+KEY(\s+AUTOINCREMENT)?", "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY",
                    script, flags=re.IGNORECASE)
    script = re.sub(r"\bINTEGER\b", "BIGINT", script)
    script = re.sub(r"\bREAL\b", "DOUBLE PRECISION", script)
    return re.sub(r"\bBLOB\b", "BYTEA", script)


def _translate(sql: str) -> str:
    """'?' placeholders become %s, and a literal % becomes %%, outside and inside quoted text.
    SQLite's null-safe comparison `x IS ?` is written `x IS NOT DISTINCT FROM %s` in PostgreSQL."""
    sql = re.sub(r"\bIS\s+NOT\s+\?", "IS DISTINCT FROM ?", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bIS\s+\?", "IS NOT DISTINCT FROM ?", sql, flags=re.IGNORECASE)
    out, quoted = [], False
    for ch in sql:
        if ch == "'":
            quoted = not quoted
            out.append(ch)
        elif ch == "%":
            out.append("%%")
        elif ch == "?" and not quoted:
            out.append("%s")
        else:
            out.append(ch)
    return "".join(out)


def _params(params: Sequence[Any]) -> list:
    return [int(p) if isinstance(p, bool) else p for p in params]   # SQLite keeps booleans as 0 and 1


class PgRow(tuple):
    """A row that can be read by position or by column name, like sqlite3.Row."""

    def __new__(cls, values, index: dict):
        row = super().__new__(cls, values)
        row._index = index
        return row

    def __getitem__(self, key):
        return tuple.__getitem__(self, self._index[key] if isinstance(key, str) else key)

    def keys(self):
        return list(self._index)


def _row_factory(cursor):
    index = {c.name: i for i, c in enumerate(cursor.description or [])}
    return lambda values: PgRow(values, index)


class PgDatabase(Database):
    """The same interface on PostgreSQL. One connection per process, used one call at a time (as with
    SQLite); run several server processes to spread the load. Write transactions also take one
    PostgreSQL advisory lock, so the audit trail stays a single chain across every process."""

    kind = "postgresql"

    def __init__(self, path: str | None = None, schema: str | None = None) -> None:
        if getattr(self, "_ready", False):
            return
        import psycopg
        from psycopg.types.numeric import FloatLoader
        self.path, self.schema, self._psycopg = path, schema, psycopg
        self._lock = threading.RLock()
        self._depth = 0
        extra = {"options": f"-c search_path={schema}"} if schema else {}
        if schema:
            if not re.fullmatch(r"[a-z_][a-z0-9_]{0,40}", schema):
                raise ValueError("A schema name is lower-case letters, digits and _.")
            with psycopg.connect(path, autocommit=True) as c:
                c.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        self._conn = psycopg.connect(path, autocommit=True, row_factory=_row_factory, **extra)
        self._conn.adapters.register_loader("numeric", FloatLoader)    # sums and averages as floats, as in SQLite
        self._ready = True

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _run(self, cur, sql: str, params: Sequence[Any]):
        if params:
            cur.execute(_translate(sql), _params(params))
        else:
            cur.execute(sql)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Rows:
        if self._depth == 0 and sql.lstrip().upper().startswith(("CREATE", "ALTER")):
            # Several servers starting together must not create the same table at the same moment: PostgreSQL's
            # IF NOT EXISTS is not safe against that race, so schema changes take the write lock too.
            with self.transaction():
                return self.execute(sql, params)
        with self._lock:
            with self._conn.cursor() as cur:
                if sql.lstrip().upper().startswith(("CREATE", "ALTER")):
                    sql = _translate_ddl(sql)
                self._run(cur, sql, params)
                rows = cur.fetchall() if cur.description else []
                return Rows(rows, cur.rowcount, None)

    def executemany(self, sql: str, seq: Iterable[Sequence[Any]]) -> Rows:
        with self.transaction():
            with self._conn.cursor() as cur:
                cur.executemany(_translate(sql), [_params(p) for p in seq])
                return Rows([], cur.rowcount, None)

    def executescript(self, script: str) -> None:
        with self.transaction():
            self._conn.execute(_translate_ddl(script))

    @contextmanager
    def transaction(self) -> Iterator["Database"]:
        with self._lock:
            outer = self._depth == 0
            if outer:
                self._conn.execute("BEGIN")
                self._conn.execute("SELECT pg_advisory_xact_lock(%s)", (_WRITE_LOCK,))
            self._depth += 1
            try:
                yield self
            except BaseException:
                self._depth -= 1
                if outer:
                    self._conn.execute("ROLLBACK")
                raise
            self._depth -= 1
            if outer:
                self._conn.execute("COMMIT")

    def iterdump(self) -> Iterator[str]:
        out = []
        with self._lock:
            for t in sorted(self.tables()):
                for r in self.execute(f"SELECT * FROM {t}"):
                    out.append(f"INSERT INTO {t} VALUES {tuple(r)!r};")
        return iter(out)

    def tables(self) -> set[str]:
        return {r["name"] for r in self.execute(
            "SELECT table_name AS name FROM information_schema.tables WHERE table_schema = current_schema()")}

    def move_key(self, table: str, column: str, new: str, old: list[str], extra: tuple[str, object] | None = None) -> None:
        if not old:
            return
        marks = ", ".join("?" * len(old))
        where, args = f"{column} IN ({marks})", list(old)
        if extra:
            where, args = f"{extra[0]} = ? AND " + where, [extra[1]] + args
        with self.transaction():
            for r in self.execute(f"SELECT ctid::text AS id FROM {table} WHERE {where}", args):
                # Each row on its own: where the new value would clash with a row already there, drop the old one.
                self._conn.execute("SAVEPOINT move_key")
                try:
                    self.execute(f"UPDATE {table} SET {column} = ? WHERE ctid = ?::tid", (new, r["id"]))
                    self._conn.execute("RELEASE SAVEPOINT move_key")
                except self._psycopg.errors.UniqueViolation:
                    self._conn.execute("ROLLBACK TO SAVEPOINT move_key")
                    self.execute(f"DELETE FROM {table} WHERE ctid = ?::tid", (r["id"],))

    def add_column(self, table: str, column: str, declaration: str) -> None:
        with self.transaction():   # look and add as one step, so two servers starting together cannot both add it
            have = {r["name"] for r in self.execute(
                "SELECT column_name AS name FROM information_schema.columns WHERE table_schema = current_schema() "
                "AND table_name = ?", (table,))}
            if have and column not in have:
                self.execute(f"ALTER TABLE {table} ADD COLUMN {column} {_translate_ddl(declaration)}")
