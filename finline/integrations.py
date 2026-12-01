"""Integrations: webhooks, and platform partners that serve several lenders.

Webhooks. A lender (or a platform) registers an HTTPS address. When something happens that concerns it, FINline
sends a signed POST there at once, instead of the lender asking again and again:

    consent.agreed      the applicant agreed with their Fayda code; the lender can run the check
    consent.withdrawn   the person withdrew or refused
    check.completed     a check ran (score and band only; the full result went back to the caller)
    dispute.opened      a person disputes a loan this lender holds (answer within 5 working days)
    record.corrected    another lender corrected a record this lender used in a check in the past year
    case.opened         a refused person asked for a review, or complained about this lender
    ping                a test sent from the console

A webhook never carries a Fayda number, a name or a loan history: only ids the lender already knows (consent id,
its own loan id) and what happened. Each request is signed: header `FINline-Signature: t=<unix time>,v1=<hex>`, where
v1 is HMAC-SHA256 with the endpoint's secret over "<t>.<raw body>". Check it, and reject a t more than 5 minutes old.
A delivery that fails is tried again after 1 minute, 5 minutes, 30 minutes, 2 hours and 12 hours, then dropped.
Each event has an id; the same id may arrive twice, so treat it once.

Platforms. A company that runs lending software for several institutions (a core-banking vendor, or a decisioning
platform such as those that serve several Ethiopian banks) gets one platform key from FINline staff. A lender's
manager grants it access, as officer or manager. The platform then calls the ordinary API with its key and
`X-On-Behalf-Of: <lender id>`: it acts as that lender, with that lender's consents, bills and rules, and never sees
another lender's. Every check it runs is recorded as run by the platform. A lender can take the access away at any time.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from base64 import b64decode, b64encode
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

SCHEMA = """
CREATE TABLE IF NOT EXISTS webhook_endpoints (
    id TEXT PRIMARY KEY,
    owner_kind TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    url TEXT NOT NULL,
    secret TEXT NOT NULL,
    events TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS webhook_deliveries (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    endpoint_id TEXT NOT NULL,
    type TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_at TEXT NOT NULL,
    delivered_at TEXT,
    last_status TEXT
);
CREATE INDEX IF NOT EXISTS webhook_deliveries_due ON webhook_deliveries (delivered_at, next_at);
CREATE TABLE IF NOT EXISTS platforms (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS platform_keys (
    key_hash TEXT PRIMARY KEY,
    platform_id TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS platform_links (
    platform_id TEXT NOT NULL,
    lender_id TEXT NOT NULL,
    role TEXT NOT NULL,
    granted_at TEXT NOT NULL,
    granted_by TEXT,
    revoked_at TEXT,
    PRIMARY KEY (platform_id, lender_id)
);
"""

EVENTS = ("consent.agreed", "consent.withdrawn", "check.completed", "dispute.opened", "record.corrected", "case.opened")
BACKOFF_SECONDS = (60, 300, 1800, 7200, 43200)   # after the 1st to the 5th failure; then it is dropped
MAX_ATTEMPTS = len(BACKOFF_SECONDS) + 1
LOCAL = ("localhost", "127.0.0.1", "::1")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def sign(secret: str, body: bytes, t: int | None = None) -> str:
    t = int(time.time()) if t is None else t
    mac = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={t},v1={mac}"


def verify(secret: str, body: bytes, header: str, tolerance: int = 300, now: float | None = None) -> bool:
    """For receivers (and tests): is this header a valid, recent signature of this body?"""
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        t = int(parts["t"])
    except (ValueError, KeyError):
        return False
    if abs((time.time() if now is None else now) - t) > tolerance:
        return False
    return hmac.compare_digest(sign(secret, body, t), header)


def _audit_to_events(event: str, lender_id: str | None, consent_id: str | None, detail: dict) -> list[tuple[str, str, dict]]:
    """(webhook type, lender it concerns, data) for one audit entry. Never a Fayda number."""
    base = {"consent_id": consent_id} if consent_id else {}
    if event == "consent_given" and lender_id:
        return [("consent.agreed", lender_id, {**base, "method": detail.get("how")})]
    if event == "consent_withdrawn" and lender_id:
        return [("consent.withdrawn", lender_id, base)]
    if event == "check" and lender_id:
        return [("check.completed", lender_id, {**base, "score": detail.get("score"), "band": detail.get("band"),
                                                "lenders_answered": detail.get("lenders_answered")})]
    if event == "dispute_opened" and lender_id:
        return [("dispute.opened", lender_id, {"loan_id": detail.get("loan_id"), "reason": detail.get("reason"),
                                               "see": "/v1/lender/disputes"})]
    if event == "dispute_answered" and detail.get("outcome") == "corrected":
        return [("record.corrected", told, {"corrected_by": lender_id, "see": "/v1/lender/corrections"})
                for told in detail.get("lenders_told") or []]
    if event in ("human_review_requested", "complaint_opened") and lender_id:
        return [("case.opened", lender_id, {**base, "case_id": detail.get("case_id"), "see": "/v1/cases/queue/lender"})]
    return []


class Integrations:
    def __init__(self, db, seal_secret: str, *, allow_local: bool = False, transport=None, resolve=None) -> None:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        self.db = db
        self.db.executescript(SCHEMA)
        self._aead = AESGCM(hmac.new(seal_secret.encode(), b"finline webhook secrets v1", hashlib.sha256).digest())
        self.allow_local, self.transport, self.resolve = allow_local, transport, resolve
        self.pending = False   # set when a delivery was queued, so the app can send it after the request

    # ---- sealing ------------------------------------------------------------------------------------
    def _seal(self, bound: str, text: str) -> str:
        nonce = os.urandom(12)
        return b64encode(nonce + self._aead.encrypt(nonce, text.encode(), bound.encode())).decode()

    def _unseal(self, bound: str, sealed: str) -> str:
        raw = b64decode(sealed)
        return self._aead.decrypt(raw[:12], raw[12:], bound.encode()).decode()

    # ---- webhook endpoints --------------------------------------------------------------------------
    def check_url(self, url: str) -> None:
        u = urlparse(url)
        local = u.hostname in LOCAL
        if not u.hostname or u.username or u.password:
            raise ValueError("Give an address like https://hooks.yourbank.et/finline")
        if u.scheme != "https" and not (self.allow_local and local and u.scheme == "http"):
            raise ValueError("The address must start with https://")
        if not (self.allow_local and local):
            import socket
            from .onboarding import _public_address
            reason, _ = _public_address(u.hostname, u.port or 443, self.resolve or socket.getaddrinfo)
            if reason:
                raise ValueError(reason)

    def set_endpoint(self, owner_kind: str, owner_id: str, url: str, events: list[str] | None = None) -> dict:
        """Register (or replace) the owner's endpoint. The signing secret is shown once, here."""
        events = sorted(set(events or EVENTS))
        bad = [e for e in events if e not in EVENTS]
        if bad:
            raise ValueError(f"Unknown events: {', '.join(bad)}. Use: {', '.join(EVENTS)}.")
        self.check_url(url)
        eid, secret = "we_" + secrets.token_hex(6), "whsec_" + secrets.token_urlsafe(24)
        with self.db.transaction():
            self.db.execute("UPDATE webhook_endpoints SET active = 0 WHERE owner_kind = ? AND owner_id = ? AND active = 1",
                            (owner_kind, owner_id))
            self.db.execute("INSERT INTO webhook_endpoints VALUES (?,?,?,?,?,?,?,?)",
                            (eid, owner_kind, owner_id, url, self._seal(eid, secret), json.dumps(events), 1, _now().isoformat()))
        return {**self.endpoint(owner_kind, owner_id), "secret": secret,
                "note": "The signing secret is shown once. Keep it in your system's secret store."}

    def endpoint(self, owner_kind: str, owner_id: str) -> dict | None:
        r = self.db.execute("SELECT * FROM webhook_endpoints WHERE owner_kind = ? AND owner_id = ? AND active = 1",
                            (owner_kind, owner_id)).fetchone()
        if r is None:
            return None
        recent = [dict(x) for x in self.db.execute(
            "SELECT event_id, type, created_at, attempts, delivered_at, last_status FROM webhook_deliveries "
            "WHERE endpoint_id = ? ORDER BY created_at DESC LIMIT 20", (r["id"],))]
        return {"id": r["id"], "url": r["url"], "events": json.loads(r["events"]), "created_at": r["created_at"], "recent": recent}

    def remove_endpoint(self, owner_kind: str, owner_id: str) -> bool:
        return self.db.execute("UPDATE webhook_endpoints SET active = 0 WHERE owner_kind = ? AND owner_id = ? AND active = 1",
                               (owner_kind, owner_id)).rowcount > 0

    # ---- queueing (called for every audit entry, inside its transaction) ------------------------------
    def on_audit(self, event: str, fin_key, lender_id, consent_id, detail: dict) -> None:
        for wtype, target, data in _audit_to_events(event, lender_id, consent_id, detail or {}):
            self.emit(wtype, target, data)

    def emit(self, wtype: str, lender_id: str, data: dict) -> int:
        """Queue one event for the lender's endpoint and every platform the lender has let in."""
        owners = [("lender", lender_id)] + [("platform", r["platform_id"]) for r in self.db.execute(
            "SELECT l.platform_id FROM platform_links l JOIN platforms p ON p.id = l.platform_id "
            "WHERE l.lender_id = ? AND l.revoked_at IS NULL AND p.active = 1", (lender_id,))]
        event_id, ts = "evt_" + secrets.token_hex(8), _now().isoformat()
        n = 0
        for kind, oid in owners:
            r = self.db.execute("SELECT id, events FROM webhook_endpoints WHERE owner_kind = ? AND owner_id = ? AND active = 1",
                                (kind, oid)).fetchone()
            if r is None or (wtype != "ping" and wtype not in json.loads(r["events"])):
                continue
            payload = json.dumps({"id": event_id, "type": wtype, "created_at": ts, "lender_id": lender_id, "data": data},
                                 sort_keys=True)
            self.db.execute("INSERT INTO webhook_deliveries (id, event_id, endpoint_id, type, payload, created_at, next_at) "
                            "VALUES (?,?,?,?,?,?,?)", ("wd_" + secrets.token_hex(8), event_id, r["id"], wtype, payload, ts, ts))
            n += 1
        if n:
            self.pending = True
        return n

    # ---- sending ------------------------------------------------------------------------------------
    def deliver_due(self, limit: int = 50) -> dict:
        """Send every delivery that is due. Safe to run from several places at once: each is claimed first."""
        import httpx
        self.pending = False
        now = _now()
        due = self.db.execute("SELECT d.id, d.payload, d.attempts, e.id AS eid, e.url, e.secret FROM webhook_deliveries d "
                              "JOIN webhook_endpoints e ON e.id = d.endpoint_id WHERE d.delivered_at IS NULL "
                              "AND d.attempts < ? AND d.next_at <= ? ORDER BY d.created_at LIMIT ?",
                              (MAX_ATTEMPTS, now.isoformat(), limit)).fetchall()
        sent = failed = 0
        for d in due:
            claim = self.db.execute("UPDATE webhook_deliveries SET next_at = ? WHERE id = ? AND delivered_at IS NULL AND next_at <= ?",
                                    ((now + timedelta(minutes=10)).isoformat(), d["id"], now.isoformat()))
            if claim.rowcount != 1:
                continue
            body = d["payload"].encode()
            try:
                from .onboarding import pinned   # checked again at sending, and the connection fixed to that address
                target, pin_headers, ext = pinned(d["url"], allow_local=self.allow_local, resolve=self.resolve)
                headers = {"Content-Type": "application/json", "User-Agent": "FINline-Webhooks/1", **pin_headers,
                           "FINline-Signature": sign(self._unseal(d["eid"], d["secret"]), body)}
                with httpx.Client(timeout=10, follow_redirects=False, transport=self.transport) as c:
                    status = c.post(target, content=body, headers=headers, extensions=ext or {}).status_code
                ok = 200 <= status < 300
                note = str(status)
            except Exception as exc:   # an unreachable or refused address is a failed attempt, never an error here
                ok, note = False, type(exc).__name__
            attempts = d["attempts"] + 1
            if ok:
                self.db.execute("UPDATE webhook_deliveries SET attempts = ?, delivered_at = ?, last_status = ? WHERE id = ?",
                                (attempts, _now().isoformat(), note, d["id"]))
                sent += 1
            else:
                wait = BACKOFF_SECONDS[attempts - 1] if attempts - 1 < len(BACKOFF_SECONDS) else 0
                self.db.execute("UPDATE webhook_deliveries SET attempts = ?, next_at = ?, last_status = ? WHERE id = ?",
                                (attempts, (_now() + timedelta(seconds=wait)).isoformat(), note, d["id"]))
                failed += 1
        return {"sent": sent, "failed": failed}

    # ---- platforms ----------------------------------------------------------------------------------
    def create_platform(self, name: str) -> dict:
        import re
        if not name.strip():
            raise ValueError("Give the platform's name.")
        base = re.sub(r"[^a-z0-9]+", "-", re.sub(r"\(.*?\)", " ", name).lower()).strip("-")[:40] or "platform"
        pid, n = "pf-" + base, 2
        while self.db.execute("SELECT 1 FROM platforms WHERE id = ?", (pid,)).fetchone():
            pid, n = f"pf-{base}-{n}", n + 1
        key = "fl-plat-" + secrets.token_urlsafe(24)
        with self.db.transaction():
            self.db.execute("INSERT INTO platforms VALUES (?,?,?,1)", (pid, name.strip()[:120], _now().isoformat()))
            self.db.execute("INSERT INTO platform_keys VALUES (?,?,?,NULL)", (key_hash(key), pid, _now().isoformat()))
        return {"platform_id": pid, "name": name.strip(), "api_key": key,
                "note": "Shown once. Give it to the platform in person or over a secure channel."}

    def platform_new_key(self, pid: str) -> dict:
        if not self.db.execute("SELECT 1 FROM platforms WHERE id = ? AND active = 1", (pid,)).fetchone():
            raise KeyError(pid)
        key = "fl-plat-" + secrets.token_urlsafe(24)
        with self.db.transaction():
            self.db.execute("UPDATE platform_keys SET revoked_at = ? WHERE platform_id = ? AND revoked_at IS NULL", (_now().isoformat(), pid))
            self.db.execute("INSERT INTO platform_keys VALUES (?,?,?,NULL)", (key_hash(key), pid, _now().isoformat()))
        return {"platform_id": pid, "api_key": key, "note": "Every older key is off. Shown once."}

    def platform_off(self, pid: str) -> None:
        with self.db.transaction():
            if self.db.execute("UPDATE platforms SET active = 0 WHERE id = ? AND active = 1", (pid,)).rowcount == 0:
                raise KeyError(pid)
            self.db.execute("UPDATE platform_keys SET revoked_at = ? WHERE platform_id = ? AND revoked_at IS NULL", (_now().isoformat(), pid))

    def platform_of_key(self, hashed: str) -> str | None:
        r = self.db.execute("SELECT k.platform_id FROM platform_keys k JOIN platforms p ON p.id = k.platform_id "
                            "WHERE k.key_hash = ? AND k.revoked_at IS NULL AND p.active = 1", (hashed,)).fetchone()
        return r["platform_id"] if r else None

    def link_role(self, pid: str, lender_id: str) -> str | None:
        r = self.db.execute("SELECT role FROM platform_links WHERE platform_id = ? AND lender_id = ? AND revoked_at IS NULL",
                            (pid, lender_id)).fetchone()
        return r["role"] if r else None

    def grant(self, lender_id: str, pid: str, role: str, by: str | None) -> dict:
        if role not in ("officer", "manager"):
            raise ValueError("The role is officer or manager.")
        if not self.db.execute("SELECT 1 FROM platforms WHERE id = ? AND active = 1", (pid,)).fetchone():
            raise KeyError(pid)
        self.db.execute("INSERT INTO platform_links VALUES (?,?,?,?,?,NULL) ON CONFLICT (platform_id, lender_id) DO UPDATE SET "
                        "role = excluded.role, granted_at = excluded.granted_at, granted_by = excluded.granted_by, revoked_at = NULL",
                        (pid, lender_id, role, _now().isoformat(), by))
        return {"platform_id": pid, "lender_id": lender_id, "role": role}

    def revoke(self, lender_id: str, pid: str) -> bool:
        return self.db.execute("UPDATE platform_links SET revoked_at = ? WHERE platform_id = ? AND lender_id = ? AND revoked_at IS NULL",
                               (_now().isoformat(), pid, lender_id)).rowcount > 0

    def revoke_all(self, lender_id: str) -> int:
        return self.db.execute("UPDATE platform_links SET revoked_at = ? WHERE lender_id = ? AND revoked_at IS NULL",
                               (_now().isoformat(), lender_id)).rowcount

    def platforms(self) -> list[dict]:
        out = []
        for p in self.db.execute("SELECT * FROM platforms ORDER BY created_at"):
            links = [dict(r) for r in self.db.execute("SELECT lender_id, role, granted_at FROM platform_links "
                                                      "WHERE platform_id = ? AND revoked_at IS NULL", (p["id"],))]
            out.append({"platform_id": p["id"], "name": p["name"], "active": bool(p["active"]), "created_at": p["created_at"],
                        "lenders": links})
        return out

    def for_lender(self, lender_id: str) -> list[dict]:
        """Every active platform, and whether this lender has let it in."""
        return [{"platform_id": p["platform_id"], "name": p["name"],
                 "role": next((l["role"] for l in p["lenders"] if l["lender_id"] == lender_id), None)}
                for p in self.platforms() if p["active"]]
