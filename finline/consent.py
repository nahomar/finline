"""Consent records and the audit trail.

A consent is one person allowing one named lender to see their repayment record, for one
stated purpose, until a fixed date. It only becomes active after a successful Fayda check.

Every event is written to an audit trail in which each entry carries the hash of the one
before it, so a changed or deleted entry can be detected.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from . import deadlines
from .db import Database, connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS consents (
    id TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    lender_id TEXT NOT NULL,
    purpose TEXT NOT NULL,
    txn_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'active', 'revoked')),
    kind TEXT NOT NULL DEFAULT 'application',
    history_months INTEGER NOT NULL DEFAULT 36,
    max_checks INTEGER NOT NULL DEFAULT 3,
    identity_fields TEXT NOT NULL DEFAULT '',
    extra_data TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS languages (
    fin_key TEXT PRIMARY KEY,
    lang TEXT NOT NULL,
    set_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alert_state (
    consent_id TEXT PRIMARY KEY,
    codes TEXT NOT NULL,
    checked_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    event TEXT NOT NULL,
    fin_key TEXT,
    lender_id TEXT,
    consent_id TEXT,
    detail TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS disputes (
    id TEXT PRIMARY KEY,
    ts TEXT NOT NULL,
    fin_key TEXT NOT NULL,
    lender_id TEXT NOT NULL,
    loan_id TEXT NOT NULL,
    message TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT 'other',
    status TEXT NOT NULL DEFAULT 'open',
    answer TEXT,
    answered_at TEXT
);
CREATE TABLE IF NOT EXISTS correction_notices (
    id TEXT PRIMARY KEY,
    lender_id TEXT NOT NULL,
    dispute_id TEXT NOT NULL,
    corrected_by TEXT NOT NULL,
    loan_id TEXT NOT NULL,
    consent_ids TEXT NOT NULL,
    created_at TEXT NOT NULL,
    seen_at TEXT
);
CREATE TABLE IF NOT EXISTS freezes (
    fin_key TEXT PRIMARY KEY,
    since TEXT NOT NULL,
    unlock_at TEXT,
    unlock_txn TEXT
);
CREATE TABLE IF NOT EXISTS fraud_alerts (
    fin_key TEXT PRIMARY KEY,
    since TEXT NOT NULL,
    until TEXT NOT NULL,
    reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_anchor (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    seq INTEGER NOT NULL,
    hash TEXT NOT NULL,
    purged_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_by_person ON audit (fin_key, event, ts);
CREATE INDEX IF NOT EXISTS audit_by_event ON audit (event, ts);
CREATE INDEX IF NOT EXISTS audit_by_lender ON audit (lender_id, event, ts);
CREATE INDEX IF NOT EXISTS consents_by_person ON consents (fin_key, status);
CREATE INDEX IF NOT EXISTS disputes_by_person ON disputes (fin_key, status);
CREATE INDEX IF NOT EXISTS disputes_by_lender ON disputes (lender_id);
"""

MIN_AUDIT_KEEP_DAYS = 30   # the audit trail is never cut shorter than this

FRAUD_ALERT_DAYS = 365    # as a US initial fraud alert: lenders are told to check it is really the person

# Standard reasons a person gives for a dispute (as the US dispute system codes them), so disputes
# can be routed, counted per lender, and acted on. identity_theft also sets a fraud alert.
DISPUTE_REASONS = ("not_mine", "paid_on_time", "wrong_amount", "wrong_dates", "shown_open_but_closed",
                   "identity_theft", "other")

MAX_CONSENT_DAYS = 30
# Three kinds of consent:
#   application  one lender, one purpose, at most 30 days and a few checks: deciding one loan
#   repeat       a lender the person already borrows from may look before each new loan, for up to 6 months,
#                at most 4 times in any 30 days. One Fayda check covers it all, so a person who borrows often
#                approves once (FaydaVerse charges "five to 10 cents" a check; the reports do not say in which
#                currency). Never Fayda's form details.
#                The person sees every look and can stop it at any time: withdrawing it, or locking the record,
#                which stops repeat checks at once
#   alerts       a lender that already lends to the person may ask, at most once a day for up to a year,
#                whether they have fallen behind elsewhere. Yes/no alerts only, no score and no loans.
#                Asked for separately, withdrawable at any time, and switched off until a lawyer confirms it
KINDS = ("application", "repeat", "alerts")
REPEAT_MAX_DAYS = 183             # six months
REPEAT_CHECKS_PER_30_DAYS = 4
REPEAT_MAX_CHECKS = 24            # 4 a month for 6 months
MAX_DAYS = {"application": MAX_CONSENT_DAYS, "repeat": REPEAT_MAX_DAYS, "alerts": 365}
MAX_CHECKS = 3                    # one application needs a check, perhaps a second after the person adds a loan
HISTORY_MONTHS = (6, 60)          # how far back a lender may ask to see; 36 unless it asks otherwise
# Details a lender may ask Fayda to fill in on its application form, each one agreed by the person.
# Never the photo or fingerprints, and never the Fayda number itself (the lender already typed it).
IDENTITY_FIELDS = ("name", "birthdate", "gender", "address", "phone_number")
# Wider data a lender may ask for on top of the repayment record, each one shown to the person (payments.py).
EXTRA_DATA = ("regular_payments",)

# A lock lifts only a day after the person asks. Someone who has stolen or swapped the person's SIM
# could otherwise unlock and borrow in minutes. Locking again during the wait cancels the unlock.
UNLOCK_WAIT_HOURS = 24
RECENT_UNLOCK_DAYS = 7    # for a week after a lock lifts, every check tells the lender


def now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Consent:
    id: str
    fin_key: str
    lender_id: str
    purpose: str
    txn_id: str
    created_at: datetime
    expires_at: datetime
    status: str
    kind: str = "application"
    history_months: int = 36              # how far back the record may go (consent_record.in_window)
    max_checks: int = 3                   # checks this consent allows in all (application consents)
    identity_fields: tuple[str, ...] = ()  # Fayda-verified details the person agreed to give this lender
    extra_data: tuple[str, ...] = ()       # wider data the person agreed to share as well (EXTRA_DATA)

    def is_active(self, at: datetime | None = None) -> bool:
        return self.status == "active" and (at or now()) < self.expires_at


def _match(fin_key: str | list[str]) -> tuple[str, list[str]]:
    """SQL to find a person's rows under one fingerprint or under several key versions."""
    keys = [fin_key] if isinstance(fin_key, str) else list(fin_key)
    return f"fin_key IN ({', '.join('?' * len(keys))})", keys


def _entry_hash(prev: str, r, key: bytes | None = None) -> str:
    """With a key (always, in the service) the chain is an HMAC: someone who can write to the database but
    does not hold the key cannot recompute it after changing or removing an entry."""
    payload = "|".join([prev, r["ts"], r["event"], r["fin_key"] or "", r["lender_id"] or "",
                        r["consent_id"] or "", r["detail"]]).encode()
    return hmac.new(key, payload, hashlib.sha256).hexdigest() if key else hashlib.sha256(payload).hexdigest()


class ConsentStore:
    VERIFY_BATCH = 5000

    def __init__(self, db: str | Database = ":memory:", chain_key: bytes | None = None) -> None:
        self.db = connect(db)
        self._chain_key = chain_key
        self.db.add_column("disputes", "reason", "TEXT NOT NULL DEFAULT 'other'")   # tables made before 0.9
        self.db.add_column("freezes", "unlock_at", "TEXT")                          # tables made before 0.10
        self.db.add_column("freezes", "unlock_txn", "TEXT")
        self.db.add_column("consents", "kind", "TEXT NOT NULL DEFAULT 'application'")   # tables made before 0.13
        self.db.add_column("consents", "history_months", "INTEGER NOT NULL DEFAULT 36")  # tables made before 0.17
        self.db.add_column("consents", "max_checks", "INTEGER NOT NULL DEFAULT 3")
        self.db.add_column("consents", "identity_fields", "TEXT NOT NULL DEFAULT ''")
        self.db.add_column("consents", "extra_data", "TEXT NOT NULL DEFAULT ''")   # tables made before 0.18
        self.db.executescript(SCHEMA)
        self._checked: tuple[int, str] | None = None   # last entry the quick check has reached
        self.listeners: list = []   # called with each new entry, inside its transaction (webhooks: integrations.py)

    # ---- audit trail ---------------------------------------------------------------
    def log(self, event: str, *, fin_key: str | None = None, lender_id: str | None = None,
            consent_id: str | None = None, detail: dict | None = None) -> None:
        # Reading the last hash and adding the new entry happen as one step, so two requests
        # at the same moment cannot both chain onto the same entry.
        with self.db.transaction():
            row = self.db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            if row is None:
                row = self.db.execute("SELECT hash FROM audit_anchor WHERE id = 1").fetchone()
            prev = row["hash"] if row else "genesis"
            entry = {"ts": now().isoformat(), "event": event, "fin_key": fin_key, "lender_id": lender_id,
                     "consent_id": consent_id, "detail": json.dumps(detail or {}, sort_keys=True)}
            self.db.execute(
                "INSERT INTO audit (ts, event, fin_key, lender_id, consent_id, detail, prev_hash, hash) VALUES (?,?,?,?,?,?,?,?)",
                (entry["ts"], event, fin_key, lender_id, consent_id, entry["detail"], prev, _entry_hash(prev, entry, self._chain_key)),
            )
            for listener in self.listeners:
                listener(event, fin_key, lender_id, consent_id, detail or {})

    def verify_audit_chain(self, *, quick: bool = False) -> bool:
        """Check that no entry was changed or removed. The full check reads every entry; run it
        from the jobs timer. The quick check (used by /health) reads only entries added since
        its last run, so it stays fast however long the trail grows."""
        anchor = self.db.execute("SELECT seq, hash FROM audit_anchor WHERE id = 1").fetchone()
        after, prev = (anchor["seq"], anchor["hash"]) if anchor else (0, "genesis")
        if anchor and not any(json.loads(r["detail"]).get("anchor_hash") == anchor["hash"]
                              and json.loads(r["detail"]).get("up_to_entry") == anchor["seq"]
                              for r in self.db.execute("SELECT detail FROM audit WHERE event = 'audit_purged'")):
            self._checked = None
            return False   # an anchor that no logged purge explains was written by hand
        if quick and self._checked is not None and self._checked[0] >= after:
            still = self.db.execute("SELECT hash FROM audit WHERE seq = ?", (self._checked[0],)).fetchone()
            if still is not None and still["hash"] == self._checked[1]:
                after, prev = self._checked
        last, cursor = None, after
        while True:   # in batches, so a trail of millions of entries never sits in memory at once
            batch = self.db.execute("SELECT * FROM audit WHERE seq > ? ORDER BY seq LIMIT ?", (cursor, self.VERIFY_BATCH)).fetchall()
            for r in batch:
                if r["prev_hash"] != prev or r["hash"] != _entry_hash(prev, r, self._chain_key):
                    self._checked = None
                    return False
                prev, last, cursor = r["hash"], (r["seq"], r["hash"]), r["seq"]
            if len(batch) < self.VERIFY_BATCH:
                break
        if last is not None:
            self._checked = last
        return True

    def head(self) -> dict:
        """The newest entry and its hash. Keep a copy somewhere the database's owner cannot change: anything
        rewritten before that point then shows, even with the key."""
        r = self.db.execute("SELECT seq, ts, hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
        return {"entry": r["seq"], "at": r["ts"], "hash": r["hash"]} if r else {"entry": 0, "at": None, "hash": "genesis"}

    def purge(self, older_than_days: int) -> int:
        """Remove audit entries older than this many days. The chain stays checkable: the hash
        of the last removed entry becomes the new starting point. The removal is itself logged."""
        if older_than_days < MIN_AUDIT_KEEP_DAYS:
            raise ValueError(f"Keep at least {MIN_AUDIT_KEEP_DAYS} days of audit trail.")
        cut = (now() - timedelta(days=older_than_days)).isoformat()
        with self.db.transaction():
            # Never into the entries of a consent still in force, or of a dispute still open: they prove the consent
            # was given, count its checks, and back the dispute (Data Protection Proclamation 1321/2024, Art. 8).
            guard = self.db.execute(
                "SELECT MIN(a.seq) AS s FROM audit a WHERE a.consent_id IN (SELECT id FROM consents WHERE status IN "
                "('pending', 'active') AND expires_at > ?) OR (a.event = 'dispute_opened' AND a.fin_key IN "
                "(SELECT fin_key FROM disputes WHERE status = 'open'))", (now().isoformat(),)).fetchone()["s"]
            last = self.db.execute("SELECT seq, hash FROM audit WHERE ts < ?" + (" AND seq < ?" if guard else "")
                                   + " ORDER BY seq DESC LIMIT 1", (cut, guard) if guard else (cut,)).fetchone()
            if last is None:
                return 0
            removed = self.db.execute("DELETE FROM audit WHERE seq <= ?", (last["seq"],)).rowcount
            self.db.execute("INSERT INTO audit_anchor (id, seq, hash, purged_at) VALUES (1, ?, ?, ?) "
                            "ON CONFLICT(id) DO UPDATE SET seq = excluded.seq, hash = excluded.hash, "
                            "purged_at = excluded.purged_at", (last["seq"], last["hash"], now().isoformat()))
            self.log("audit_purged", detail={"removed": removed, "older_than_days": older_than_days,
                                             "up_to_entry": last["seq"], "anchor_hash": last["hash"]})
        return removed

    def history_for(self, fin_key: str | list[str]) -> list[dict]:
        """What a person is entitled to see: every event that concerned them (under any key version)."""
        where, args = _match(fin_key)
        rows = self.db.execute(f"SELECT ts, event, lender_id, consent_id, detail FROM audit WHERE {where} ORDER BY seq", args).fetchall()
        return [{"when": r["ts"], "event": r["event"], "lender_id": r["lender_id"], "consent_id": r["consent_id"],
                 "detail": json.loads(r["detail"])} for r in rows]

    def consents_for(self, fin_key: str | list[str]) -> list[Consent]:
        """Every consent this person has given or been asked for, newest first."""
        where, args = _match(fin_key)
        return [c for c in (self.get(r["id"]) for r in self.db.execute(
            f"SELECT id FROM consents WHERE {where} ORDER BY created_at DESC", args)) if c]

    # ---- consents ------------------------------------------------------------------
    def start(self, fin_key: str, lender_id: str, purpose: str, txn_id: str, days: int, kind: str = "application", *,
              history_months: int = 36, max_checks: int = MAX_CHECKS, identity_fields: tuple[str, ...] = (),
              max_checks_cap: int = MAX_CHECKS, extra_data: tuple[str, ...] = ()) -> Consent:
        if not purpose.strip():
            raise ValueError("A consent must state its purpose.")
        if kind not in KINDS:
            raise ValueError(f"A consent is one of: {', '.join(KINDS)}.")
        if not 1 <= days <= MAX_DAYS[kind]:
            raise ValueError(f"This consent lasts between 1 and {MAX_DAYS[kind]} days.")
        if not HISTORY_MONTHS[0] <= history_months <= HISTORY_MONTHS[1]:
            raise ValueError(f"A consent covers between {HISTORY_MONTHS[0]} and {HISTORY_MONTHS[1]} months of history.")
        if not 1 <= max_checks <= max_checks_cap:
            raise ValueError(f"A consent allows between 1 and {max_checks_cap} checks.")
        unknown = set(identity_fields) - set(IDENTITY_FIELDS)
        if unknown:
            raise ValueError(f"Fayda can fill in only: {', '.join(IDENTITY_FIELDS)}.")
        if identity_fields and kind != "application":
            raise ValueError("Only an application consent can ask for details from Fayda.")
        fields = tuple(f for f in IDENTITY_FIELDS if f in identity_fields)   # one order, no repeats
        if set(extra_data) - set(EXTRA_DATA):
            raise ValueError(f"A consent can add only: {', '.join(EXTRA_DATA)}.")
        if extra_data and kind == "alerts":
            raise ValueError("An alert consent cannot add wider data.")
        extra = tuple(x for x in EXTRA_DATA if x in extra_data)
        created = now()
        consent = Consent(secrets.token_hex(8), fin_key, lender_id, purpose.strip(), txn_id,
                          created, created + timedelta(days=days), "pending", kind, history_months,
                          max_checks if kind in ("application", "repeat") else 0, fields, extra)
        self.db.execute(
            "INSERT INTO consents (id, fin_key, lender_id, purpose, txn_id, created_at, expires_at, status, kind, "
            "history_months, max_checks, identity_fields, extra_data) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (consent.id, fin_key, lender_id, consent.purpose, txn_id, created.isoformat(),
             consent.expires_at.isoformat(), "pending", kind, history_months, consent.max_checks, ",".join(fields),
             ",".join(extra)),
        )
        self.db.commit()
        self.log("consent_requested", fin_key=fin_key, lender_id=lender_id, consent_id=consent.id,
                 detail={"purpose": consent.purpose, "days": days, "kind": kind, "history_months": history_months,
                         "max_checks": consent.max_checks, "identity_fields": list(fields), "extra_data": list(extra)})
        return consent

    def get(self, consent_id: str) -> Consent | None:
        r = self.db.execute("SELECT * FROM consents WHERE id = ?", (consent_id,)).fetchone()
        if r is None:
            return None
        return Consent(r["id"], r["fin_key"], r["lender_id"], r["purpose"], r["txn_id"],
                       datetime.fromisoformat(r["created_at"]), datetime.fromisoformat(r["expires_at"]), r["status"],
                       r["kind"], int(r["history_months"]), int(r["max_checks"]),
                       tuple(f for f in (r["identity_fields"] or "").split(",") if f),
                       tuple(x for x in (r["extra_data"] or "").split(",") if x))

    def _set_status(self, consent_id: str, status: str) -> None:
        self.db.execute("UPDATE consents SET status = ? WHERE id = ?", (status, consent_id))
        self.db.commit()

    def activate(self, consent: Consent, how: str = "code") -> None:
        """how: "code" (the Fayda code sent for this request) or "fayda_sign_in" (the person had just
        signed in on Fayda's own page)."""
        self._set_status(consent.id, "active")
        self.log("consent_given", fin_key=consent.fin_key, lender_id=consent.lender_id, consent_id=consent.id,
                 detail={"how": how})

    def revoke(self, consent: Consent) -> None:
        self._set_status(consent.id, "revoked")
        self.log("consent_withdrawn", fin_key=consent.fin_key, lender_id=consent.lender_id, consent_id=consent.id)

    # ---- disputes ------------------------------------------------------------------
    def open_dispute(self, fin_key: str, lender_id: str, loan_id: str, message: str, reason: str = "other") -> str:
        if reason not in DISPUTE_REASONS:
            raise ValueError(f"The reason is one of: {', '.join(DISPUTE_REASONS)}")
        dispute_id = secrets.token_hex(6)
        self.db.execute("INSERT INTO disputes (id, ts, fin_key, lender_id, loan_id, message, reason) VALUES (?,?,?,?,?,?,?)",
                        (dispute_id, now().isoformat(), fin_key, lender_id, loan_id, message.strip(), reason))
        self.log("dispute_opened", fin_key=fin_key, lender_id=lender_id, detail={"loan_id": loan_id, "reason": reason})
        return dispute_id

    # ---- fraud alert: lenders may still ask, but are told to check it is really the person ----
    def set_alert(self, fin_key: str, on: bool, reason: str = "the person asked", days: int = FRAUD_ALERT_DAYS) -> None:
        if on:
            start = now()
            self.db.execute("INSERT INTO fraud_alerts VALUES (?,?,?,?) ON CONFLICT (fin_key) DO UPDATE SET "
                            "until = excluded.until, reason = excluded.reason",
                            (fin_key, start.isoformat(), (start + timedelta(days=days)).isoformat(), reason))
        else:
            self.db.execute("DELETE FROM fraud_alerts WHERE fin_key = ?", (fin_key,))
        self.log("fraud_alert_set" if on else "fraud_alert_removed", fin_key=fin_key, detail={"reason": reason} if on else {})

    def alert_until(self, fin_key: str) -> str | None:
        r = self.db.execute("SELECT until FROM fraud_alerts WHERE fin_key = ?", (fin_key,)).fetchone()
        return r["until"] if r and r["until"] > now().isoformat() else None

    def escalate_overdue(self) -> list[dict]:
        """Open disputes past their answer-by date that FINline staff have not yet been told of. Marks them escalated
        and returns them (fin_key, lender, loan) so the person can be told FINline is following it up."""
        self.db.add_column("disputes", "escalated_at", "TEXT")
        today = now().date().isoformat()
        out = []
        for r in self.db.execute("SELECT id, ts, fin_key, lender_id, loan_id FROM disputes WHERE status = 'open' AND escalated_at IS NULL").fetchall():
            if deadlines.answer_by(r["ts"], "record_dispute").isoformat() < today:
                self.db.execute("UPDATE disputes SET escalated_at = ? WHERE id = ?", (now().isoformat(), r["id"]))
                self.log("dispute_escalated", fin_key=r["fin_key"], lender_id=r["lender_id"], detail={"dispute": r["id"]})
                out.append(dict(r))
        return out

    def disputes_for_person(self, fin_keys: list[str]) -> list[dict]:
        """The person's own disputes, newest first, with the lender's answer and the answer-by date."""
        if not fin_keys:
            return []
        rows = self.db.execute(
            f"SELECT id, ts, lender_id, loan_id, reason, message, status, answer, answered_at FROM disputes "
            f"WHERE fin_key IN ({', '.join('?' * len(fin_keys))}) ORDER BY ts DESC", tuple(fin_keys)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["answer_due"] = deadlines.answer_by(r["ts"], "record_dispute").isoformat()
            d["overdue"] = r["status"] == "open" and now().date().isoformat() > d["answer_due"]
            d["lenders_told"] = self.db.execute("SELECT COUNT(*) AS n FROM correction_notices WHERE dispute_id = ?",
                                                (r["id"],)).fetchone()["n"]
            out.append(d)
        return out

    def disputes_for_lender(self, lender_id: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT id, ts, loan_id, reason, message, status, answer, answered_at FROM disputes WHERE lender_id = ? ORDER BY ts",
            (lender_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["answer_due"] = deadlines.answer_by(r["ts"], "record_dispute").isoformat()   # 5 working days (CRB/02/2019 Art. 9.2)
            d["overdue"] = r["status"] == "open" and now().date().isoformat() > d["answer_due"]
            out.append(d)
        return out

    def answer_dispute(self, dispute_id: str, lender_id: str, outcome: str, answer: str) -> None:
        if outcome not in ("corrected", "upheld"):
            raise ValueError("Outcome is 'corrected' (the record was wrong and is fixed) or 'upheld' (the record stands).")
        r = self.db.execute("SELECT fin_key, status, ts, loan_id FROM disputes WHERE id = ? AND lender_id = ?",
                            (dispute_id, lender_id)).fetchone()
        if r is None:
            raise KeyError(dispute_id)
        self.db.execute("UPDATE disputes SET status = ?, answer = ?, answered_at = ? WHERE id = ?",
                        (outcome, answer.strip(), now().isoformat(), dispute_id))
        self.db.commit()
        told = self._tell_of_correction(dispute_id, r, lender_id) if outcome == "corrected" else []
        self.log("dispute_answered", fin_key=r["fin_key"], lender_id=lender_id,
                 detail={"outcome": outcome, "lenders_told": told})

    def _tell_of_correction(self, dispute_id: str, dispute, corrected_by: str) -> list[str]:
        """Every other lender that checked this person in the year before the dispute was opened is told the
        record was corrected, so it can correct its own copy (Personal Data Protection Proclamation 1321/2024,
        Art. 27(2) and (3)). The notice names the lender's own consents, never the Fayda number."""
        opened = datetime.fromisoformat(dispute["ts"])
        rows = self.db.execute("SELECT lender_id, consent_id FROM audit WHERE fin_key = ? AND event = 'check' AND ts >= ? AND ts <= ?",
                               (dispute["fin_key"], (opened - timedelta(days=365)).isoformat(), dispute["ts"])).fetchall()
        by_lender: dict[str, set[str]] = {}
        for x in rows:
            if x["lender_id"] != corrected_by:
                by_lender.setdefault(x["lender_id"], set()).add(x["consent_id"])
        for lender, consents in by_lender.items():
            self.db.execute("INSERT INTO correction_notices VALUES (?,?,?,?,?,?,?,?)",
                            (secrets.token_hex(6), lender, dispute_id, corrected_by, dispute["loan_id"],
                             json.dumps(sorted(consents)), now().isoformat(), None))
        return sorted(by_lender)

    def corrections_for_lender(self, lender_id: str) -> list[dict]:
        out = []
        for r in self.db.execute("SELECT * FROM correction_notices WHERE lender_id = ? ORDER BY created_at DESC", (lender_id,)):
            d = dict(r)
            d["consent_ids"] = json.loads(d["consent_ids"])
            out.append(d)
        return out

    def correction_seen(self, notice_id: str, lender_id: str) -> None:
        cur = self.db.execute("UPDATE correction_notices SET seen_at = ? WHERE id = ? AND lender_id = ? AND seen_at IS NULL",
                              (now().isoformat(), notice_id, lender_id))
        if cur.rowcount == 0:
            raise KeyError(notice_id)

    # ---- the person's language, chosen once (as telebirr asks on first use) ---------------
    def set_language(self, fin_key: str, lang: str) -> None:
        self.db.execute("INSERT INTO languages VALUES (?,?,?) ON CONFLICT (fin_key) DO UPDATE SET lang = excluded.lang, "
                        "set_at = excluded.set_at", (fin_key, lang, now().isoformat()))

    def language(self, fin_keys: "str | list[str]") -> str | None:
        keys = [fin_keys] if isinstance(fin_keys, str) else list(fin_keys)
        r = self.db.execute(f"SELECT lang FROM languages WHERE fin_key IN ({', '.join('?' * len(keys))}) "
                            "ORDER BY set_at DESC LIMIT 1", keys).fetchone()
        return r["lang"] if r else None

    # ---- freeze: a person can lock their record so nobody can even ask ---------------
    def _freeze(self, fin_key: str):
        return self.db.execute("SELECT since, unlock_at, unlock_txn FROM freezes WHERE fin_key = ?", (fin_key,)).fetchone()

    def set_frozen(self, fin_key: str, frozen: bool) -> str | None:
        """Locking takes effect at once and cancels an unlock that is waiting. Unlocking only starts
        the wait: it returns when the lock will lift (None if the record was not locked)."""
        if not frozen:
            return self.schedule_unlock(fin_key)
        with self.db.transaction():
            r = self._freeze(fin_key)
            waiting = bool(r and r["unlock_at"] and r["unlock_at"] > now().isoformat())
            if r is not None and not waiting and r["unlock_at"]:     # an old lock that has already lifted
                self.db.execute("DELETE FROM freezes WHERE fin_key = ?", (fin_key,))
            self.db.execute("INSERT INTO freezes (fin_key, since) VALUES (?, ?) ON CONFLICT (fin_key) DO UPDATE SET "
                            "unlock_at = NULL, unlock_txn = NULL", (fin_key, now().isoformat()))
            self.log("record_locked", fin_key=fin_key, detail={"cancelled_unlock": True} if waiting else {})
        return None

    def schedule_unlock(self, fin_key: str) -> str | None:
        with self.db.transaction():
            if not self.is_frozen(fin_key):
                return None
            waiting = self.unlock_at(fin_key)
            if waiting:                                  # asking again never moves the time later or earlier
                return waiting
            at = (now() + timedelta(hours=UNLOCK_WAIT_HOURS)).isoformat()
            self.db.execute("UPDATE freezes SET unlock_at = ?, unlock_txn = NULL WHERE fin_key = ?", (at, fin_key))
            self.log("unlock_requested", fin_key=fin_key, detail={"takes_effect": at})
        return at

    def is_frozen(self, fin_key: str) -> bool:
        r = self._freeze(fin_key)
        return r is not None and (r["unlock_at"] is None or r["unlock_at"] > now().isoformat())

    def unlock_at(self, fin_key: str) -> str | None:
        """When a waiting unlock takes effect. None if no unlock is waiting."""
        r = self._freeze(fin_key)
        return r["unlock_at"] if r and r["unlock_at"] and r["unlock_at"] > now().isoformat() else None

    def unlocked_recently(self, fin_key: str) -> bool:
        r = self._freeze(fin_key)
        if not (r and r["unlock_at"]):
            return False
        return (now() - timedelta(days=RECENT_UNLOCK_DAYS)).isoformat() < r["unlock_at"] <= now().isoformat()

    def set_unlock_txn(self, fin_key: str, txn_id: str) -> None:
        self.db.execute("UPDATE freezes SET unlock_txn = ? WHERE fin_key = ?", (txn_id, fin_key))
        self.db.commit()

    def unlock_txn(self, fin_key: str) -> str | None:
        r = self._freeze(fin_key)
        return r["unlock_txn"] if r else None

    def pending_for(self, fin_key: str) -> list[Consent]:
        rows = self.db.execute("SELECT id FROM consents WHERE fin_key = ? AND status = 'pending' ORDER BY created_at DESC",
                               (fin_key,)).fetchall()
        return [c for c in (self.get(r["id"]) for r in rows) if c and now() < c.expires_at]

    def count_recent(self, event: str, *, fin_key: str | list[str] | None = None, lender_id: str | None = None,
                     minutes: int = 60) -> int:
        since = (now() - timedelta(minutes=minutes)).isoformat()
        q, args = "SELECT COUNT(*) AS n FROM audit WHERE event = ? AND ts >= ?", [event, since]
        if fin_key is not None:
            where, more = _match(fin_key)
            q, args = q + " AND " + where, args + more
        if lender_id is not None:
            q, args = q + " AND lender_id = ?", args + [lender_id]
        return self.db.execute(q, args).fetchone()["n"]
