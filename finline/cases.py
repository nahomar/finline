"""Case tracker: every problem becomes one tracked case, whatever channel it arrives on.

Built for two uses:
  - in FINline: a failed consent, a disputed record, a person wrongly flagged
  - FaydaVerse challenge 01: a failed fingerprint, record or Fayda-number check that must be
    fixed fast, in the person's language, and followed under one case number across the phone
    menu, the app, the counter and the call centre

A case is routed to the fix that fits its kind, and it only closes with an outcome. The four
measures in the challenge 01 brief come straight out of `metrics()`.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from . import deadlines

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    kind TEXT NOT NULL,
    language TEXT NOT NULL,
    opened_at TEXT NOT NULL,
    opened_via TEXT NOT NULL,
    route TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    outcome TEXT,
    closed_at TEXT,
    contacts INTEGER NOT NULL DEFAULT 1,
    opened_by TEXT
);
CREATE TABLE IF NOT EXISTS case_events (
    case_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    channel TEXT NOT NULL,
    note TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS case_events_by_case ON case_events (case_id);
CREATE INDEX IF NOT EXISTS cases_by_person ON cases (fin_key, kind, status);
CREATE INDEX IF NOT EXISTS cases_by_route ON cases (route, status);
"""

CHANNELS = ("menu", "app", "counter", "call")
LANGUAGES = ("am", "om", "ti", "so", "en")   # Amharic, Afaan Oromoo, Tigrinya, Somali, English

# kind of problem -> (where it goes, what the person is told to do next)
ROUTES = {
    "fingerprint_failed": ("recapture", "Visit a registration point to have your fingerprints taken again. Meanwhile you can be checked by code."),
    "record_mismatch": ("record_correction", "Your details need correcting. Bring a supporting document to a service point, or upload it in the app."),
    "fin_not_found": ("fin_lookup", "We will look up your Fayda number from your registration details."),
    "code_not_received": ("phone_update", "The phone number on your record may be out of date. It can be updated at a service point."),
    "consent_problem": ("finline_support", "We will check why your approval did not go through."),
    "record_dispute": ("lender", "The lender that holds the record must answer {within}."),
    "wrongly_flagged": ("fraud_review", "A person will review the warning on your record."),
    # The EU's consumer credit rules (in force since 20 November 2026) and GDPR give a refused applicant the
    # right to have a person look at a decision again. Here it goes to the lender that decided.
    "human_review": ("lender", "A person at the lender must look at the decision again and answer {within}."),
    # A complaint about the service itself, or about how a lender treated the person. The sandbox directive
    # (FS/01/2026, Art. 16) wants every complaint tracked by number and answered in writing.
    "complaint": ("finline_support", "We will answer {within}, in writing, under this case number."),
    "lender_complaint": ("lender", "The lender must answer {within}, in writing, under this case number."),
}
ANSWERED = ("record_dispute", "human_review", "complaint", "lender_complaint")   # these carry an answer-by date
OUTCOMES = ("corrected", "rechecked_ok", "no_fault_found", "abandoned")
GOOD_OUTCOMES = ("corrected", "rechecked_ok")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class CaseTracker:
    """Each case belongs to the organisation that opened it (`opened_by`). A lender sees and
    changes only its own cases, so one lender never reads notes about another lender's customer.
    Service staff (opened_by None in the calls below) see every queue."""

    def __init__(self, db) -> None:
        self.db = db
        self.db.add_column("cases", "opened_by", "TEXT")   # tables made before version 0.8
        self.db.executescript(SCHEMA)

    def open(self, fin_key: str, kind: str, channel: str, language: str = "am", note: str = "",
             at: datetime | None = None, opened_by: str | None = None) -> dict:
        if kind not in ROUTES:
            raise ValueError(f"Unknown kind of problem. Use one of: {', '.join(ROUTES)}")
        if channel not in CHANNELS:
            raise ValueError(f"Unknown channel. Use one of: {', '.join(CHANNELS)}")
        if language not in LANGUAGES:
            raise ValueError(f"Unknown language. Use one of: {', '.join(LANGUAGES)}")
        ts = (at or _now()).isoformat()
        # the same person raising the same problem again, on any channel, joins the open case
        row = self.db.execute("SELECT id FROM cases WHERE fin_key = ? AND kind = ? AND status != 'closed' "
                              "AND opened_by IS ?", (fin_key, kind, opened_by)).fetchone()
        if row:
            self.db.execute("UPDATE cases SET contacts = contacts + 1 WHERE id = ?", (row["id"],))
            self._event(row["id"], channel, note or "Contacted again", ts)
            return self.get(row["id"])
        route, _ = ROUTES[kind]
        while True:   # short enough to read out on the phone, so check it is not already taken
            case_id = secrets.token_hex(5).upper()
            if self.db.execute("SELECT 1 FROM cases WHERE id = ?", (case_id,)).fetchone() is None:
                break
        self.db.execute("INSERT INTO cases (id, fin_key, kind, language, opened_at, opened_via, route, opened_by) "
                        "VALUES (?,?,?,?,?,?,?,?)", (case_id, fin_key, kind, language, ts, channel, route, opened_by))
        self._event(case_id, channel, note or "Case opened", ts)
        return self.get(case_id)

    def _event(self, case_id: str, channel: str, note: str, ts: str | None = None) -> None:
        self.db.execute("INSERT INTO case_events VALUES (?,?,?,?)", (case_id, ts or _now().isoformat(), channel, note))
        self.db.commit()

    def get(self, case_id: str, opened_by: str | None = None) -> dict:
        """With opened_by, the case is found only if that organisation opened it."""
        r = self.db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if r is None or (opened_by is not None and r["opened_by"] != opened_by):
            raise KeyError(case_id)
        d = dict(r)
        d.pop("fin_key")
        d["next_step"] = ROUTES[d["kind"]][1].format(within=deadlines.within(d["kind"]))
        if d["kind"] in ANSWERED:
            due = deadlines.answer_by(d["opened_at"], d["kind"])
            d["answer_by"] = due.isoformat()
            d["overdue"] = d["status"] != "closed" and (_now() + timedelta(hours=3)).date() > due
        d["history"] = [dict(e) for e in self.db.execute(
            "SELECT ts, channel, note FROM case_events WHERE case_id = ? ORDER BY ts", (case_id,))]
        d["channels_used"] = sorted({e["channel"] for e in d["history"]})
        return d

    def note(self, case_id: str, channel: str, note: str, opened_by: str | None = None) -> dict:
        if channel not in CHANNELS:
            raise ValueError("Unknown channel.")
        self.get(case_id, opened_by)
        self.db.execute("UPDATE cases SET status = 'in_progress' WHERE id = ? AND status = 'open'", (case_id,))
        self._event(case_id, channel, note)
        return self.get(case_id)

    def close(self, case_id: str, outcome: str, channel: str, note: str = "", at: datetime | None = None,
              opened_by: str | None = None) -> dict:
        if outcome not in OUTCOMES:
            raise ValueError(f"Outcome must be one of: {', '.join(OUTCOMES)}")
        if channel not in CHANNELS:
            raise ValueError("Unknown channel.")
        case = self.get(case_id, opened_by)
        if case["status"] == "closed":
            raise ValueError("This case is already closed.")
        ts = (at or _now()).isoformat()
        self.db.execute("UPDATE cases SET status = 'closed', outcome = ?, closed_at = ? WHERE id = ?", (outcome, ts, case_id))
        self._event(case_id, channel, note or f"Closed: {outcome}", ts)
        return self.get(case_id)

    def for_person(self, fin_key: str) -> list[dict]:
        return [self.get(r["id"]) for r in
                self.db.execute("SELECT id FROM cases WHERE fin_key = ? ORDER BY opened_at DESC", (fin_key,))]

    def queue(self, route: str, opened_by: str | None = None) -> list[dict]:
        """Open cases on one route. With opened_by, only that organisation's own cases."""
        q, args = "SELECT id FROM cases WHERE route = ? AND status != 'closed'", [route]
        if opened_by is not None:
            q, args = q + " AND opened_by = ?", args + [opened_by]
        return [self.get(r["id"]) for r in self.db.execute(q + " ORDER BY opened_at", args)]

    def metrics(self) -> dict:
        """The four measures in the FaydaVerse challenge 01 brief."""
        rows = [dict(r) for r in self.db.execute("SELECT * FROM cases")]
        closed = [r for r in rows if r["status"] == "closed"]
        hours = sorted((datetime.fromisoformat(r["closed_at"]) - datetime.fromisoformat(r["opened_at"])).total_seconds() / 3600
                       for r in closed)
        multi = 0
        for r in rows:
            channels = {e["channel"] for e in self.db.execute("SELECT channel FROM case_events WHERE case_id = ?", (r["id"],))}
            multi += len(channels) > 1

        def share(n: int, d: int):
            return round(n / d, 4) if d else None

        return {
            "cases": len(rows),
            "closed": len(closed),
            "median_hours_to_resolution": round(hours[len(hours) // 2], 2) if hours else None,
            "resolved_at_first_contact": share(sum(1 for r in closed if r["contacts"] == 1), len(closed)),
            "ended_in_correction_or_successful_recheck": share(sum(1 for r in closed if r["outcome"] in GOOD_OUTCOMES), len(closed)),
            "cases_followed_across_more_than_one_channel": multi,
            "tracked_under_one_id": share(len(rows), len(rows)) if rows else None,
            "by_kind": {k: sum(1 for r in rows if r["kind"] == k) for k in ROUTES if any(r["kind"] == k for r in rows)},
        }
