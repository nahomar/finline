"""Staff accounts for the lender console (version 0.19).

A lender's people sign in with their own name and password instead of sharing one API key. Two roles, the same
as the keys already have: an officer asks for consent, runs checks and records decisions; a manager also manages
the team and sees the reports. Every check a staff member runs records who ran it, in the audit trail.

  passwords   scrypt (n=2^14, r=8, p=1) with a 16-byte salt; never stored or logged in the clear
  sign-in     a wrong name or password gives one answer either way; 5 wrong tries lock the account for 15 minutes
  sessions    a random token, stored only as its SHA-256; 8 hours; signing out ends it at once
  team        only a manager adds or switches off staff, and only at their own lender; a lender keeps at least
              one active manager
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from base64 import b64decode, b64encode
from datetime import datetime, timedelta, timezone

from .db import connect

ROLES = ("officer", "manager")
SESSION_HOURS = 8
MAX_FAILS, LOCK_MINUTES = 5, 15
MIN_PASSWORD = 10
SCHEMA = """
CREATE TABLE IF NOT EXISTS staff (
    id TEXT PRIMARY KEY,
    lender_id TEXT NOT NULL,
    username TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    pw_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    failed INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT
);
CREATE TABLE IF NOT EXISTS staff_sessions (
    token_hash TEXT PRIMARY KEY,
    staff_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
"""


class StaffError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message

    def __reduce__(self):
        return (StaffError, (self.code, self.message))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${b64encode(salt).decode()}${b64encode(digest).decode()}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        got = hashlib.scrypt(password.encode(), salt=b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, b64decode(digest))


_DUMMY = hash_password("not a real password")   # so an unknown name costs the same time as a wrong password


class Staff:
    def __init__(self, db) -> None:
        self.db = connect(db)
        self.db.executescript(SCHEMA)

    # ---- accounts ------------------------------------------------------------------------------
    def add(self, lender_id: str, username: str, name: str, role: str, password: str, *, pw_hash: str | None = None) -> str:
        """pw_hash: an already hashed password (the demo's made-up accounts, hashed once per process)."""
        username = username.strip().lower()
        if role not in ROLES:
            raise StaffError("bad_role", f"A role is one of: {', '.join(ROLES)}.")
        if not username or len(username) > 80 or not name.strip():
            raise StaffError("bad_account", "Give a user name and a full name.")
        if len(password) < MIN_PASSWORD:
            raise StaffError("weak_password", f"A password has at least {MIN_PASSWORD} characters.")
        if self.db.execute("SELECT 1 FROM staff WHERE username = ?", (username,)).fetchone():
            raise StaffError("taken", "That user name is taken.")
        staff_id = "st_" + secrets.token_hex(6)
        self.db.execute("INSERT INTO staff (id, lender_id, username, name, role, pw_hash, created_at) VALUES (?,?,?,?,?,?,?)",
                        (staff_id, lender_id, username, name.strip(), role, pw_hash or hash_password(password),
                         _now().isoformat()))
        self.db.commit()
        return staff_id

    def team(self, lender_id: str) -> list[dict]:
        return [{"staff_id": r["id"], "username": r["username"], "name": r["name"], "role": r["role"],
                 "active": bool(r["active"]), "created_at": r["created_at"]}
                for r in self.db.execute("SELECT * FROM staff WHERE lender_id = ? ORDER BY created_at", (lender_id,))]

    def set_active(self, lender_id: str, staff_id: str, active: bool) -> None:
        r = self.db.execute("SELECT * FROM staff WHERE id = ? AND lender_id = ?", (staff_id, lender_id)).fetchone()
        if r is None:
            raise StaffError("no_staff", "No such staff member at this lender.")
        if not active and r["role"] == "manager":
            others = self.db.execute("SELECT COUNT(*) AS n FROM staff WHERE lender_id = ? AND role = 'manager' AND active = 1 "
                                     "AND id <> ?", (lender_id, staff_id)).fetchone()["n"]
            if others == 0:
                raise StaffError("last_manager", "A lender keeps at least one active manager.")
        with self.db.transaction():
            self.db.execute("UPDATE staff SET active = ? WHERE id = ?", (1 if active else 0, staff_id))
            if not active:   # switched off: signed out everywhere at once
                self.db.execute("DELETE FROM staff_sessions WHERE staff_id = ?", (staff_id,))

    # ---- sign-in ------------------------------------------------------------------------------
    def login(self, username: str, password: str) -> dict:
        r = self.db.execute("SELECT * FROM staff WHERE username = ?", (username.strip().lower(),)).fetchone()
        bad = StaffError("bad_login", "The user name or password is wrong.")
        if r is None:
            check_password(password, _DUMMY)
            raise bad
        if r["locked_until"] and datetime.fromisoformat(r["locked_until"]) > _now():
            raise StaffError("locked", f"Too many wrong tries. Try again after {LOCK_MINUTES} minutes.")
        if not check_password(password, r["pw_hash"]):
            fails = r["failed"] + 1
            until = (_now() + timedelta(minutes=LOCK_MINUTES)).isoformat() if fails >= MAX_FAILS else None
            self.db.execute("UPDATE staff SET failed = ?, locked_until = ? WHERE id = ?",
                            (0 if until else fails, until, r["id"]))
            self.db.commit()
            raise bad
        if not r["active"]:
            raise bad
        token = secrets.token_urlsafe(32)
        with self.db.transaction():
            self.db.execute("UPDATE staff SET failed = 0, locked_until = NULL WHERE id = ?", (r["id"],))
            self.db.execute("INSERT INTO staff_sessions VALUES (?,?,?,?)",
                            (hashlib.sha256(token.encode()).hexdigest(), r["id"], _now().isoformat(),
                             (_now() + timedelta(hours=SESSION_HOURS)).isoformat()))
        return {"token": token, "staff_id": r["id"], "name": r["name"], "role": r["role"], "lender_id": r["lender_id"],
                "hours": SESSION_HOURS}

    def who(self, token: str) -> dict | None:
        if not token:
            return None
        r = self.db.execute("SELECT s.id, s.lender_id, s.name, s.username, s.role, s.active, x.expires_at FROM staff_sessions x "
                            "JOIN staff s ON s.id = x.staff_id WHERE x.token_hash = ?",
                            (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if r is None or not r["active"] or datetime.fromisoformat(r["expires_at"]) <= _now():
            return None
        return {"staff_id": r["id"], "lender_id": r["lender_id"], "name": r["name"], "username": r["username"], "role": r["role"]}

    def logout(self, token: str) -> None:
        self.db.execute("DELETE FROM staff_sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))
        self.db.commit()

    def purge(self) -> int:
        cur = self.db.execute("DELETE FROM staff_sessions WHERE expires_at <= ?", (_now().isoformat(),))
        self.db.commit()
        return getattr(cur, "rowcount", 0) or 0
