"""Telling people what happens to their record, without FINline holding a phone number or keeping a Fayda number.

Two routes:

  1. A text message when a lender asks. This is the one moment FINline has the person's Fayda number (the lender
     sends it). The message goes to the telecom operator's gateway addressed by Fayda number; the operator matches
     it to the phone, as its menu gateway already does. Only the message's kind, size and status are kept: never
     the number, never the text.
  2. An inbox for everything later (a dispute answered, a review or complaint answered, a refusal and its reasons).
     It is kept under the person's fingerprint and read in the app or on their page, in their language.

Until an operator is connected (FINLINE_SMS_URL and FINLINE_SMS_KEY), no text message is sent; in the demo they are
recorded and shown at /demo/messages.
"""
from __future__ import annotations

import json
import secrets
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urlparse

SCHEMA = """
CREATE TABLE IF NOT EXISTS text_messages (
    id TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    kind TEXT NOT NULL,
    lang TEXT NOT NULL,
    parts INTEGER NOT NULL,
    sent_at TEXT NOT NULL,
    status TEXT NOT NULL,
    gateway_id TEXT
);
CREATE TABLE IF NOT EXISTS inbox (
    id TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    kind TEXT NOT NULL,
    vals TEXT NOT NULL,
    created_at TEXT NOT NULL,
    read_at TEXT
);
CREATE INDEX IF NOT EXISTS inbox_by_person ON inbox (fin_key);
"""
KINDS = ("dispute_corrected", "dispute_upheld", "dispute_overdue", "case_answered", "refused", "correction_told")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RecordingGateway:
    """Demo and tests: keeps the last messages in memory instead of sending them."""

    def __init__(self) -> None:
        self.sent: deque = deque(maxlen=50)

    def send(self, fin: str, text: str) -> str:
        gid = "demo-" + secrets.token_hex(4)
        self.sent.appendleft({"to": "•••• •••• " + fin[-4:], "text": text, "id": gid, "at": _now()})
        return gid


class HttpGateway:
    """A telecom operator's message gateway: POST {url} {"fin", "text"} with X-Gateway-Key; answers {"id"}."""

    def __init__(self, url: str, key: str, timeout: float = 5.0) -> None:
        if urlparse(url).scheme != "https":
            raise ValueError("The message gateway's address must start with https://")
        self.url, self.key, self.timeout = url, key, timeout

    def send(self, fin: str, text: str) -> str:
        import httpx
        r = httpx.post(self.url, json={"fin": fin, "text": text}, headers={"X-Gateway-Key": self.key}, timeout=self.timeout)
        r.raise_for_status()
        return str(r.json().get("id", ""))


class Notifier:
    def __init__(self, db, gateway=None) -> None:
        self.db, self.gateway = db, gateway
        self.db.executescript(SCHEMA)

    def text(self, fin: str, fin_key: str, kind: str, lang: str, text: str) -> dict:
        """Send one text message now. Failure never stops the request it belongs to."""
        from .i18n import sms_parts
        status, gid = "not_sent_no_operator", None
        if self.gateway is not None:
            try:
                gid, status = self.gateway.send(fin, text), "sent"
            except Exception:   # the operator is down: the person still sees the request in the app or on the menu
                status = "failed"
        mid = secrets.token_hex(6)
        self.db.execute("INSERT INTO text_messages VALUES (?,?,?,?,?,?,?,?)",
                        (mid, fin_key, kind, lang, sms_parts(text), _now(), status, gid))
        return {"id": mid, "status": status, "parts": sms_parts(text)}

    def post(self, fin_key: str, kind: str, **vals) -> str:
        if kind not in KINDS:
            raise ValueError(kind)
        mid = secrets.token_hex(6)
        self.db.execute("INSERT INTO inbox VALUES (?,?,?,?,?,?)", (mid, fin_key, kind, json.dumps(vals), _now(), None))
        return mid

    def inbox(self, fin_keys: list[str], lang: str = "en") -> list[dict]:
        from .i18n import show_when, t
        if not fin_keys:
            return []
        rows = self.db.execute(f"SELECT * FROM inbox WHERE fin_key IN ({', '.join('?' * len(fin_keys))}) ORDER BY created_at DESC",
                               tuple(fin_keys)).fetchall()
        from .i18n import refusal_notice

        def text(kind: str, vals: dict) -> str:
            if kind == "refused":   # worded in the person's language when they read it
                return refusal_notice(vals["lender"], vals.get("codes", []), lang)
            return t(f"inbox.{kind}", lang, **vals)
        return [{"id": r["id"], "kind": r["kind"], "text": text(r["kind"], json.loads(r["vals"])),
                 "when": r["created_at"], "shown": show_when(r["created_at"], lang), "read": bool(r["read_at"])} for r in rows]

    def mark_read(self, fin_keys: list[str]) -> int:
        if not fin_keys:
            return 0
        return self.db.execute(f"UPDATE inbox SET read_at = ? WHERE read_at IS NULL AND fin_key IN ({', '.join('?' * len(fin_keys))})",
                               (_now(), *fin_keys)).rowcount

    def counts(self, days: int = 7) -> dict:
        """For the weekly report: text messages by status."""
        from datetime import timedelta
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        return {r["status"]: r["n"] for r in self.db.execute(
            "SELECT status, COUNT(*) AS n FROM text_messages WHERE sent_at >= ? GROUP BY status", (since,))}
