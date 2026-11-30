"""Pilot tooling: random assignment and the four measures in the FaydaVerse brief.

Each eligible applicant is placed in the FINline group or the control group by a keyed
hash of their identity. The split is as good as random, cannot be chosen by staff, and puts
the same person in the same group every time they apply.

Learning approvals (off by default). A score trained only on people lenders approved never
learns whether the people it advised against would have repaid. A lender that agrees can let a
small random share of weak-band applicants in the FINline group be marked "approve anyway for
learning". The pick is a keyed hash, so staff cannot choose who gets it. It never changes the
score, never forces an approval, and is capped at 10%. Lenders must agree to it in writing first.

Measures (each reported for both groups):
  1. applicants with no bureau record who received a usable score
  2. approval rate
  3. on-time repayment of the first instalment
  4. time to a lending decision, and share of consents completed
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from statistics import median

from .db import Database, connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    lender_id TEXT NOT NULL,
    arm TEXT NOT NULL CHECK (arm IN ('finline', 'control')),
    has_bureau_record INTEGER NOT NULL,
    applied_at TEXT NOT NULL,
    consent_started INTEGER NOT NULL DEFAULT 0,
    consent_completed INTEGER NOT NULL DEFAULT 0,
    usable_score INTEGER,
    decided_at TEXT,
    approved INTEGER,
    first_instalment_on_time INTEGER,
    explored INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS applications_by_arm ON applications (arm);
CREATE INDEX IF NOT EXISTS applications_by_person ON applications (fin_key);
"""

ARMS = ("finline", "control")


def assign_arm(fin_key: str, salt: str) -> str:
    digest = hmac.new(salt.encode(), fin_key.encode(), hashlib.sha256).digest()
    return ARMS[digest[0] % 2]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class PilotLog:
    MAX_EXPLORE_SHARE = 0.10

    def __init__(self, db: str | Database = ":memory:", salt: str = "pilot-salt", *,
                 explore_share: float = 0.0, explore_lenders: tuple[str, ...] = ()) -> None:
        if not 0.0 <= explore_share <= self.MAX_EXPLORE_SHARE:
            raise ValueError(f"The learning share is between 0 and {self.MAX_EXPLORE_SHARE:.0%}.")
        self.db = connect(db)
        self.db.add_column("applications", "explored", "INTEGER NOT NULL DEFAULT 0")   # tables made before 0.9
        self.db.executescript(SCHEMA)
        self.explore_share, self.explore_lenders = explore_share, frozenset(explore_lenders)
        self._salt = salt

    def open_application(self, fin_key: str, lender_id: str, has_bureau_record: bool,
                         applied_at: str | None = None) -> tuple[str, str]:
        # The same person always stays in the same group, even after a new key version.
        earlier = self.db.execute("SELECT arm FROM applications WHERE fin_key = ? LIMIT 1", (fin_key,)).fetchone()
        arm = earlier["arm"] if earlier else assign_arm(fin_key, self._salt)
        app_id = secrets.token_hex(6)
        self.db.execute(
            "INSERT INTO applications (id, fin_key, lender_id, arm, has_bureau_record, applied_at) VALUES (?,?,?,?,?,?)",
            (app_id, fin_key, lender_id, arm, int(has_bureau_record), applied_at or _now()),
        )
        self.db.commit()
        return app_id, arm

    def pick_for_learning(self, fin_key: str, lender_id: str, token: str) -> bool:
        """For a weak-band check: should this applicant be marked "approve anyway for learning"?
        Only for lenders that agreed, only in the FINline group, and only by the keyed hash."""
        if self.explore_share <= 0 or lender_id not in self.explore_lenders:
            return False
        row = self.db.execute("SELECT id, explored FROM applications WHERE fin_key = ? AND lender_id = ? AND arm = 'finline' "
                              "ORDER BY applied_at DESC LIMIT 1", (fin_key, lender_id)).fetchone()
        if row is None:
            return False
        if row["explored"]:
            return True
        # Fixed per person and lender: opening more applications or consents cannot re-roll the pick.
        digest = hmac.new(self._salt.encode(), f"learn:{fin_key}:{lender_id}".encode(), hashlib.sha256).digest()
        if int.from_bytes(digest[:8], "big") / 2**64 >= self.explore_share:
            return False
        self.db.execute("UPDATE applications SET explored = 1 WHERE id = ?", (row["id"],))
        return True

    ALLOWED = {"consent_started", "consent_completed", "usable_score", "decided_at", "approved",
               "first_instalment_on_time"}

    def record(self, app_id: str, *, lender_id: str | None = None, **fields) -> None:
        """Update an application. Given a lender_id, only that lender's own application can change."""
        unknown = set(fields) - self.ALLOWED
        if unknown:
            raise ValueError(f"Unknown fields: {sorted(unknown)}")
        where, args = "id = ?", [app_id]
        if lender_id is not None:
            where, args = where + " AND lender_id = ?", args + [lender_id]
        if not fields:
            if self.db.execute(f"SELECT 1 FROM applications WHERE {where}", args).fetchone() is None:
                raise KeyError(app_id)
            return
        sets = ", ".join(f"{k} = ?" for k in fields)
        values = [int(v) if isinstance(v, bool) else v for v in fields.values()]
        cur = self.db.execute(f"UPDATE applications SET {sets} WHERE {where}", (*values, *args))
        if cur.rowcount == 0:
            raise KeyError(app_id)

    def follow(self, fin_key: str, lender_id: str, **fields) -> str | None:
        """Record what happened, for this person's latest undecided FINline-group application at this lender (opened
        in the last 60 days): consent started or completed, a usable score, the decision. Returns its id, if any."""
        since = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
        row = self.db.execute("SELECT id FROM applications WHERE fin_key = ? AND lender_id = ? AND arm = 'finline' "
                              "AND approved IS NULL AND applied_at >= ? ORDER BY applied_at DESC LIMIT 1",
                              (fin_key, lender_id, since)).fetchone()
        if row is None:
            return None
        self.record(row["id"], **fields)
        return row["id"]

    def for_lender(self, lender_id: str, limit: int = 200) -> list[dict]:
        """A lender's own pilot applications, newest first. No Fayda number."""
        rows = self.db.execute("SELECT id, arm, has_bureau_record, applied_at, consent_started, consent_completed, usable_score, "
                               "decided_at, approved, first_instalment_on_time FROM applications WHERE lender_id = ? "
                               "ORDER BY applied_at DESC LIMIT ?", (lender_id, limit))
        return [dict(r) for r in rows]

    def metrics(self) -> dict:
        out: dict = {}
        for arm in ARMS:
            rows = self.db.execute("SELECT * FROM applications WHERE arm = ?", (arm,)).fetchall()
            decided = [r for r in rows if r["approved"] is not None]
            approved = [r for r in decided if r["approved"] == 1]
            repaid_known = [r for r in approved if r["first_instalment_on_time"] is not None]
            no_record = [r for r in rows if r["has_bureau_record"] == 0]
            started = [r for r in rows if r["consent_started"] == 1]
            hours = [
                (datetime.fromisoformat(r["decided_at"]) - datetime.fromisoformat(r["applied_at"])).total_seconds() / 3600
                for r in decided if r["decided_at"]
            ]

            def share(part: list, whole: list) -> float | None:
                return round(len(part) / len(whole), 4) if whole else None

            out[arm] = {
                "applicants": len(rows),
                "no_bureau_record": len(no_record),
                "no_record_with_usable_score": sum(1 for r in no_record if r["usable_score"] == 1),
                # The pilot's core metric: approvals for people with no bureau record, with their first repayments as the guardrail
                "no_record_approval_rate": share([r for r in no_record if r["approved"] == 1],
                                                 [r for r in no_record if r["approved"] is not None]),
                "no_record_first_instalment_on_time_rate": share(
                    [r for r in no_record if r["approved"] == 1 and r["first_instalment_on_time"] == 1],
                    [r for r in no_record if r["approved"] == 1 and r["first_instalment_on_time"] is not None]),
                "decided": len(decided),
                "approval_rate": share(approved, decided),
                "first_instalment_on_time_rate": share(
                    [r for r in repaid_known if r["first_instalment_on_time"] == 1], repaid_known),
                "first_instalments_observed": len(repaid_known),
                "median_hours_to_decision": round(median(hours), 2) if hours else None,
                "consents_started": len(started),
                "consent_completion_rate": share([r for r in started if r["consent_completed"] == 1], started),
                "learning_approvals": sum(1 for r in rows if r["explored"]),
                "learning_first_instalment_on_time_rate": share(
                    [r for r in repaid_known if r["explored"] and r["first_instalment_on_time"] == 1],
                    [r for r in repaid_known if r["explored"]]),
            }
        return out
