"""Sign-in sessions for people, kept in the database so a restart does not sign everyone out.

The Fayda number is still never stored. The token handed to the person carries their number
sealed with the service secret. The database holds only a hash of the token, the person's
keyed fingerprint and the time the session ends. Without the token, a copy of the database
cannot recover anyone's number.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from .identity import KeyRing, valid_fin

SCHEMA = """
CREATE TABLE IF NOT EXISTS {table} (
    token_hash TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    method TEXT NOT NULL DEFAULT 'code',
    started_at TEXT
);
CREATE INDEX IF NOT EXISTS {table}_by_end ON {table} (expires_at);
"""
TABLES = ("person_sessions", "login_tickets", "credential_offers", "credential_tokens")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Sessions:
    def __init__(self, db, secret: "str | dict | KeyRing", minutes: int = 10, table: str = "person_sessions") -> None:
        # Sessions use the newest key only: after a new key version, people simply sign in again.
        # The same sealed-token design serves short-lived one-use codes too, each in its own table so
        # a code of one kind can never be used as another (a wallet offer is never a sign-in).
        if table not in TABLES:
            raise ValueError(f"Unknown session table {table!r}")
        self.db, self.keyring, self.minutes, self.table = db, KeyRing(secret), minutes, table
        self._secret = self.keyring.secret
        self.db.executescript(SCHEMA.format(table=table))
        self.db.add_column(table, "method", "TEXT NOT NULL DEFAULT 'code'")     # tables made before 0.11
        self.db.add_column(table, "started_at", "TEXT")

    def _pad(self, sid: str, n: int) -> bytes:
        # A one-off key for this session only: the service secret mixed with the session's random id.
        label = "session-seal" if self.table == "person_sessions" else f"{self.table}-seal"
        return hmac.new(self._secret.encode(), f"{label}:{sid}".encode(), hashlib.sha256).digest()[:n]

    def start(self, fin: str, method: str = "code") -> str:
        """method: how the person proved who they are: "code" (a Fayda code) or "fayda_sign_in" (eSignet)."""
        if not valid_fin(fin):
            raise ValueError("A Fayda number is 12 digits.")
        sid = secrets.token_urlsafe(24)
        raw = fin.encode()
        sealed = bytes(a ^ b for a, b in zip(raw, self._pad(sid, len(raw))))
        token = f"{sid}.{base64.urlsafe_b64encode(sealed).decode().rstrip('=')}"
        now = _now()
        self.db.execute(f"INSERT INTO {self.table} (token_hash, fin_key, expires_at, method, started_at) VALUES (?,?,?,?,?)",
                        (_hash(token), self.keyring.key(fin), (now + timedelta(minutes=self.minutes)).isoformat(),
                         method, now.isoformat()))
        return token

    def who(self, token: str) -> str | None:
        """The Fayda number this token was issued for, or None if it is unknown or has ended."""
        found = self.info(token)
        return found["fin"] if found else None

    def info(self, token: str) -> dict | None:
        """The Fayda number, how the person signed in, and when. None if unknown or ended."""
        sid, dot, sealed = token.partition(".")
        if not (sid and dot and sealed):
            return None
        row = self.db.execute(f"SELECT fin_key, expires_at, method, started_at FROM {self.table} WHERE token_hash = ?",
                              (_hash(token),)).fetchone()
        if row is None:
            return None
        if datetime.fromisoformat(row["expires_at"]) <= _now():
            self.end(token)
            return None
        try:
            raw = base64.urlsafe_b64decode(sealed + "=" * (-len(sealed) % 4))
            fin = bytes(a ^ b for a, b in zip(raw, self._pad(sid, len(raw)))).decode()
        except (ValueError, UnicodeDecodeError):
            return None
        if not valid_fin(fin) or not hmac.compare_digest(self.keyring.key(fin), row["fin_key"]):
            return None
        return {"fin": fin, "method": row["method"], "started_at": row["started_at"]}

    def end(self, token: str) -> None:
        self.db.execute(f"DELETE FROM {self.table} WHERE token_hash = ?", (_hash(token),))

    def purge(self) -> int:
        """Remove sessions that have ended. Run from the jobs timer."""
        return self.db.execute(f"DELETE FROM {self.table} WHERE expires_at <= ?", (_now().isoformat(),)).rowcount

    def take(self, token: str) -> dict | None:
        """Use a one-use token: return who it was for, and end it at once."""
        with self.db.transaction():
            found = self.info(token)
            if found:
                self.end(token)
        return found
