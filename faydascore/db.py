"""One small storage interface.

Every part of the service stores data through `Database`. Today it wraps one SQLite file. The
calls it offers (execute, executemany, executescript, transaction, tables, move_key) are the ones
a PostgreSQL version would need to provide. Outside this file the statements are written in SQL
that both understand (ON CONFLICT, CASE). What a PostgreSQL version would still change: the "?"
placeholders (its drivers use %s, which this class could translate), and the table definitions
(INTEGER PRIMARY KEY AUTOINCREMENT becomes an identity column). tests/ checks that no other
SQLite-only statement creeps back in.

Why a wrapper: the web server answers requests on several threads at once. A bare SQLite
connection shared by threads can mix two writes, and the audit trail, where each entry carries
the hash of the one before, must never be written by two threads at once. Every call here holds
one lock, and results are read in full before the lock is released. `transaction()` also takes
SQLite's write lock, so a second process (for example `python -m faydascore.jobs`) waits its turn.
"""
from __future__ import annotations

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


class Database:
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
