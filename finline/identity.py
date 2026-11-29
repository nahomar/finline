"""Identity and consent checks through Fayda.

The service never stores a person's Fayda number. It stores a keyed fingerprint of it
(`fin_key`), which lets it recognise the same person again without being able to recover
the number.

`MockFayda` stands in for the real Fayda platform so the whole flow can be run and tested
today. `FaydaPlatform` (in fayda.py) is the real connection, written to Fayda's published
steps: client authentication, an OTP request, then resident authentication. It has been tested
only against a fake Fayda server, so it stays off until FaydaVerse issues partner credentials.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import OrderedDict
from typing import Protocol


def fin_key(fin: str, secret: str) -> str:
    """A stable, non-reversible key for one person (version 1 form; see KeyRing)."""
    return hmac.new(secret.encode(), fin.strip().encode(), hashlib.sha256).hexdigest()


class LocalHmac:
    """A fingerprint key held by this service. Fast, and fine for demos and tests. If the key and
    the database were both stolen, every Fayda number could be tried in minutes on one graphics
    card, because there are only 10^12 of them. Use VaultTransit before real people's data."""

    remote = False

    def __init__(self, secret: str) -> None:
        if not secret:
            raise ValueError("A fingerprint secret cannot be empty.")
        self._secret = secret

    def digest_many(self, values: list[str]) -> list[str]:
        return [hmac.new(self._secret.encode(), v.encode(), hashlib.sha256).hexdigest() for v in values]


class VaultTransit:
    """The fingerprint key lives in HashiCorp Vault (or its open fork OpenBao), never in this
    service. Vault's Transit engine makes the keyed hash: the service sends a value and gets the
    hash back. A stolen copy of the service and its database then reveals nothing, and every
    request to Vault is logged and can be rate-limited, so the Fayda numbers cannot be tried one
    by one. Vault can keep its own keys in a hardware security module.

    key_version pins one version of the Vault key, so fingerprints stay the same when the key is
    rotated inside Vault. Moving to a new Vault key version is a new KeyRing version here.
    """

    remote = True
    BATCH = 1000

    def __init__(self, url: str, token: str, key_name: str, key_version: int, timeout: float = 3.0,
                 transport=None) -> None:
        import httpx
        from urllib.parse import urlparse

        address = urlparse(url)
        if address.scheme != "https" and address.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Vault must be reached over https.")
        if not token or not key_name or key_version < 1:
            raise ValueError("Vault needs a token, a key name and a key version from 1 up.")
        self.key_name, self.key_version = key_name, key_version
        self._client = httpx.Client(base_url=url.rstrip("/"), headers={"X-Vault-Token": token},
                                    timeout=timeout, transport=transport)

    def digest_many(self, values: list[str]) -> list[str]:
        import base64

        out: list[str] = []
        for i in range(0, len(values), self.BATCH):
            chunk = values[i:i + self.BATCH]
            resp = self._client.post(
                f"/v1/transit/hmac/{self.key_name}/sha2-256",
                json={"key_version": self.key_version,
                      "batch_input": [{"input": base64.b64encode(v.encode()).decode()} for v in chunk]})
            resp.raise_for_status()
            results = resp.json()["data"]["batch_results"]
            if len(results) != len(chunk) or any(r.get("error") for r in results):
                raise RuntimeError("Vault did not return a fingerprint for every value.")
            out += [base64.b64decode(r["hmac"].split(":", 2)[2]).hex() for r in results]   # "vault:v1:<base64>"
        return out


class KeyRing:
    """Versioned keys for every fingerprint the service makes.

    The newest version makes all new fingerprints. Older versions are kept only so that data
    written under them can still be found. When a person is next seen, their rows are moved to
    the newest version ("re-fingerprinted lazily"). The audit trail is never rewritten, because
    that would break its hash chain; it is searched under every version instead.

    Each version is either a secret held here (a string) or a key held in a vault (VaultTransit).
    Version 1 fingerprints carry no prefix, so data written before versions existed still
    matches. Later versions are written as "v2:...", "v3:..." and so on.

    Do not remove an old version while `python -m finline.jobs` still reports rows under it: a
    lock or a consent written under it would no longer be found.
    """

    CACHE = 10_000   # fingerprints remembered in memory, so a vault is asked once per person, not per request

    def __init__(self, secrets: "str | dict | KeyRing") -> None:
        if isinstance(secrets, KeyRing):
            secrets = dict(secrets._given)
        if isinstance(secrets, str):
            secrets = {1: secrets}
        if not secrets or min(secrets) < 1 or any(isinstance(v, str) and not v for v in secrets.values()):
            raise ValueError("Give at least one non-empty secret, numbered from version 1.")
        self._given = dict(secrets)
        self._versions = {v: LocalHmac(k) if isinstance(k, str) else k for v, k in secrets.items()}
        self.current = max(self._versions)
        self._cache: "OrderedDict[tuple[int, str], str]" = OrderedDict()
        self._lock = threading.Lock()

    @property
    def secret(self) -> str:
        """The newest secret held here. Sign-in sessions and the pilot's group split use it."""
        local = [v for v, k in self._given.items() if isinstance(k, str)]
        if not local:
            raise ValueError("Keep one local secret (FINLINE_SECRET) for sign-in sessions.")
        return self._given[max(local)]

    @property
    def rotated(self) -> bool:
        return len(self._versions) > 1

    @property
    def in_vault(self) -> bool:
        return getattr(self._versions[self.current], "remote", False)

    def fingerprints(self, values: list[str], version: int | None = None) -> list[str]:
        v = version or self.current
        maker = self._versions[v]
        cleaned = [x.strip() for x in values]
        if not maker.remote:
            digests = maker.digest_many(cleaned)
        else:
            with self._lock:
                known = {x: self._cache.get((v, x)) for x in cleaned}
            missing = sorted({x for x, d in known.items() if d is None})
            if missing:
                for x, d in zip(missing, maker.digest_many(missing)):
                    known[x] = d
                with self._lock:
                    for x in missing:
                        self._cache[(v, x)] = known[x]
                    while len(self._cache) > self.CACHE:
                        self._cache.popitem(last=False)
            digests = [known[x] for x in cleaned]
        return digests if v == 1 else [f"v{v}:{d}" for d in digests]

    def fingerprint(self, value: str, version: int | None = None) -> str:
        return self.fingerprints([value], version)[0]

    def key(self, fin: str) -> str:
        return self.fingerprint(fin)

    def all_keys(self, fin: str) -> list[str]:
        """The person's fingerprint under every version, newest first."""
        return [self.fingerprint(fin, v) for v in sorted(self._versions, reverse=True)]

    def old_keys(self, fin: str) -> list[str]:
        return self.all_keys(fin)[1:]

    def all_fingerprints(self, value: str) -> list[str]:
        return [self.fingerprint(value, v) for v in sorted(self._versions, reverse=True)]

    def audit_key(self) -> bytes:
        """The key for the audit trail's hash chain, from the OLDEST local secret, so adding key versions
        never changes it. Keep FINLINE_SECRET for as long as the audit trail it signed is kept."""
        local = sorted(v for v, k in self._given.items() if isinstance(k, str))
        if not local:
            raise ValueError("Keep one local secret (FINLINE_SECRET) for the audit trail.")
        return hmac.new(self._given[local[0]].encode(), b"finline-audit-chain", hashlib.sha256).digest()

    def current_prefix(self) -> str | None:
        """What every up-to-date fingerprint starts with (None for version 1, which has no prefix)."""
        return None if self.current == 1 else f"v{self.current}:"


FIN_PATTERN = re.compile(r"[0-9]{12}")
CODE_PATTERN = re.compile(r"[0-9]{6}")


def valid_fin(fin: str) -> bool:
    """Exactly 12 ASCII digits. str.isdigit() is not enough: it also accepts fullwidth, Arabic-Indic and
    Ethiopic digits, which would make a second fingerprint for the same person and slip past their lock."""
    return isinstance(fin, str) and FIN_PATTERN.fullmatch(fin) is not None


def valid_code(code: str) -> bool:
    return isinstance(code, str) and CODE_PATTERN.fullmatch(code) is not None


class IdentityProvider(Protocol):
    def request_otp(self, fin: str) -> str: ...
    def verify_otp(self, fin: str, txn_id: str, code: str) -> bool: ...


class MockFayda:
    """In-memory stand-in. Sends no real messages; the code can be read back for demos and tests.

    Like a real one-time code, each code works once, allows three tries and expires after ten
    minutes. Codes live in this process only, so the stand-in cannot be shared by several workers.
    """

    MAX_ATTEMPTS = 3
    CODE_MINUTES = 10

    def __init__(self, clock=time.monotonic, details_by_fin: dict | None = None) -> None:
        self._pending: dict[str, tuple[str, str, int, float]] = {}  # txn_id -> (fin, code, attempts, expires)
        self._lock = threading.Lock()
        self._clock = clock
        self._details = details_by_fin or {}   # made-up identity details, demo only (synth.DEMO_DETAILS)

    def details(self, fin: str, fields: tuple[str, ...]) -> dict:
        """The stand-in's made-up details for a lender's form. A real Fayda gives them only through its own
        sign-in page (eSignet), where the person chooses what to release."""
        known = self._details.get(fin, {})
        return {f: known[f] for f in fields if f in known}

    def _forget_expired(self) -> None:
        now = self._clock()
        for txn_id in [t for t, e in self._pending.items() if e[3] <= now]:
            del self._pending[txn_id]

    def request_otp(self, fin: str) -> str:
        txn_id = secrets.token_hex(8)
        code = f"{secrets.randbelow(1_000_000):06d}"
        with self._lock:
            self._forget_expired()
            self._pending[txn_id] = (fin, code, 0, self._clock() + self.CODE_MINUTES * 60)
        return txn_id

    def verify_otp(self, fin: str, txn_id: str, code: str) -> bool:
        with self._lock:
            entry = self._pending.get(txn_id)
            if entry is None:
                return False
            want_fin, want_code, attempts, expires = entry
            if attempts >= self.MAX_ATTEMPTS or expires <= self._clock():
                del self._pending[txn_id]
                return False
            if want_fin == fin and valid_code(code) and hmac.compare_digest(want_code, code):
                del self._pending[txn_id]  # one use only
                return True
            self._pending[txn_id] = (want_fin, want_code, attempts + 1, expires)
            return False

    def peek_code(self, txn_id: str) -> str | None:
        """Demo and test helper only: what the person's phone would have received."""
        with self._lock:
            entry = self._pending.get(txn_id)
            return entry[1] if entry and entry[3] > self._clock() else None


# The real connection lives in finline/fayda.py (untested against the real service; see its notes).
from .fayda import FaydaError, FaydaPlatform, FaydaSettings  # noqa: E402,F401
