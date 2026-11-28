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
CREATE TABLE IF NOT EXISTS person_sessions (
    token_hash TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS person_sessions_by_end ON person_sessions (expires_at);
"""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Sessions:
    def __init__(self, db, secret: "str | dict | KeyRing", minutes: int = 10) -> None:
        # Sessions use the newest key only: after a new key version, people simply sign in again.
        self.db, self.keyring, self.minutes = db, KeyRing(secret), minutes
        self._secret = self.keyring.secret
        self.db.executescript(SCHEMA)

    def _pad(self, sid: str, n: int) -> bytes:
        # A one-off key for this session only: the service secret mixed with the session's random id.
        return hmac.new(self._secret.encode(), f"session-seal:{sid}".encode(), hashlib.sha256).digest()[:n]

    def start(self, fin: str) -> str:
        if not valid_fin(fin):
            raise ValueError("A Fayda number is 12 digits.")
        sid = secrets.token_urlsafe(24)
        raw = fin.encode()
        sealed = bytes(a ^ b for a, b in zip(raw, self._pad(sid, len(raw))))
        token = f"{sid}.{base64.urlsafe_b64encode(sealed).decode().rstrip('=')}"
        self.db.execute("INSERT INTO person_sessions VALUES (?,?,?)",
                        (_hash(token), self.keyring.key(fin),
                         (_now() + timedelta(minutes=self.minutes)).isoformat()))
        return token

    def who(self, token: str) -> str | None:
        """The Fayda number this token was issued for, or None if it is unknown or has ended."""
        sid, dot, sealed = token.partition(".")
        if not (sid and dot and sealed):
            return None
        row = self.db.execute("SELECT fin_key, expires_at FROM person_sessions WHERE token_hash = ?",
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
        return fin

    def end(self, token: str) -> None:
        self.db.execute("DELETE FROM person_sessions WHERE token_hash = ?", (_hash(token),))

    def purge(self) -> int:
        """Remove sessions that have ended. Run from the jobs timer."""
        return self.db.execute("DELETE FROM person_sessions WHERE expires_at <= ?", (_now().isoformat(),)).rowcount
