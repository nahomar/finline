"""Fill a lender's application form from Fayda, the way Singapore's Myinfo fills a bank's form from Singpass.

A lender names the details it wants in the consent request (consent.IDENTITY_FIELDS: name, date of birth, sex,
address, phone number; never the photo, the fingerprints or the Fayda number). The person sees them in the text
message and on their page before agreeing. When the person agrees, the details come from Fayda:

  - with "Sign in with Fayda" (eSignet), Fayda's own page asks the person which details to release, and this
    service receives only those (a real connection, still to be tried in Fayda's test area);
  - in the demo, the stand-in Fayda holds made-up details for the five made-up people.

FINline keeps them sealed (AES-GCM, with a key derived from the service secret) for at most HOLD_HOURS, until
the lender collects them, once. Then the sealed copy is deleted; only the fact that they were given, which
fields, and when, stays in the audit trail, where the person sees it.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from base64 import b64decode, b64encode
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .db import connect

HOLD_HOURS = 24
SCHEMA = """
CREATE TABLE IF NOT EXISTS identity_shares (
    consent_id TEXT PRIMARY KEY,
    lender_id TEXT NOT NULL,
    fields TEXT NOT NULL,
    sealed TEXT,
    source TEXT NOT NULL,
    made_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    given_at TEXT
);
CREATE TABLE IF NOT EXISTS fayda_released (
    fin_key TEXT PRIMARY KEY,
    sealed TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
"""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def from_esignet(claims: dict) -> dict:
    """Fayda's sign-in claims (OpenID Connect names) as FINline's field names."""
    out = {}
    for field in ("name", "birthdate", "gender", "phone_number"):
        if isinstance(claims.get(field), str) and claims[field].strip():
            out[field] = claims[field].strip()
    address = claims.get("address")
    if isinstance(address, dict):
        address = address.get("formatted") or ", ".join(str(v) for v in address.values() if v)
    if isinstance(address, str) and address.strip():
        out["address"] = address.strip()
    return out


class IdentityShares:
    def __init__(self, db, secret: str) -> None:
        self.db = connect(db)
        self.db.executescript(SCHEMA)
        self._aead = AESGCM(hmac.new(secret.encode(), b"finline identity share v1", hashlib.sha256).digest())

    def _seal(self, consent_id: str, details: dict) -> str:
        nonce = os.urandom(12)
        return b64encode(nonce + self._aead.encrypt(nonce, json.dumps(details).encode(), consent_id.encode())).decode()

    def _open(self, consent_id: str, sealed: str) -> dict:
        raw = b64decode(sealed)
        return json.loads(self._aead.decrypt(raw[:12], raw[12:], consent_id.encode()))

    def put(self, consent, details: dict, source: str) -> list[str]:
        """Keep, sealed, only the fields the consent names. Returns the fields that were available."""
        kept = {f: details[f] for f in consent.identity_fields if details.get(f)}
        made = _now()
        self.db.execute("INSERT INTO identity_shares (consent_id, lender_id, fields, sealed, source, made_at, expires_at) "
                        "VALUES (?,?,?,?,?,?,?) ON CONFLICT (consent_id) DO NOTHING",
                        (consent.id, consent.lender_id, ",".join(kept), self._seal(consent.id, kept), source,
                         made.isoformat(), (made + timedelta(hours=HOLD_HOURS)).isoformat()))
        self.db.commit()
        return list(kept)

    def take(self, consent_id: str, lender_id: str) -> dict | None:
        """The details, once, to the lender the consent names; the sealed copy is deleted on the way out.
        {"gone": reason} when they were already given or have expired; None when there is nothing."""
        r = self.db.execute("SELECT * FROM identity_shares WHERE consent_id = ? AND lender_id = ?",
                            (consent_id, lender_id)).fetchone()
        if r is None:
            return None
        if r["given_at"]:
            return {"gone": "already_given"}
        if r["sealed"] is None or datetime.fromisoformat(r["expires_at"]) <= _now():
            self.db.execute("UPDATE identity_shares SET sealed = NULL WHERE consent_id = ?", (consent_id,))
            self.db.commit()
            return {"gone": "expired"}
        details = self._open(consent_id, r["sealed"])
        self.db.execute("UPDATE identity_shares SET sealed = NULL, given_at = ? WHERE consent_id = ?",
                        (_now().isoformat(), consent_id))
        self.db.commit()
        return {"details": details, "source": r["source"], "made_at": r["made_at"]}

    def hold(self, fin_key: str, details: dict, minutes: int) -> None:
        """Details Fayda's sign-in page just released, sealed, for the agreement that follows within minutes.
        In the database, not in one server's memory, so any server can finish the agreement."""
        until = (_now() + timedelta(minutes=minutes)).isoformat()
        self.db.execute("INSERT INTO fayda_released (fin_key, sealed, expires_at) VALUES (?,?,?) ON CONFLICT (fin_key) "
                        "DO UPDATE SET sealed = excluded.sealed, expires_at = excluded.expires_at",
                        (fin_key, self._seal(fin_key, details), until))
        self.db.commit()

    def claim(self, fin_key: str) -> dict | None:
        """Take (and delete) what Fayda's page released for this person, if it has not expired."""
        with self.db.transaction():
            r = self.db.execute("SELECT sealed, expires_at FROM fayda_released WHERE fin_key = ?", (fin_key,)).fetchone()
            self.db.execute("DELETE FROM fayda_released WHERE fin_key = ?", (fin_key,))
        if r is None or datetime.fromisoformat(r["expires_at"]) <= _now():
            return None
        return self._open(fin_key, r["sealed"])

    def drop(self, consent_id: str) -> None:
        """The person withdrew before the lender collected them: delete the sealed copy at once."""
        self.db.execute("UPDATE identity_shares SET sealed = NULL WHERE consent_id = ? AND given_at IS NULL", (consent_id,))
        self.db.commit()

    def purge_expired(self) -> int:
        cur = self.db.execute("UPDATE identity_shares SET sealed = NULL WHERE sealed IS NOT NULL AND expires_at <= ?",
                              (_now().isoformat(),))
        gone = getattr(cur, "rowcount", 0) or 0
        cur = self.db.execute("DELETE FROM fayda_released WHERE expires_at <= ?", (_now().isoformat(),))
        self.db.commit()
        return gone + (getattr(cur, "rowcount", 0) or 0)
