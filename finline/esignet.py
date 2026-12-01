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

Written to NIDP's "VeriFayda 2.0 (eSignet) Relying Party Integration Documentation" (Confluence 845905921,
version 23, 23 October 2026), v1.8: a unique jti in every client assertion, the private key as a base64 RSA JWK,
encrypted user information (JWE) for clients registered for it, claims_locales, and every published error
code turned into a plain message. FaydaVerse's public test area (esignet.ida.fayda.et) publishes test clients,
test people and a test code for exactly this (partner.fayda.et/docs, read 30 November 2026).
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
    """Fayda's sign-in did not complete. The message is safe to show; code is Fayda's error code, if any."""

    def __init__(self, message: str, code: str = "") -> None:
        super().__init__(message)
        self.code = code


# The VeriFayda 2.0 guide's error tables (sections 3.1 and 3.2), as plain messages for the person.
CALLBACK_ERRORS = {
    "consent_request_rejected": "You cancelled the Fayda sign-in. Nothing was shared.",
    "consent_details_rejected": "You chose not to share the details the lender asked for. Nothing was shared.",
    "transaction_timeout": "The Fayda sign-in took too long. Please start again.",
    "invalid_transaction": "The Fayda sign-in expired. Please start again.",
    "invalid_accepted_claim": "Fayda could not share a detail the lender needs. Please start again and accept it, or ask the lender.",
    "invalid_permitted_scope": "This service asked Fayda for something it may not ask for. Please tell FINline.",
}
TOKEN_ERRORS = {
    "invalid_grant": "The Fayda sign-in expired or was already used. Please start again.",
    "invalid_transaction": "The Fayda sign-in expired or was already used. Please start again.",
    "invalid_client": "FINline's connection to Fayda is not set up correctly. Please tell FINline.",
    "invalid_assertion": "FINline's connection to Fayda is not set up correctly. Please tell FINline.",
    "unknown_error": "Fayda is not answering right now. Please try again later.",
}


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
    userinfo_key: str | None = None      # base64 JWK of the key that opens encrypted user information (v1.8)
    ui_locales: str | None = None        # Fayda's page language; the test area offers only "en" (discovery, 30 Nov 2026)
    claims_locales: str = "en am"
    test_people: dict | None = None      # demo only: a Fayda test person's number -> one of FINline's made-up people

    @staticmethod
    def from_env(env: dict | None = None) -> "ESignetSettings | None":
        env = os.environ if env is None else env
        if not env.get("FINLINE_ESIGNET_URL"):
            return None
        missing = [k for k in ("FINLINE_ESIGNET_CLIENT_ID", "FINLINE_ESIGNET_PRIVATE_KEY", "FINLINE_ESIGNET_REDIRECT_URI")
                   if not env.get(k)]
        if missing:
            raise RuntimeError(f"Sign in with Fayda needs {', '.join(missing)}.")
        key_path = env["FINLINE_ESIGNET_PRIVATE_KEY"]    # a file: PEM, JWK, or a base64 JWK on one line
        with open(key_path, encoding="utf-8") as f:
            pem = f.read()
        opt = lambda name: env.get(f"FINLINE_ESIGNET_{name}") or None
        enc = None
        if opt("USERINFO_KEY"):
            with open(env["FINLINE_ESIGNET_USERINFO_KEY"], encoding="utf-8") as f:
                enc = f.read()
        people = None
        if opt("TEST_PEOPLE"):   # "3078213602903794:100000000002,6250724964867341:100000000003"
            people = dict(pair.split(":", 1) for pair in env["FINLINE_ESIGNET_TEST_PEOPLE"].split(",") if ":" in pair)
        return ESignetSettings(env["FINLINE_ESIGNET_URL"].rstrip("/"), env["FINLINE_ESIGNET_CLIENT_ID"], pem,
                               env["FINLINE_ESIGNET_REDIRECT_URI"], opt("ID_CLAIM") or "individual_id",
                               opt("ACR") or ESignetSettings.acr_values, opt("SCOPE") or "openid profile",
                               opt("AUTHORIZE_URL"), opt("TOKEN_URL"), opt("USERINFO_URL"), opt("JWKS_URL"), opt("ISSUER"),
                               enc, opt("UI_LOCALES"), opt("CLAIMS_LOCALES") or "en am", people)


class ESignet:
    def __init__(self, settings: ESignetSettings, transport=None, clock=time.time) -> None:
        if not settings.base_url.startswith("https://") and transport is None:
            raise ValueError("Fayda's eSignet address must start with https://")
        self.s, self._transport, self._clock = settings, transport, clock
        self._key = jose.load_private_key(settings.private_key_pem)
        if jose.alg_for(self._key) != "RS256":
            raise ValueError("eSignet expects an RSA key for the client assertion.")
        self._enc_key = jose.load_private_key(settings.userinfo_key) if settings.userinfo_key else None
        self.last_claim_names: list[str] = []   # for the connection check: which claims came back (never values)
        self.last_failure: dict = {}             # for the connection check: which step failed and why (never values)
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
        return jose.verify(token, key, algs=("RS256", "PS256", "ES256"))[1]   # the test area signs with PS256

    def authorize_url(self, state: str, nonce: str, verifier: str, ui_locales: str = "am en",
                      extra_claims: tuple[str, ...] = ()) -> str:
        """extra_claims: details a lender's consent asks for (name, birthdate, ...). They are voluntary: Fayda's
        own page shows them to the person, who may refuse any of them."""
        challenge = jose.b64url(hashlib.sha256(verifier.encode()).digest())
        wanted = {self.s.id_claim: {"essential": True}, **{c: {"essential": False} for c in extra_claims}}
        query = {"response_type": "code", "client_id": self.s.client_id, "redirect_uri": self.s.redirect_uri,
                 "scope": self.s.scope, "state": state, "nonce": nonce, "code_challenge": challenge,
                 "code_challenge_method": "S256", "acr_values": self.s.acr_values, "ui_locales": self.s.ui_locales or ui_locales,
                 "claims_locales": self.s.claims_locales, "claims": json.dumps({"userinfo": wanted, "id_token": {}})}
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
                code = (r.json() if r.headers.get("content-type", "").startswith("application/json") else {}).get("error", "")
                raise ESignetError(TOKEN_ERRORS.get(code, "Fayda did not accept the sign-in. Please try again."), code)
            tokens = r.json()
            try:
                idt = self._check(tokens["id_token"])
            except (KeyError, jose.JoseError) as exc:
                # For the connection check: what failed, with the token's header only (algorithm, key id), never claims
                try:
                    head = {k: v for k, v in jose.parts(tokens.get("id_token", ""))[0].items() if k in ("alg", "kid", "typ")}
                except Exception:
                    head = {}
                self.last_failure = {"step": "id_token", "error": f"{type(exc).__name__}: {exc}", "fields": sorted(tokens),
                                     "header": head, "published_kids": [k.get("kid") for k in (self._jwks or {}).get("keys", [])]}
                raise ESignetError("Fayda's answer could not be checked.", "id_token_check") from exc
            now = self._clock()
            aud = idt.get("aud")
            problems = [name for name, bad in (
                ("issuer", idt.get("iss") != meta["issuer"]),
                ("audience", not (aud == self.s.client_id or (isinstance(aud, list) and self.s.client_id in aud))),
                ("expired", idt.get("exp", 0) <= now), ("issued_in_future", idt.get("iat", now) > now + 60),
                ("nonce", idt.get("nonce") != nonce)) if bad]
            if problems:
                # For the connection check: which claim failed, with the issuer/audience values (service names, not people)
                self.last_failure = {"step": "id_token_claims", "problems": problems, "iss": idt.get("iss"),
                                     "expected_iss": meta["issuer"], "aud_is_list": isinstance(aud, list),
                                     "aud_matches": aud == self.s.client_id or (isinstance(aud, list) and self.s.client_id in aud),
                                     "seconds_to_exp": round(idt.get("exp", 0) - now), "iat_minus_now": round(idt.get("iat", now) - now),
                                     "nonce_present": "nonce" in idt}
                raise ESignetError("Fayda's answer was not meant for this sign-in.", "id_token_claims")
            u = c.get(meta["userinfo_endpoint"], headers={"Authorization": f"Bearer {tokens.get('access_token', '')}"})
        if u.status_code != 200:
            raise ESignetError("Fayda's details for this person could not be fetched.", u.headers.get("www-authenticate", ""))
        body = u.text.strip()
        if body.count(".") == 4:   # encrypted (v1.8, clients registered for it): open it, then check the signed token inside
            if self._enc_key is None:
                raise ESignetError("Fayda sent an encrypted answer; set FINLINE_ESIGNET_USERINFO_KEY.")
            try:
                body = jose.jwe_decrypt(body, self._enc_key).decode().strip()
            except jose.JoseError as exc:
                raise ESignetError("Fayda's encrypted answer could not be opened.") from exc
        try:
            info = self._check(body) if body.count(".") == 2 and not body.startswith("{") else u.json()
        except (jose.JoseError, ValueError) as exc:
            try:
                head = {k: v for k, v in jose.parts(body)[0].items() if k in ("alg", "kid", "typ", "x5t#S256")}
            except Exception:
                head = {}
            self.last_failure = {"step": "userinfo", "error": f"{type(exc).__name__}: {exc}", "content_type": u.headers.get("content-type"),
                                 "parts": body.count(".") + 1, "header": head,
                                 "published_kids": [k.get("kid") for k in (self._jwks or {}).get("keys", [])]}
            raise ESignetError("Fayda's details could not be checked.", "userinfo_check") from exc
        if info.get("sub") != idt.get("sub"):
            raise ESignetError("Fayda's answers do not match each other.")
        merged = {**idt, **info}
        for k in list(merged):   # with two claims_locales, keys carry the language: "name#en", "name#am" (section 2.5)
            base, _, lang = k.partition("#")
            if lang and base not in merged and lang == "en":
                merged[base] = merged[k]
        self.last_claim_names = sorted(merged)
        return merged

    def fin(self, claims: dict) -> str:
        value = str(claims.get(self.s.id_claim) or "").strip()
        if self.s.test_people and value in self.s.test_people:
            return self.s.test_people[value]   # demo: Fayda's test person shown as one of FINline's made-up people
        if not valid_fin(value):
            raise ESignetError("Fayda did not send a Fayda number for this person.", "no_fin")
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
