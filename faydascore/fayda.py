"""The real Fayda connection, written to Fayda's published partner steps.

UNTESTED AGAINST THE REAL SERVICE. It follows the "Fayda Platform API Specification" (NIDP, 2022)
and the pages "How to sign requests using JWS" and "Cryptographic standards" on nidp.atlassian.net.
It is tested only against a fake Fayda server in tests/, which checks the signature and decrypts
the request. That shows the pieces fit together; it does not show Fayda accepts them. Try it in
Fayda's test area as soon as FaydaVerse issues partner credentials.

The three steps:
  1. Client authentication. POST /v1/authmanager/authenticate/clientidsecretkey with the
     client ID, secret key and app ID. The token comes back in a cookie named Authorization.
  2. OTP request. POST /idauthentication/v1/otp/{licence key}/{partner ID}/{partner API key}.
     Fayda texts a one-time code to the phone on the person's Fayda record, so this service
     never needs anyone's phone number. Every request carries a Signature header: a JWS
     (RS256) over the exact body bytes, with the partner's certificate in x5c.
  3. Resident authentication. POST /idauthentication/v1/auth/{licence key}/{partner ID}/{API key}.
     The code goes in a request block encrypted with a fresh AES-GCM key. That key is
     encrypted with Fayda's public key (RSA-OAEP, SHA-256). A SHA-256 hash of the block, as
     hexadecimal and encrypted the same way, lets Fayda check nothing was changed.

Things to confirm in Fayda's test area (each is a setting below, so no code change is needed):
  - id_type: whether the 12-digit FIN is sent as "UIN", or whether Fayda wants a "VID". The spec
    says "Recommended configuration is VID only", and its examples use 16-digit numbers.
  - The AES-GCM layout. MOSIP-based systems usually append the 12-byte nonce after the
    ciphertext and tag ("ciphertext_tag_nonce"). The other common layout is "nonce_ciphertext_tag".
  - Whether the hash is upper- or lower-case hexadecimal (upper here, as MOSIP writes it).
  - The OAEP mask function: SHA-256 here, as its name says. Some Java systems use SHA-1 for the mask.
  - Whether the JWS carries the body (default) or is "detached".
  - How long the client token lasts. It is renewed here after 20 minutes, or at once on a 401.

Fayda's current partner route is also offered as "VeriFayda 2.0" (eSignet, OpenID Connect). That
suits an app sign-in with a redirect to Fayda's own page. FaydaScore's lender and phone-menu
flows need a code checked server to server, which is the route written here.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

OTP_PATH = "/idauthentication/v1/otp/{licence}/{partner}/{api_key}"
AUTH_PATH = "/idauthentication/v1/auth/{licence}/{partner}/{api_key}"
CLIENT_AUTH_PATH = "/v1/authmanager/authenticate/clientidsecretkey"


class FaydaError(Exception):
    """Fayda could not be reached, or refused the request for a reason other than a wrong code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def now_iso() -> str:
    """Fayda's time format: ISO 8601 with milliseconds, in UTC."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class FaydaSettings:
    base_url: str                 # given by FaydaVerse, e.g. the test area first
    client_id: str
    secret_key: str
    app_id: str
    licence_key: str              # the "FISP licence key"
    partner_id: str
    partner_api_key: str
    partner_private_key_pem: bytes
    partner_certificate_pem: bytes
    fayda_certificate_pem: bytes  # Fayda's public certificate, given in PEM format
    env: str = "Staging"          # "Staging", "Developer", "Pree-Production" (sic) or "Production"
    domain_uri: str = ""          # defaults to base_url
    id_type: str = "UIN"          # see the module note: "UIN" or "VID"
    otp_channel: tuple[str, ...] = ("PHONE",)
    gcm_layout: str = "ciphertext_tag_nonce"
    hash_upper: bool = True
    oaep_mask_sha1: bool = False
    detached_jws: bool = False
    timeout: float = 10.0

    @classmethod
    def from_env(cls, env) -> "FaydaSettings":
        """FAYDASCORE_FAYDA_* settings; the three PEM settings are paths to files."""
        get = lambda name, default=None: env.get(f"FAYDASCORE_FAYDA_{name}", default)
        need = ["BASE_URL", "CLIENT_ID", "SECRET_KEY", "APP_ID", "LICENCE_KEY", "PARTNER_ID", "PARTNER_API_KEY",
                "PARTNER_KEY_FILE", "PARTNER_CERT_FILE", "FAYDA_CERT_FILE"]
        missing = [f"FAYDASCORE_FAYDA_{n}" for n in need if not get(n)]
        if missing:
            raise RuntimeError(f"The Fayda connection needs: {', '.join(missing)}")
        return cls(
            base_url=get("BASE_URL"), client_id=get("CLIENT_ID"), secret_key=get("SECRET_KEY"), app_id=get("APP_ID"),
            licence_key=get("LICENCE_KEY"), partner_id=get("PARTNER_ID"), partner_api_key=get("PARTNER_API_KEY"),
            partner_private_key_pem=Path(get("PARTNER_KEY_FILE")).read_bytes(),
            partner_certificate_pem=Path(get("PARTNER_CERT_FILE")).read_bytes(),
            fayda_certificate_pem=Path(get("FAYDA_CERT_FILE")).read_bytes(),
            env=get("ENV", "Staging"), id_type=get("ID_TYPE", "UIN"),
            gcm_layout=get("GCM_LAYOUT", "ciphertext_tag_nonce"))


class FaydaPlatform:
    """IdentityProvider backed by Fayda. Drop-in for MockFayda: request_otp, then verify_otp."""

    TOKEN_SECONDS = 20 * 60

    def __init__(self, settings: FaydaSettings, transport=None, clock=time.monotonic) -> None:
        import httpx
        from urllib.parse import urlparse
        from cryptography import x509
        from cryptography.hazmat.primitives import serialization

        url = urlparse(settings.base_url)
        if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Fayda must be reached over https.")
        if settings.id_type not in ("UIN", "VID"):
            raise ValueError("id_type is UIN or VID.")
        if settings.gcm_layout not in ("ciphertext_tag_nonce", "nonce_ciphertext_tag"):
            raise ValueError("gcm_layout is ciphertext_tag_nonce or nonce_ciphertext_tag.")
        self.s = settings
        self._client = httpx.Client(base_url=settings.base_url.rstrip("/"), timeout=settings.timeout, transport=transport)
        self._clock = clock
        self._token: str | None = None
        self._token_at = 0.0
        self._key = serialization.load_pem_private_key(settings.partner_private_key_pem, password=None)
        self._cert_der = x509.load_pem_x509_certificate(settings.partner_certificate_pem).public_bytes(serialization.Encoding.DER)
        fayda_cert = x509.load_pem_x509_certificate(settings.fayda_certificate_pem)
        self._fayda_key = fayda_cert.public_key()
        self.thumbprint = hashlib.sha256(fayda_cert.public_bytes(serialization.Encoding.DER)).hexdigest()

    # ---- step 1: client authentication ---------------------------------------------------
    def _authenticate(self) -> str:
        body = {"id": "string", "version": "string", "requesttime": now_iso(), "metadata": {},
                "request": {"clientId": self.s.client_id, "secretKey": self.s.secret_key, "appId": self.s.app_id}}
        resp = self._send("POST", CLIENT_AUTH_PATH, json=body)
        token = resp.cookies.get("Authorization") or resp.headers.get("authorization")
        if resp.status_code != 200 or not token:
            raise FaydaError(_first_error(resp) or "client_auth", "Fayda refused the client credentials.")
        self._token, self._token_at = token, self._clock()
        return token

    def _token_now(self) -> str:
        if self._token is None or self._clock() - self._token_at > self.TOKEN_SECONDS:
            return self._authenticate()
        return self._token

    # ---- signing and encryption ----------------------------------------------------------
    def sign(self, body: bytes) -> str:
        """A JWS (RS256) over the exact body bytes, with the partner's certificate in x5c."""
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        header = b64url(json.dumps({"x5c": [base64.b64encode(self._cert_der).decode()], "alg": "RS256", "typ": "JWS"},
                                   separators=(",", ":")).encode())
        payload = b64url(body)
        signature = self._key.sign(f"{header}.{payload}".encode(), padding.PKCS1v15(), hashes.SHA256())
        return f"{header}.{'' if self.s.detached_jws else payload}.{b64url(signature)}"

    def _aes_gcm(self, key: bytes, data: bytes) -> bytes:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        nonce = os.urandom(12)
        sealed = AESGCM(key).encrypt(nonce, data, None)       # ciphertext followed by the 16-byte tag
        return sealed + nonce if self.s.gcm_layout == "ciphertext_tag_nonce" else nonce + sealed

    def _wrap_key(self, key: bytes) -> bytes:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        mask = hashes.SHA1() if self.s.oaep_mask_sha1 else hashes.SHA256()
        return self._fayda_key.encrypt(key, padding.OAEP(mgf=padding.MGF1(mask), algorithm=hashes.SHA256(), label=None))

    # ---- sending ---------------------------------------------------------------------------
    def _send(self, method: str, path: str, **kwargs):
        try:
            return self._client.request(method, path, **kwargs)
        except Exception as exc:   # network trouble: the caller tells the person to try later
            raise FaydaError("unreachable", f"Fayda could not be reached: {type(exc).__name__}") from exc

    def _post_signed(self, path: str, body: dict) -> dict:
        raw = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()
        for attempt in (1, 2):
            headers = {"Authorization": self._token_now(), "Signature": self.sign(raw), "Content-Type": "application/json"}
            resp = self._send("POST", path, content=raw, headers=headers)
            if resp.status_code == 401 and attempt == 1:
                self._token = None            # the token ran out: sign in again once
                continue
            if resp.status_code >= 500 or resp.status_code in (401, 403):
                raise FaydaError(_first_error(resp) or str(resp.status_code), "Fayda refused or failed the request.")
            try:
                return resp.json()
            except ValueError as exc:
                raise FaydaError("bad_answer", "Fayda's answer was not JSON.") from exc
        raise FaydaError("client_auth", "Fayda refused the client token twice.")

    def _paths(self, template: str) -> str:
        return template.format(licence=self.s.licence_key, partner=self.s.partner_id, api_key=self.s.partner_api_key)

    def _common(self, transaction_id: str, fin: str) -> dict:
        return {"requestTime": now_iso(), "env": self.s.env, "domainUri": self.s.domain_uri or self.s.base_url,
                "transactionID": transaction_id, "individualId": fin, "individualIdType": self.s.id_type}

    # ---- the IdentityProvider interface ---------------------------------------------------
    def request_otp(self, fin: str) -> str:
        """Ask Fayda to text a code to the person. Returns the transaction ID to verify it with."""
        transaction_id = f"{secrets.randbelow(10**10):010d}"   # Fayda's example is 10 digits
        body = {"id": "fayda.identity.otp", "version": "1.0", **self._common(transaction_id, fin),
                "otpChannel": list(self.s.otp_channel)}
        answer = self._post_signed(self._paths(OTP_PATH), body)
        if answer.get("errors"):
            e = answer["errors"][0]
            raise FaydaError(e.get("errorCode", "otp_refused"), e.get("errorMessage", "Fayda would not send a code."))
        return transaction_id

    def verify_otp(self, fin: str, txn_id: str, code: str) -> bool:
        """True only if Fayda confirms the code for this person and transaction."""
        session_key = os.urandom(32)
        block = json.dumps({"timestamp": now_iso(), "otp": code}, separators=(",", ":")).encode()
        digest = hashlib.sha256(block).hexdigest()
        body = {"id": "fayda.identity.auth", "version": "1.0", **self._common(txn_id, fin),
                "requestedAuth": {"otp": True, "demo": False, "bio": False},
                "consentObtained": True,
                "thumbprint": self.thumbprint,
                "requestSessionKey": b64url(self._wrap_key(session_key)),
                "requestHMAC": b64url(self._aes_gcm(session_key, (digest.upper() if self.s.hash_upper else digest).encode())),
                "request": b64url(self._aes_gcm(session_key, block))}
        answer = self._post_signed(self._paths(AUTH_PATH), body)
        return bool((answer.get("response") or {}).get("authStatus") is True)


def _first_error(resp) -> str | None:
    try:
        errors = resp.json().get("errors") or []
        return errors[0].get("errorCode") if errors else None
    except Exception:
        return None
