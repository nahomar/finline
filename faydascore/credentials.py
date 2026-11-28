"""A signed copy of a person's record that they keep in their own wallet and show to any lender.

Fayda is built on MOSIP, whose wallets (Inji, and Ethiopia's FaydaPass) hold "verifiable
credentials": documents signed by whoever issued them, which anyone can check without asking the
issuer. This module issues the person's FaydaScore record as one:

  Format     SD-JWT VC (IETF): a signed token where each fact is a separate "disclosure".
             The person chooses which facts to show. A lender can see "band: strong" without
             seeing the score or the reasons, and still check that FaydaScore signed it.
  Signature  Ed25519, with the public key published at /.well-known/jwt-vc-issuer, so a lender
             can check a record offline.
  Holder     The record carries no Fayda number. It carries `holder_check`, a slow (scrypt) hash
             of the number salted with the record's id. A lender that has the applicant's number
             (from its own Fayda check) can confirm the record is theirs; a stranger who finds the
             record cannot work the number out.
             When a wallet asks for the record, it proves it holds a key, and that key is written
             into the record (`cnf`). The wallet must then sign every showing of it, so a copied
             record cannot be shown by anyone else.
  Lifetime   30 days. The person can stop a record working sooner; a lender that checks online
             (POST /v1/credentials/verify) sees that.
  Delivery   OpenID for Verifiable Credential Issuance (OpenID4VCI), pre-authorised code flow:
             the person's page shows a QR code and a PIN; the wallet scans it, gets a token,
             proves its key and receives the record. Built to the published standard; not yet
             tried with FaydaPass or Inji.

What the service keeps: each record's id, the person's keyed fingerprint, when it was issued and
when it ends. Never the record's contents.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import jose
from .db import Database, connect

VCT = "urn:faydascore:repayment-record:1"
TYP = "dc+sd-jwt"
CONFIG_ID = "FaydaScoreRecord"
DAYS = 30
KB_MAX_AGE = 300          # seconds a holder's proof of presentation stays fresh
PROOF_TYP = "openid4vci-proof+jwt"
RESERVED = {"iss", "iat", "exp", "nbf", "vct", "jti", "cnf", "holder_check", "_sd", "_sd_alg", "status", "sub"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS credentials (
    jti TEXT PRIMARY KEY,
    fin_key TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    holder_bound INTEGER NOT NULL DEFAULT 0,
    revoked_at TEXT
);
CREATE INDEX IF NOT EXISTS credentials_by_person ON credentials (fin_key);
CREATE TABLE IF NOT EXISTS credential_nonces (
    nonce_hash TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL
);
"""


def issuer_key(secret: str, pem: str | None = None) -> ed25519.Ed25519PrivateKey:
    """The signing key: an Ed25519 key from a PEM file in real use, else derived from the service
    secret (demo and tests). Changing the secret changes the key, and older records stop checking."""
    if pem:
        key = jose.load_private_key(pem)
        if not isinstance(key, ed25519.Ed25519PrivateKey):
            raise ValueError("The record-signing key must be an Ed25519 key.")
        return key
    seed = HKDF(hashes.SHA256(), 32, salt=b"faydascore", info=b"record-issuer-key").derive(secret.encode())
    return ed25519.Ed25519PrivateKey.from_private_bytes(seed)


def holder_check(fin: str, jti: str) -> str:
    return jose.b64url(hashlib.scrypt(fin.encode(), salt=f"faydascore-holder:{jti}".encode(), n=2 ** 14, r=8, p=1, dklen=32))


def _disclosure(name: str, value) -> str:
    return jose.b64url(json.dumps([jose.b64url(secrets.token_bytes(16)), name, value], ensure_ascii=False).encode())


def _digest(text: str) -> str:
    return jose.b64url(hashlib.sha256(text.encode()).digest())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Records:
    def __init__(self, db: "str | Database", key: ed25519.Ed25519PrivateKey, issuer_url: str) -> None:
        self.db, self.key = connect(db), key
        self.issuer_url = issuer_url.rstrip("/")
        self.db.executescript(SCHEMA)
        self.jwk = jose.public_jwk(key)
        self.kid = jose.thumbprint(self.jwk)

    def jwks(self) -> dict:
        return {"keys": [{**self.jwk, "kid": self.kid, "use": "sig", "alg": "EdDSA"}]}

    def issue(self, fin: str, fin_key: str, claims: dict, *, holder_jwk: dict | None = None, now: float | None = None) -> dict:
        bad = RESERVED & set(claims)
        if bad:
            raise ValueError(f"Reserved names cannot be record facts: {sorted(bad)}")
        jti = secrets.token_urlsafe(16)
        iat = int(now if now is not None else time.time())
        exp = iat + DAYS * 86400
        disclosures = [_disclosure(k, v) for k, v in claims.items()]
        payload = {"iss": self.issuer_url, "iat": iat, "exp": exp, "vct": VCT, "jti": jti,
                   "holder_check": holder_check(fin, jti), "_sd_alg": "sha-256",
                   "_sd": sorted(_digest(d) for d in disclosures)}
        if holder_jwk is not None:
            if "d" in holder_jwk:
                raise ValueError("A wallet must send its public key only.")
            payload["cnf"] = {"jwk": {k: v for k, v in holder_jwk.items() if k in ("kty", "crv", "x", "y", "n", "e")}}
        token = jose.sign(payload, self.key, {"typ": TYP, "kid": self.kid})
        self.db.execute("INSERT INTO credentials (jti, fin_key, issued_at, expires_at, holder_bound) VALUES (?,?,?,?,?)",
                        (jti, fin_key, datetime.fromtimestamp(iat, timezone.utc).isoformat(),
                         datetime.fromtimestamp(exp, timezone.utc).isoformat(), 1 if holder_jwk else 0))
        return {"credential": token + "~" + "".join(d + "~" for d in disclosures), "jti": jti,
                "expires_at": datetime.fromtimestamp(exp, timezone.utc).isoformat(), "facts": list(claims)}

    def owner(self, jti: str) -> str | None:
        r = self.db.execute("SELECT fin_key FROM credentials WHERE jti = ?", (jti,)).fetchone()
        return r["fin_key"] if r else None

    def is_revoked(self, jti: str) -> bool | None:
        """True if stopped, False if working, None if this service never issued it."""
        r = self.db.execute("SELECT revoked_at FROM credentials WHERE jti = ?", (jti,)).fetchone()
        return None if r is None else r["revoked_at"] is not None

    def revoke(self, jti: str, fin_keys: list[str]) -> bool:
        marks = ", ".join("?" * len(fin_keys))
        return self.db.execute(f"UPDATE credentials SET revoked_at = ? WHERE jti = ? AND revoked_at IS NULL AND fin_key IN ({marks})",
                               (_now().isoformat(), jti, *fin_keys)).rowcount == 1

    def list_for(self, fin_keys: list[str]) -> list[dict]:
        marks = ", ".join("?" * len(fin_keys))
        rows = self.db.execute(f"SELECT jti, issued_at, expires_at, holder_bound, revoked_at FROM credentials "
                               f"WHERE fin_key IN ({marks}) ORDER BY issued_at DESC", fin_keys)
        return [{"jti": r["jti"], "issued_at": r["issued_at"], "expires_at": r["expires_at"],
                 "in_a_wallet": bool(r["holder_bound"]), "stopped": r["revoked_at"] is not None,
                 "working": r["revoked_at"] is None and r["expires_at"] > _now().isoformat()} for r in rows]

    # ---- OpenID4VCI: nonces a wallet must sign, so an old proof cannot be replayed ----------
    def new_nonce(self, seconds: int = 300) -> str:
        nonce = secrets.token_urlsafe(18)
        self.db.execute("INSERT INTO credential_nonces VALUES (?, ?)",
                        (_digest(nonce), datetime.fromtimestamp(time.time() + seconds, timezone.utc).isoformat()))
        return nonce

    def use_nonce(self, nonce: str) -> bool:
        return self.db.execute("DELETE FROM credential_nonces WHERE nonce_hash = ? AND expires_at > ?",
                               (_digest(nonce), _now().isoformat())).rowcount == 1

    def purge(self) -> int:
        return self.db.execute("DELETE FROM credential_nonces WHERE expires_at <= ?", (_now().isoformat(),)).rowcount


def token_nonce(secret: str, access_token: str) -> str:
    """The c_nonce tied to one access token (older OpenID4VCI drafts send it with the token)."""
    return jose.b64url(hmac.new(secret.encode(), f"c_nonce:{access_token}".encode(), hashlib.sha256).digest()[:18])


def offer_pin(secret: str, code: str) -> str:
    """The PIN (tx_code) for one offer. The page shows it; the wallet asks the person to type it."""
    n = int.from_bytes(hmac.new(secret.encode(), f"tx_code:{code}".encode(), hashlib.sha256).digest()[:8], "big")
    return f"{n % 1_000_000:06d}"


def check_proof(proof_jwt: str, issuer_url: str, nonce_ok, now: float | None = None) -> dict:
    """A wallet's proof that it holds a key (OpenID4VCI 'jwt' proof). Returns the wallet's public key."""
    header = jose.parts(proof_jwt)[0]
    if header.get("typ") != PROOF_TYP:
        raise jose.JoseError(f"The proof must be of type {PROOF_TYP}.")
    jwk = header.get("jwk")
    if not isinstance(jwk, dict) or "d" in jwk:
        raise jose.JoseError("The proof must carry the wallet's public key (jwk).")
    _, payload = jose.verify(proof_jwt, jwk, algs=("ES256", "EdDSA"), typ=PROOF_TYP)
    t = now if now is not None else time.time()
    if payload.get("aud") != issuer_url:
        raise jose.JoseError("The proof is for a different issuer.")
    if not isinstance(payload.get("iat"), (int, float)) or abs(t - payload["iat"]) > KB_MAX_AGE:
        raise jose.JoseError("The proof is too old or from the future.")
    if not nonce_ok(payload.get("nonce")):
        raise jose.JoseError("The proof's nonce is missing, used or unknown.")
    return jwk


# ---- for the person's wallet, and for anyone who wants to show part of a record -------------
def present(credential: str, keep: set[str] | None = None, *, holder_key=None, audience: str | None = None,
            nonce: str | None = None) -> str:
    """Keep only the chosen facts. With a holder key, also sign the showing (key binding)."""
    token, *rest = credential.split("~")
    chosen = [d for d in rest if d and (keep is None or json.loads(jose.b64url_decode(d))[1] in keep)]
    base = token + "~" + "".join(d + "~" for d in chosen)
    if holder_key is None:
        return base
    kb = jose.sign({"iat": int(time.time()), "aud": audience, "nonce": nonce, "sd_hash": _digest(base)},
                   holder_key, {"typ": "kb+jwt"})
    return base + kb


def verify(presentation: str, issuer_jwk: dict, *, fin: str | None = None, audience: str | None = None,
           nonce: str | None = None, now: float | None = None, revoked=None) -> dict:
    """Check a shown record. Anyone can run this with FaydaScore's public key; `revoked` (a function
    from record id to True/False/None) adds the online check that the person has not stopped it."""
    t = now if now is not None else time.time()
    problems: list[str] = []
    out = {"valid": False, "problems": problems, "facts": {}, "record_id": None, "issued_at": None,
           "expires_at": None, "holder_matches_fin": None, "key_binding": "not required"}
    presentation = presentation.strip()
    pieces = presentation.split("~")
    if len(pieces) < 2:
        problems.append("This is not a FaydaScore record.")
        return out
    token, disclosures, kb = pieces[0], [d for d in pieces[1:-1] if d], pieces[-1]
    try:
        _, payload = jose.verify(token, issuer_jwk, algs=("EdDSA",), typ=TYP)
    except jose.JoseError as exc:
        problems.append(f"The signature does not check: {exc}")
        return out
    out["record_id"] = payload.get("jti")
    out["issued_at"] = datetime.fromtimestamp(payload.get("iat", 0), timezone.utc).isoformat()
    out["expires_at"] = datetime.fromtimestamp(payload.get("exp", 0), timezone.utc).isoformat()
    if payload.get("vct") != VCT or payload.get("_sd_alg") != "sha-256":
        problems.append("This is not a FaydaScore repayment record.")
    if payload.get("exp", 0) <= t:
        problems.append("The record has expired.")
    if payload.get("iat", 0) > t + 60:
        problems.append("The record says it was issued in the future.")
    allowed, seen = set(payload.get("_sd", [])), set()
    for d in disclosures:
        digest = _digest(d)
        if digest not in allowed or digest in seen:
            problems.append("A fact was added that FaydaScore did not sign.")
            continue
        seen.add(digest)
        try:
            salt, name, value = json.loads(jose.b64url_decode(d))
        except (ValueError, TypeError):
            problems.append("A fact could not be read.")
            continue
        if name in RESERVED or name in out["facts"]:
            problems.append("A fact uses a reserved or repeated name.")
            continue
        out["facts"][name] = value
    if "cnf" in payload:
        if not kb:
            out["key_binding"] = "missing"
            problems.append("This record lives in a wallet; the wallet must sign when showing it.")
        else:
            try:
                _, kbp = jose.verify(kb, payload["cnf"]["jwk"], algs=("ES256", "EdDSA"), typ="kb+jwt")
                if kbp.get("sd_hash") != _digest(presentation[: len(presentation) - len(kb)]):
                    raise jose.JoseError("it was made for a different selection of facts")
                if audience is not None and kbp.get("aud") != audience:
                    raise jose.JoseError("it was made for a different lender")
                if nonce is not None and kbp.get("nonce") != nonce:
                    raise jose.JoseError("it does not answer this request's nonce")
                if not isinstance(kbp.get("iat"), (int, float)) or abs(t - kbp["iat"]) > KB_MAX_AGE:
                    raise jose.JoseError("it is too old")
                out["key_binding"] = "verified"
            except (jose.JoseError, KeyError, TypeError) as exc:
                out["key_binding"] = "failed"
                problems.append(f"The wallet's signature does not check: {exc}")
    elif kb:
        problems.append("A wallet signature was attached to a record that is not in a wallet.")
    if fin is not None:
        out["holder_matches_fin"] = hmac.compare_digest(holder_check(fin, payload.get("jti", "")), payload.get("holder_check", ""))
        if not out["holder_matches_fin"]:
            problems.append("This record belongs to someone else.")
    if revoked is not None:
        state = revoked(payload.get("jti", ""))
        if state is None:
            problems.append("FaydaScore has no record of issuing this.")
        elif state:
            problems.append("The person has stopped this record working.")
    out["valid"] = not problems
    return out
