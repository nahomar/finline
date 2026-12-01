"""Settings for running the service, read from environment variables.

    FINLINE_SECRET        A long private value. Every fingerprint is made with it. Required outside demo mode.
    FINLINE_SECRET_V2, FINLINE_SECRET_V3, ...
                           A newer key version. The highest number makes new fingerprints; older ones still
                           find old data, which moves to the newest version when the person is next seen.
                           Keep every secret in a hardware security module or a managed key vault.
    FINLINE_DEMO          1 = demo: made-up lenders and people, and one-time codes shown on screen.
                           0 = real use. If not set, demo mode is on only when FINLINE_SECRET is not set,
                           so a server given a secret never shows codes by accident.
    FINLINE_DB            The database file. Required outside demo mode, so the audit trail survives a restart.
    FINLINE_VAULT_ADDR, FINLINE_VAULT_TOKEN, FINLINE_VAULT_KEY, FINLINE_VAULT_KEY_VERSION, FINLINE_VAULT_RING_VERSION
                           Make fingerprints with a key held in HashiCorp Vault's Transit engine (or OpenBao),
                           so the key never sits in this service. It becomes the newest key version, and
                           existing data moves to it lazily. FINLINE_SECRET is still needed for sign-ins.
    FINLINE_LENDER_KEYS   Who may call the service: "key1:lender-a,key2:lender-a:officer,key3:service:operator".
                           Roles: manager (the default), officer, operator (the service's own staff).
    FINLINE_LENDERS       A JSON file listing the lenders that answer requests (see `load_lenders`).
    FINLINE_USSD_KEY      The key the telecom operator's menu gateway sends in X-Gateway-Key. Outside demo
                           mode the phone menu is switched off until this is set.
    FINLINE_IDENTITY      "mock" (default) or "fayda". With "fayda", the FINLINE_FAYDA_* settings listed in
                           finline/fayda.py (FaydaSettings.from_env) are needed. Untested against the real service.
    FINLINE_EXPLORE_SHARE, FINLINE_EXPLORE_LENDERS
                           Learning approvals in the pilot (see pilot.py): a share from 0 to 0.10, and the
                           lenders that agreed to it in writing ("lender-a,lender-b"). Off unless both are set.
    FINLINE_CHALLENGER2, FINLINE_CHALLENGER2_SHA256
                           A second silent challenger: the 28-fact model file and its checksum (see boosted.py).
                           Off unless set. Needs scikit-learn.
    FINLINE_MODEL         The model lenders see (default v1).
    FINLINE_CHALLENGER    The model scored silently beside it (default v2; empty for none).
    FINLINE_FAYDA_FEE     FaydaVerse's price per Fayda check, in birr. Passed through to the lender at cost on its
                           monthly statement. Not set = not billed (the price is not known yet).
    FINLINE_SMS_URL, FINLINE_SMS_KEY
                           The telecom operator's message gateway (HTTPS), addressed by Fayda number. A text message
                           goes out when a lender asks. Not set = no text messages (the app and menu still show requests).
    FINLINE_KEEP_CLOSED_DAYS  Delete consents, disputes, complaints and messages this many days after they end
                           (`python -m finline.jobs`). Set with a lawyer; the licence pack proposes 730. Not set = kept.
    FINLINE_MIN_AGE       No record is looked at for anyone younger (default 16, the Proclamation's age for a minor).
    FINLINE_AUDIT_KEY, FINLINE_SEAL_KEY
                           The audit chain's key and the sealing key, each from its own place (a vault), apart from
                           FINLINE_SECRET. Set them before real data: changing either later breaks what it already made.
    FINLINE_METRICS_KEY   The key monitoring sends (X-Metrics-Key) to read /metrics. Not set = /metrics is off.
    FINLINE_AUDIT_KEEP_DAYS  Used by `python -m finline.jobs` only: remove audit entries older than this
                           many days. Not set = keep everything. Agree the period with a lawyer first.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Mapping

from .connectors import CsvLender, HttpLender, LenderConnector
from .identity import VaultTransit
from .consent import MIN_AUDIT_KEEP_DAYS

ROLES = ("manager", "officer", "operator")


def parse_keys(raw: str) -> dict[str, str]:
    """ "key1:lender-a,key2:lender-b:officer" -> {"key1": "lender-a", "key2": "lender-b:officer"} """
    out = {}
    for pair in raw.split(","):
        key, sep, who = pair.strip().partition(":")
        if sep and key and who:
            out[key] = who
    return out


def load_lenders(path: str | Path, env: Mapping[str, str] = os.environ) -> list[LenderConnector]:
    """Read the lenders that answer requests from a JSON file, for example:

        [{"id": "lender-a", "name": "Lender A", "kind": "http",
          "base_url": "https://records.lender-a.et/finline", "api_key_env": "LENDER_A_API_KEY"},
         {"id": "bank-b", "name": "Bank B", "kind": "file", "path": "/data/bank-b.csv",
          "profile": "/data/bank-b-profile.json"}]

    `profile` is optional: how to read a daily file in the lender's own layout (finline/importer.py).

    Keys are never written in the file. `api_key_env` names the environment variable that holds
    the key. A daily file is read when the service starts, so restart it after new files arrive.
    """
    path = Path(path)
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError(f"{path.name}: expected a list of lenders.")
    out: list[LenderConnector] = []
    seen: set[str] = set()
    for n, e in enumerate(entries, start=1):
        if not isinstance(e, dict):
            raise ValueError(f"{path.name}: lender {n} must be an object with id, name and kind.")
        lender_id, name, kind = e.get("id"), e.get("name"), e.get("kind")
        if not lender_id or not name:
            raise ValueError(f"{path.name}: lender {n} needs an id and a name.")
        if lender_id in seen:
            raise ValueError(f"{path.name}: the lender id {lender_id} appears twice.")
        seen.add(lender_id)
        if kind == "http":
            key_var = e.get("api_key_env")
            if not e.get("base_url") or not key_var or not env.get(key_var):
                raise ValueError(f"{path.name}: {lender_id} needs base_url, and api_key_env naming a variable that is set.")
            out.append(HttpLender(lender_id, name, e["base_url"], env[key_var], timeout=float(e.get("timeout", 5.0))))
        elif kind == "file":
            if not e.get("path"):
                raise ValueError(f"{path.name}: {lender_id} needs the path of its daily file.")
            file_path = Path(e["path"])
            out.append(CsvLender(lender_id, name, file_path, file_date=date.fromtimestamp(file_path.stat().st_mtime),
                                 profile=e.get("profile")))
        else:
            raise ValueError(f"{path.name}: {lender_id} has kind {kind!r}; use 'http' or 'file'.")
    return out


@dataclass
class Settings:
    demo: bool
    secret: dict | None   # key version -> local secret (str) or VaultTransit
    db_path: str
    lender_keys: dict[str, str] = field(default_factory=dict)
    lenders: list[LenderConnector] = field(default_factory=list)
    model: str = "v1"
    challenger: str | None = "v2"
    ussd_key: str | None = None
    audit_keep_days: int | None = None
    identity: object | None = None   # None = the MockFayda stand-in
    explore_share: float = 0.0
    explore_lenders: tuple = ()
    challenger2: object | None = None
    esignet: object | None = None        # "Sign in with Fayda"; None until FINLINE_ESIGNET_* are set
    issuer_pem: str | None = None        # Ed25519 key that signs records for wallets
    public_url: str | None = None        # where this service is reached, named in every signed record
    holidays: str | None = None          # this year's moving public holidays, comma-separated dates
    max_checks_30_days: int | None = None     # pilot limits from the sandbox test plan; off unless set
    max_people_per_lender: int | None = None
    thin_file: bool = True               # score short records with the one-payment model, marked as such
    alert_consents: bool | None = None   # year-long alert consents: on in demo, off in real use unless set to 1
    cashflow_model: dict | None = None   # FINLINE_CASHFLOW_MODEL: a cash-flow scorecard fitted on real outcomes
    ring_model: dict | None = None       # FINLINE_RING_MODEL: a ring model fitted on lenders' fraud reports
    fayda_fee: float | None = None       # FINLINE_FAYDA_FEE: FaydaVerse's price per check in birr, passed through at cost
    sms_gateway: object | None = None    # FINLINE_SMS_URL and FINLINE_SMS_KEY: the telecom operator's message gateway
    keep_closed_days: int | None = None  # FINLINE_KEEP_CLOSED_DAYS: delete ended consents, disputes, cases this long after
    min_age: int = 16                    # FINLINE_MIN_AGE: no record is looked at below this age (Proclamation Art. 2(15), 11)
    audit_key: str | None = None         # FINLINE_AUDIT_KEY: the audit chain's own key (else made from FINLINE_SECRET)
    seal_key: str | None = None          # FINLINE_SEAL_KEY: the sealing key's own secret (else FINLINE_SECRET)
    metrics_key: str | None = None       # FINLINE_METRICS_KEY: monitoring reads /metrics with it

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        versions = {1: env["FINLINE_SECRET"]} if env.get("FINLINE_SECRET") else {}
        for name, value in env.items():
            m = re.fullmatch(r"FINLINE_SECRET_V(\d+)", name)
            if m and value and int(m.group(1)) >= 2:
                versions[int(m.group(1))] = value
        if env.get("FINLINE_VAULT_ADDR"):
            if not versions:
                raise RuntimeError("Set FINLINE_SECRET too: sign-in sessions use a local secret.")
            ring = env.get("FINLINE_VAULT_RING_VERSION", "")
            if not ring.isascii() or not ring.isdigit() or int(ring) < 2:
                raise RuntimeError("Set FINLINE_VAULT_RING_VERSION (2 or more): the key version the Vault key fills. "
                                   "It must never change, or data written under it is lost.")
            if int(ring) in versions:
                raise RuntimeError(f"Key version {ring} is already a local secret (FINLINE_SECRET_V{ring}). Pick another.")
            versions[int(ring)] = VaultTransit(
                env["FINLINE_VAULT_ADDR"], env.get("FINLINE_VAULT_TOKEN", ""),
                env.get("FINLINE_VAULT_KEY", "finline-fingerprints"), int(env.get("FINLINE_VAULT_KEY_VERSION", "1")))
        secret = versions or None
        flag = env.get("FINLINE_DEMO")
        real_use = [k for k in ("FINLINE_DB", "FINLINE_LENDERS", "FINLINE_LENDER_KEYS", "FINLINE_USSD_KEY",
                                "FINLINE_IDENTITY", "FINLINE_VAULT_ADDR") if env.get(k)]
        if flag is None and secret is None and real_use:
            raise RuntimeError(f"{', '.join(real_use)} set but no FINLINE_SECRET. Set the secret for real use, "
                               "or FINLINE_DEMO=1 for the demo. Demo mode is never switched on by a missing secret.")
        demo = flag == "1" if flag is not None else secret is None
        db_path = env.get("FINLINE_DB") or ":memory:"
        if not demo:
            if not secret:
                raise RuntimeError("Set FINLINE_SECRET to a long private value before running outside demo mode.")
            if env.get("FINLINE_SECRET") and len(env["FINLINE_SECRET"]) < 32:
                raise RuntimeError("FINLINE_SECRET is too short. Use at least 32 random characters "
                                   "(for example: python -c 'import secrets; print(secrets.token_urlsafe(32))').")
            if db_path == ":memory:":
                raise RuntimeError("Set FINLINE_DB to a database file outside demo mode. "
                                   "The audit trail and consents must survive a restart.")
        lenders = load_lenders(env["FINLINE_LENDERS"], env) if env.get("FINLINE_LENDERS") else []
        if not demo and any(isinstance(l, CsvLender) for l in lenders):
            from .api import FILE_STAYS_WITH_LENDER
            raise RuntimeError(FILE_STAYS_WITH_LENDER)
        keep = env.get("FINLINE_AUDIT_KEEP_DAYS")
        if keep and (not keep.isdigit() or int(keep) < MIN_AUDIT_KEEP_DAYS):
            raise RuntimeError(f"FINLINE_AUDIT_KEEP_DAYS must be a whole number of days, at least {MIN_AUDIT_KEEP_DAYS}.")
        return cls(
            demo=demo, secret=secret, db_path=db_path,
            lender_keys=parse_keys(env.get("FINLINE_LENDER_KEYS", "")),
            lenders=lenders,
            model=env.get("FINLINE_MODEL", "v1"),
            challenger=env.get("FINLINE_CHALLENGER", "v2") or None,
            ussd_key=env.get("FINLINE_USSD_KEY") or None,
            audit_keep_days=int(keep) if keep else None,
            identity=_identity_from_env(env),
            explore_share=float(env.get("FINLINE_EXPLORE_SHARE") or 0),
            explore_lenders=tuple(x.strip() for x in env.get("FINLINE_EXPLORE_LENDERS", "").split(",") if x.strip()),
            challenger2=_challenger2_from_env(env),
            esignet=_esignet_from_env(env),
            issuer_pem=_read(env.get("FINLINE_ISSUER_KEY")),
            public_url=_public_url(env.get("FINLINE_PUBLIC_URL"), demo),
            holidays=env.get("FINLINE_HOLIDAYS") or None,
            max_checks_30_days=_whole(env, "FINLINE_MAX_CHECKS_30_DAYS"),
            max_people_per_lender=_whole(env, "FINLINE_MAX_PEOPLE_PER_LENDER"),
            thin_file=env.get("FINLINE_THIN_FILE", "1") != "0",
            alert_consents={"1": True, "0": False}.get(env.get("FINLINE_ALERT_CONSENTS", "")),
            cashflow_model=_model(env.get("FINLINE_CASHFLOW_MODEL")),
            ring_model=_model(env.get("FINLINE_RING_MODEL")),
            fayda_fee=float(env["FINLINE_FAYDA_FEE"]) if env.get("FINLINE_FAYDA_FEE") else None,
            sms_gateway=_sms_from_env(env),
            keep_closed_days=_whole(env, "FINLINE_KEEP_CLOSED_DAYS"),
            min_age=_whole(env, "FINLINE_MIN_AGE") or 16,
            audit_key=env.get("FINLINE_AUDIT_KEY") or None,
            seal_key=env.get("FINLINE_SEAL_KEY") or None,
            metrics_key=env.get("FINLINE_METRICS_KEY") or None,
        )


def _model(path: str | None) -> dict | None:
    if not path:
        return None
    from .logit import load
    return load(path)


def _whole(env: Mapping[str, str], name: str) -> int | None:
    value = env.get(name)
    if not value:
        return None
    if not value.isascii() or not value.isdigit() or int(value) < 1:
        raise RuntimeError(f"{name} must be a whole number, 1 or more.")
    return int(value)


def _read(path: str | None) -> str | None:
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


def _public_url(url: str | None, demo: bool) -> str | None:
    if url and not demo and not url.startswith("https://"):
        raise RuntimeError("FINLINE_PUBLIC_URL must start with https:// outside demo mode.")
    return url.rstrip("/") if url else None


def _sms_from_env(env: Mapping[str, str]):
    if not env.get("FINLINE_SMS_URL"):
        return None
    if not env.get("FINLINE_SMS_KEY"):
        raise RuntimeError("Set FINLINE_SMS_KEY too: the key the operator's message gateway expects.")
    from .notify import HttpGateway
    return HttpGateway(env["FINLINE_SMS_URL"], env["FINLINE_SMS_KEY"])


def _esignet_from_env(env: Mapping[str, str]):
    from .esignet import ESignet, ESignetSettings
    settings = ESignetSettings.from_env(dict(env))
    return ESignet(settings) if settings else None


def _challenger2_from_env(env: Mapping[str, str]):
    if not env.get("FINLINE_CHALLENGER2"):
        return None
    from .boosted import BoostedChallenger
    return BoostedChallenger.from_file(env["FINLINE_CHALLENGER2"], env.get("FINLINE_CHALLENGER2_SHA256", ""))


def _identity_from_env(env: Mapping[str, str]):
    choice = env.get("FINLINE_IDENTITY", "mock")
    if choice == "mock":
        return None
    if choice == "fayda":
        from .fayda import FaydaPlatform, FaydaSettings
        return FaydaPlatform(FaydaSettings.from_env(env))
    raise RuntimeError("FINLINE_IDENTITY is 'mock' or 'fayda'.")
