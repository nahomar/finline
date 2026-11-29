"""Sign in with Fayda: the person proves who they are on Fayda's own eSignet page.

eSignet is MOSIP's OpenID Connect provider, and Fayda runs it as its official way for partners to
let people sign in. The person is sent to Fayda, chooses how to prove who they are (a code to their
phone, or a fingerprint or face check where the device supports it) and comes back. FINline
never sees how they proved it, only Fayda's signed answer.

The steps, all to the OpenID Connect standard as MOSIP documents them for eSignet:
  1. Authorisation code flow with PKCE (S256), a fresh state and nonce for every sign-in.
  2. FINline proves itself to Fayda with a signed client assertion (private_key_jwt, RS256),
     using the key registered with Fayda when it becomes a partner.
  3. The id_token is checked: Fayda's signature (from its published key set), issuer, audience,
     expiry and nonce.
  4. The user-info answer, which eSignet returns as a signed token, is checked the same way.
  5. The Fayda number is read from the claim named in FINLINE_ESIGNET_ID_CLAIM.

Not yet tried against Fayda's own service. To confirm in Fayda's test area: the claim that carries
the Fayda number (eSignet's `sub` is a partner-specific token, not the number), the ACR values Fayda
accepts, and whether Fayda encrypts the user-info answer (encrypted answers are not handled yet).
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from . import jose
from .db import Database, connect
from .identity import valid_fin

SCHEMA = """
CREATE TABLE IF NOT EXISTS fayda_sign_ins (
    state_hash TEXT PRIMARY KEY,
    nonce TEXT NOT NULL,
    verifier TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    consent_id TEXT,
    return_to TEXT
);
"""
STATE_MINUTES = 10


class ESignetError(Exception):
    """Fayda's sign-in did not complete. The message is safe to show."""


@dataclass(frozen=True)
class ESignetSettings:
    base_url: str
    client_id: str
    private_key_pem: str
    redirect_uri: str
    id_claim: str = "individual_id"
    acr_values: str = "mosip:idp:acr:generated-code mosip:idp:acr:biometrics"
    scope: str = "openid profile"
    authorize_url: str | None = None
    token_url: str | None = None
    userinfo_url: str | None = None
    jwks_url: str | None = None
    issuer: str | None = None

    @staticmethod
    def from_env(env: dict | None = None) -> "ESignetSettings | None":
        env = os.environ if env is None else env
        if not env.get("FINLINE_ESIGNET_URL"):
            return None
        missing = [k for k in ("FINLINE_ESIGNET_CLIENT_ID", "FINLINE_ESIGNET_PRIVATE_KEY", "FINLINE_ESIGNET_REDIRECT_URI")
                   if not env.get(k)]
        if missing:
            raise RuntimeError(f"Sign in with Fayda needs {', '.join(missing)}.")
        key_path = env["FINLINE_ESIGNET_PRIVATE_KEY"]
        with open(key_path, encoding="utf-8") as f:
            pem = f.read()
        opt = lambda name: env.get(f"FINLINE_ESIGNET_{name}") or None
        return ESignetSettings(env["FINLINE_ESIGNET_URL"].rstrip("/"), env["FINLINE_ESIGNET_CLIENT_ID"], pem,
                               env["FINLINE_ESIGNET_REDIRECT_URI"], opt("ID_CLAIM") or "individual_id",
                               opt("ACR") or ESignetSettings.acr_values, opt("SCOPE") or "openid profile",
                               opt("AUTHORIZE_URL"), opt("TOKEN_URL"), opt("USERINFO_URL"), opt("JWKS_URL"), opt("ISSUER"))


class ESignet:
    def __init__(self, settings: ESignetSettings, transport=None, clock=time.time) -> None:
        if not settings.base_url.startswith("https://") and transport is None:
            raise ValueError("Fayda's eSignet address must start with https://")
        self.s, self._transport, self._clock = settings, transport, clock
        self._key = jose.load_private_key(settings.private_key_pem)
        if jose.alg_for(self._key) != "RS256":
            raise ValueError("eSignet expects an RSA key for the client assertion.")
        self._meta: dict | None = None
        self._jwks: dict | None = None

    def _client(self):
        import httpx
        return httpx.Client(transport=self._transport, timeout=10, follow_redirects=False)

    def metadata(self) -> dict:
        s = self.s
        if self._meta is None:
            explicit = {"authorization_endpoint": s.authorize_url, "token_endpoint": s.token_url,
                        "userinfo_endpoint": s.userinfo_url, "jwks_uri": s.jwks_url, "issuer": s.issuer}
            if all(explicit.values()):
                self._meta = explicit
            else:
                with self._client() as c:
                    r = c.get(f"{s.base_url}/.well-known/openid-configuration")
                if r.status_code != 200:
                    raise ESignetError("Fayda's sign-in service could not be reached.")
                found = r.json()
                self._meta = {k: v or found.get(k) for k, v in explicit.items()}
        return self._meta

    def _keyset(self, refresh: bool = False) -> dict:
        if self._jwks is None or refresh:
            with self._client() as c:
                r = c.get(self.metadata()["jwks_uri"])
            if r.status_code != 200:
                raise ESignetError("Fayda's signing keys could not be fetched.")
            self._jwks = r.json()
        return self._jwks

    def _check(self, token: str) -> dict:
        kid = jose.parts(token)[0].get("kid")
        try:
            key = jose.key_for_kid(self._keyset(), kid)
        except jose.JoseError:
            key = jose.key_for_kid(self._keyset(refresh=True), kid)    # Fayda may have rotated its key
        return jose.verify(token, key, algs=("RS256", "ES256"))[1]

    def authorize_url(self, state: str, nonce: str, verifier: str, ui_locales: str = "am en",
                      extra_claims: tuple[str, ...] = ()) -> str:
        """extra_claims: details a lender's consent asks for (name, birthdate, ...). They are voluntary: Fayda's
        own page shows them to the person, who may refuse any of them."""
        challenge = jose.b64url(hashlib.sha256(verifier.encode()).digest())
        wanted = {self.s.id_claim: {"essential": True}, **{c: {"essential": False} for c in extra_claims}}
        query = {"response_type": "code", "client_id": self.s.client_id, "redirect_uri": self.s.redirect_uri,
                 "scope": self.s.scope, "state": state, "nonce": nonce, "code_challenge": challenge,
                 "code_challenge_method": "S256", "acr_values": self.s.acr_values, "ui_locales": ui_locales,
                 "claims": json.dumps({"userinfo": wanted, "id_token": {}})}
        return f"{self.metadata()['authorization_endpoint']}?{urlencode(query)}"

    def _assertion(self, audience: str) -> str:
        now = int(self._clock())
        return jose.sign({"iss": self.s.client_id, "sub": self.s.client_id, "aud": audience, "jti": secrets.token_urlsafe(16),
                          "iat": now, "exp": now + 300}, self._key, {"typ": "JWT"})

    def exchange(self, code: str, verifier: str, nonce: str) -> dict:
        """Code -> checked id_token and user-info claims."""
        meta = self.metadata()
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": self.s.redirect_uri,
                "client_id": self.s.client_id, "code_verifier": verifier,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": self._assertion(meta["token_endpoint"])}
        with self._client() as c:
            r = c.post(meta["token_endpoint"], data=form)
            if r.status_code != 200:
                raise ESignetError("Fayda did not accept the sign-in. Please try again.")
            tokens = r.json()
            try:
                idt = self._check(tokens["id_token"])
            except (KeyError, jose.JoseError) as exc:
                raise ESignetError("Fayda's answer could not be checked.") from exc
            now = self._clock()
            aud = idt.get("aud")
            if (idt.get("iss") != meta["issuer"] or not (aud == self.s.client_id or (isinstance(aud, list) and self.s.client_id in aud))
                    or idt.get("exp", 0) <= now or idt.get("iat", now) > now + 60 or idt.get("nonce") != nonce):
                raise ESignetError("Fayda's answer was not meant for this sign-in.")
            u = c.get(meta["userinfo_endpoint"], headers={"Authorization": f"Bearer {tokens.get('access_token', '')}"})
        if u.status_code != 200:
            raise ESignetError("Fayda's details for this person could not be fetched.")
        body = u.text.strip()
        if body.count(".") == 4:
            raise ESignetError("Fayda sent an encrypted answer, which this service cannot read yet.")
        try:
            info = self._check(body) if body.count(".") == 2 else u.json()
        except (jose.JoseError, ValueError) as exc:
            raise ESignetError("Fayda's details could not be checked.") from exc
        if info.get("sub") != idt.get("sub"):
            raise ESignetError("Fayda's answers do not match each other.")
        return {**idt, **info}

    def fin(self, claims: dict) -> str:
        value = str(claims.get(self.s.id_claim) or "").strip()
        if not valid_fin(value):
            raise ESignetError("Fayda did not send a Fayda number for this person.")
        return value


class SignIns:
    """State kept between sending a person to Fayda and their return: ten minutes, one use."""

    def __init__(self, db: "str | Database") -> None:
        self.db = connect(db)
        self.db.add_column("fayda_sign_ins", "consent_id", "TEXT")   # tables made before 0.18
        self.db.add_column("fayda_sign_ins", "return_to", "TEXT")    # tables made before 0.19
        self.db.executescript(SCHEMA)

    def start(self, consent_id: str | None = None, return_to: str = "/me") -> tuple[str, str, str]:
        """consent_id: the request the person started this sign-in to agree to (kept in the database, so any
        server can finish the sign-in)."""
        state, nonce, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        until = (datetime.now(timezone.utc) + timedelta(minutes=STATE_MINUTES)).isoformat()
        self.db.execute("INSERT INTO fayda_sign_ins (state_hash, nonce, verifier, expires_at, consent_id, return_to) "
                        "VALUES (?,?,?,?,?,?)", (hashlib.sha256(state.encode()).hexdigest(), nonce, verifier, until, consent_id,
                                                 return_to))
        return state, nonce, verifier

    def take(self, state: str) -> tuple[str, str, str | None, str] | None:
        h = hashlib.sha256(state.encode()).hexdigest()
        with self.db.transaction():
            r = self.db.execute("SELECT nonce, verifier, expires_at, consent_id, return_to FROM fayda_sign_ins "
                                "WHERE state_hash = ?", (h,)).fetchone()
            self.db.execute("DELETE FROM fayda_sign_ins WHERE state_hash = ?", (h,))
        if r is None or r["expires_at"] <= datetime.now(timezone.utc).isoformat():
            return None
        return r["nonce"], r["verifier"], r["consent_id"], r["return_to"] or "/me"

    def purge(self) -> int:
        return self.db.execute("DELETE FROM fayda_sign_ins WHERE expires_at <= ?",
                               (datetime.now(timezone.utc).isoformat(),)).rowcount
