"""HTTP interface.

Lenders call it with their own key (header X-Lender-Key). People act for themselves after a
Fayda check. Run it locally with:

    uvicorn finline.api:app --reload

In demo mode (the default when run this way without FINLINE_SECRET) it starts with made-up
lenders and people, and shows the one-time code on screen instead of sending it to a phone.
Settings for real use are listed in `finline/config.py`.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
from urllib.parse import parse_qs, urlencode, urlparse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import AwareDatetime, BaseModel, Field
from typing import Literal

from . import credentials as vc
from . import consent_record, deadlines, importer, jose, limits
from .calibration import Calibrations
from .cases import CaseTracker
from .config import ROLES, Settings
from .connectors import CsvLender, HttpLender, InMemoryLender, LenderConnector
from .esignet import CALLBACK_ERRORS, TOKEN_ERRORS, ESignet, ESignetError, SignIns
from .consent import MIN_AUDIT_KEEP_DAYS, ConsentStore
from .identity import IdentityProvider, KeyRing, MockFayda, valid_fin
from .models import Loan
from .onboarding import Onboarding
from .pilot import PilotLog
from .score import band_evidence, load_model
from .service import CheckResult, FinlineError, FinlineService
from .sessions import Sessions
from .identity_share import from_esignet
from .payments import InMemoryProvider
from .staff import Staff, StaffError
from .synth import DEMO_DETAILS, demo_payments, demo_people

# Made-up lender console accounts for the demo only (Bank B). Never used outside demo mode.
DEMO_STAFF = [("officer@bankb", "Hanna (made-up loan officer)", "officer", "demo-officer-pass"),
              ("manager@bankb", "Yonas (made-up branch manager)", "manager", "demo-manager-pass")]
_DEMO_HASHES: dict[str, str] = {}


def _demo_hash(password: str) -> str:
    """scrypt is slow on purpose; the made-up demo passwords are hashed once per process."""
    if password not in _DEMO_HASHES:
        from .staff import hash_password
        _DEMO_HASHES[password] = hash_password(password)
    return _DEMO_HASHES[password]

WEB = Path(__file__).resolve().parent.parent / "web"
SESSION_MINUTES = 10
FILE_STAYS_WITH_LENDER = ("In real use a lender's daily file stays with the lender: it runs `python -m finline.connector_server` "
                          "in its own building and is connected as a live lender. FINline keeps no copy of anyone's loan history.")
FRESH_SIGN_IN_MINUTES = 10   # after "Sign in with Fayda", a consent can be agreed without a second code for this long
DEMO_SIGN_INS_PER_HOUR = 30   # the demo screens sign in on every click; real use keeps the stricter limit
PAGE_POLICY = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
               "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
log = logging.getLogger("finline")


class ConsentRequest(BaseModel):
    fin: str
    purpose: str = Field(min_length=3, max_length=200)
    days: int = Field(default=7, ge=1, le=365)                        # application: at most 30; alerts: at most 365
    kind: str = Field(default="application", pattern="^(application|repeat|alerts)$")   # repeat: at most 183 days
    history_months: int = Field(default=36, ge=6, le=60)              # how far back the record may go
    max_checks: int | None = Field(default=None, ge=1, le=10)         # checks this consent allows (the service caps it)
    identity_fields: list[str] = Field(default_factory=list, max_length=5)   # details Fayda fills in, if the person agrees
    regular_payments: bool = False                                    # bills, rent, Equb, savings (payments.py), if the person agrees
    device_id: str | None = Field(default=None, max_length=200)   # optional; only a fingerprint is kept
    phone: str | None = Field(default=None, max_length=30)        # optional; only a fingerprint is kept


class ConfirmRequest(BaseModel):
    fin: str = Field(max_length=12)
    code: str = Field(pattern=r"^[0-9]{6}$")


class MyConfirmRequest(BaseModel):
    code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")   # not needed just after "Sign in with Fayda"


class DirectoryRequest(BaseModel):
    """A lender's customer list: the Fayda numbers it holds loans for, and any to take off."""
    fins: list[str] = Field(default_factory=list, max_length=50_000)
    remove: list[str] = Field(default_factory=list, max_length=50_000)


class DecisionRequest(BaseModel):
    approved: bool
    # The lender's own check at the National Bank's Credit Reference System, which every loan needs (CRB/02/2019
    # Art. 8.1): only whether the applicant has a record there. Never its contents, never shown to another lender,
    # never in the score. It measures the pilot's aim: loans for people with no bureau record.
    bureau: Literal["no_record", "has_record", "not_checked"] | None = None


class StaffLogin(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=8)   # two-step sign-in, when it is on


class PasswordChange(BaseModel):
    old: str = Field(min_length=1, max_length=200)
    new: str = Field(min_length=1, max_length=200)


class TwoStepCode(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class StaffAdd(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(pattern="^(officer|manager)$")
    password: str = Field(min_length=10, max_length=200)


class StaffActive(BaseModel):
    active: bool


class CheckRequest(BaseModel):
    fin: str
    consent_id: str
    sim_changed_days: int | None = Field(default=None, ge=0)      # from the telecom operator, where known
    amount_requested: float | None = Field(default=None, gt=0)    # sets the price tier and one warning
    term_months: int | None = Field(default=None, ge=1, le=120)   # for the suggested limit
    affordable_monthly_instalment: float | None = Field(default=None, ge=0)   # from POST /v1/cashflow, if used


class CashflowRequest(BaseModel):
    fin: str
    consent_id: str
    transactions: list[dict] = Field(max_length=10_000)


class CalibrationRequest(BaseModel):
    """Past loans as (score the lender saw, 1 if the borrower then defaulted else 0). No names or numbers."""
    outcomes: list[tuple[float, int]] = Field(min_length=1, max_length=500_000)
    model: str | None = None


class MyRecordRequest(BaseModel):
    language: str = Field(default="en", max_length=5)


class VerifyRequest(BaseModel):
    presentation: str = Field(max_length=20_000)
    fin: str | None = Field(default=None, max_length=12)   # the applicant's Fayda number, to confirm the record is theirs
    nonce: str | None = Field(default=None, max_length=200)
    audience: str | None = Field(default=None, max_length=200)


class ComplaintRequest(BaseModel):
    note: str = Field(min_length=3, max_length=1000)
    lender_id: str | None = Field(default=None, max_length=100)   # empty: a complaint about FINline itself
    language: str = Field(default="am", max_length=5)


class TicketRequest(BaseModel):
    ticket: str = Field(max_length=300)


class CredentialRequest(BaseModel):
    credential_configuration_id: str | None = None
    format: str | None = None
    proof: dict | None = None
    proofs: dict | None = None


class SharedPoint(BaseModel):
    device_id: str | None = None
    phone: str | None = None


class ForbearanceRequest(BaseModel):
    start: str
    end: str
    label: str = Field(min_length=3, max_length=120)
    lenders: list[str] = []   # a lender's manager: leave empty (= own loans). Service staff: empty = every lender


class PurgeRequest(BaseModel):
    older_than_days: int = Field(ge=MIN_AUDIT_KEEP_DAYS)


class FraudReport(BaseModel):
    fin: str
    reason: str = Field(min_length=3, max_length=300)


class OtpRequest(BaseModel):
    fin: str


class SessionRequest(BaseModel):
    fin: str = Field(max_length=12)
    txn_id: str = Field(max_length=64)
    code: str = Field(pattern=r"^[0-9]{6}$")


class DisputeRequest(BaseModel):
    lender_id: str
    loan_id: str
    message: str = Field(min_length=3, max_length=500)
    reason: str = "other"   # one of consent.DISPUTE_REASONS


class AlertRequest(BaseModel):
    on: bool


class ReviewRequest(BaseModel):
    note: str = Field(default="", max_length=500)
    language: str = Field(default="am", max_length=5)


class DisputeAnswer(BaseModel):
    outcome: str
    answer: str = Field(min_length=3, max_length=500)


class LockRequest(BaseModel):
    locked: bool


class UssdRequest(BaseModel):
    sessionId: str = Field(max_length=100)
    phoneNumber: str = Field(max_length=30)
    text: str = Field(default="", max_length=200)
    fin: str | None = None  # sent by the gateway on every request, after matching the phone to the Fayda record
    language: str | None = Field(default=None, max_length=5)   # the operator's own setting for the subscriber, if it sends one


class LanguageRequest(BaseModel):
    language: str = Field(max_length=5)


class CaseOpen(BaseModel):
    fin: str
    kind: str
    channel: str
    language: str = "am"
    note: str = Field(default="", max_length=500)


class CaseUpdate(BaseModel):
    channel: str
    note: str = Field(default="", max_length=500)
    outcome: str | None = None


class PartnerRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    kind: str = Field(default="other", max_length=40)   # bank, microfinance, sacco, digital_lender, leasing, other ("lender" = other)


class PartnerDocuments(BaseModel):
    documents: dict[str, str]


class PartnerFile(BaseModel):
    file_text: str = Field(max_length=2_000_000)
    profile: dict | None = None    # how to read a file in another layout (importer.py); suggested if not given


class FileCheck(BaseModel):
    """A lender's own file, read in the staff member's browser and sent only to be checked. Nothing is kept."""
    file_text: str = Field(max_length=5_000_000)
    profile: dict | None = None


class PartnerLive(BaseModel):
    url: str = Field(min_length=8, max_length=300)
    api_key: str = Field(min_length=1, max_length=300)   # the key FINline sends to the connection; kept sealed once it passes


class LimitRules(BaseModel):
    starter: float
    weak: float
    fair: float
    strong: float


class PilotItemNew(BaseModel):
    list: str = Field(pattern="^(requirements|go_no_go)$")
    area: str = Field(max_length=20)
    text: str = Field(min_length=3, max_length=400)
    owner: str | None = Field(default=None, max_length=120)


class PilotItemChange(BaseModel):
    status: str | None = Field(default=None, max_length=20)
    owner: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=400)
    sign_by: str | None = Field(default=None, max_length=120)   # signs the item off, after any change above


class IncidentNew(BaseModel):
    kind: str = Field(max_length=30)
    severity: str = Field(max_length=10)
    summary: str = Field(min_length=3, max_length=1000)
    people_affected: int | None = Field(default=None, ge=0)
    lenders_affected: list[str] = Field(default_factory=list, max_length=50)


class IncidentChange(BaseModel):
    note: str | None = Field(default=None, max_length=1000)
    reported_to: str | None = Field(default=None, max_length=200)
    close_outcome: str | None = Field(default=None, max_length=1000)


class PilotSettingsBody(BaseModel):
    sprint: int | None = Field(default=None, ge=1, le=6)
    max_people_per_lender: int | None = Field(default=None, ge=1)
    max_checks_30_days: int | None = Field(default=None, ge=1)
    repeat_on: bool = True
    alerts_on: bool = True


class Cutoffs(BaseModel):
    approve_from: float | None = Field(default=None, ge=0, le=100)
    review_from: float | None = Field(default=None, ge=0, le=100)


class PastLoans(BaseModel):
    """A lender's past loans, in its own file layout, to test the score on. Read in memory; nothing is kept."""
    file_text: str = Field(max_length=20_000_000)
    profile: dict | None = None
    groups_text: str | None = Field(default=None, max_length=5_000_000)   # "fin,group" lines: a lawful label, for fairness
    bad_days: int = Field(default=30, ge=1, le=365)
    calibrate: bool = False      # also set this lender's default rates from the result


class StudySession(BaseModel):
    participant: str = Field(min_length=1, max_length=20)
    role: str = Field(max_length=10)
    channel: str = Field(max_length=12)
    language: str = Field(default="am", max_length=5)
    tasks: dict[str, str] = Field(default_factory=dict)
    seconds: int | None = Field(default=None, ge=0, le=36000)
    answers: list[str] = Field(default_factory=list, max_length=5)
    can_explain: bool | None = None
    notes: str = Field(default="", max_length=1000)


class WebhookSet(BaseModel):
    url: str = Field(min_length=8, max_length=300)
    events: list[str] | None = None        # all of them if not given


class PlatformNew(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class PlatformGrant(BaseModel):
    role: str = Field(default="officer", pattern="^(officer|manager)$")


class SwitchOn(BaseModel):
    licence_checked: bool        # a person at FINline checked the licence or registration with its issuer
    note: str = Field(default="", max_length=300)


class Reason(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class PartnerQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class ApplicationRequest(BaseModel):
    fin: str
    has_bureau_record: bool


class ApplicationUpdate(BaseModel):
    consent_started: bool | None = None
    consent_completed: bool | None = None
    usable_score: bool | None = None
    decided_at: AwareDatetime | None = None   # a real date and time with its zone, or the pilot measures break
    approved: bool | None = None
    first_instalment_on_time: bool | None = None


def scope_text(consent, lang: str, where: str) -> str:
    """What a consent covers, in the person's language: how far back, how many checks, which Fayda details.
    where="message" for the text message asking for consent, "me" for the person's own page."""
    from .i18n import t
    if consent is None:
        return ""
    if consent.kind == "alerts":
        parts = [t("me.scope_alerts", lang, months=consent.history_months)]
    elif consent.kind == "repeat":
        parts = [t("message.consent_scope", lang, months=consent.history_months, checks=consent.max_checks),
                 t("message.consent_repeat", lang)] if where == "message" else [
                 t("me.scope_repeat", lang, months=consent.history_months)]
    elif where == "message":
        parts = [t("message.consent_scope", lang, months=consent.history_months, checks=consent.max_checks)]
    else:
        parts = [t("me.scope", lang, months=consent.history_months, checks=consent.max_checks)]
    if "regular_payments" in consent.extra_data:
        parts.append(t("message.consent_payments" if where == "message" else "me.scope_payments", lang))
    if consent.identity_fields:
        fields = ", ".join(t(f"field.{f}", lang) for f in consent.identity_fields)
        parts.append(t("message.consent_identity" if where == "message" else "me.scope_identity", lang, fields=fields))
    return " ".join(parts)


def _check_json(c: CheckResult, model) -> dict:
    r = c.result
    return {
        "usable": r.usable,
        "score": r.score,
        "band": r.band,
        "reasons": [{"code": x.code, "points": x.points, "text": x.text} for x in r.reasons],
        "note": r.note,
        "model": r.model,
        "signals": [{"code": x.code, "level": x.level, "text": x.text} for x in c.signals],
        "left_out": c.left_out,
        "loans_open_elsewhere": r.facts.get("loans_open_now", 0),
        "largest_loan_repaid": r.facts.get("largest_loan_repaid", 0.0),
        "group_loans_repaid": r.facts.get("group_loans_repaid", 0),
        "guarantees_open": r.facts.get("guarantees_open", 0),
        "lenders_asked": c.lenders_asked,
        "lenders_answered": c.lenders_answered,
        "lenders_not_reached": list(c.lenders_failed),
        "lenders_not_asked_no_list": list(c.not_asked),
        "thin_file": c.thin_file,
        "thin_file_note": ("The record is too short for the main score, so a model that scores from one payment answered. "
                           "Treat it with more care.") if c.thin_file else None,
        "data_as_of": c.oldest_data_as_of.isoformat() if c.oldest_data_as_of else "live",
        "band_evidence": band_evidence(model, r.band),
        "advice_only": "This score advises. The lender's own staff and rules make the decision.",
    }


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def create_app(*, demo: bool = True, db_path: str = ":memory:", secret: "str | dict[int, str] | None" = None,
               lender_keys: dict[str, str] | None = None, model: str = "v1",
               challenger: str | None = "v2", lenders: list[LenderConnector] | None = None,
               ussd_key: str | None = None, identity: IdentityProvider | None = None,
               explore_share: float = 0.0, explore_lenders: tuple[str, ...] = (),
               challenger2=None, esignet: ESignet | None = None, issuer_pem: str | None = None,
               public_url: str | None = None, holidays: str | None = None,
               max_checks_30_days: int | None = None, max_people_per_lender: int | None = None,
               thin_file: bool = True, alert_consents: bool | None = None,
               cashflow_model: dict | None = None, ring_model: dict | None = None,
               test_area: bool | None = None, key_lookup=None, inner: bool = False, fayda_fee: float | None = None, sms_gateway=None,
               require_two_step: bool | None = None, keep_closed_days: int | None = None, min_age: int = 16,
               audit_key: str | None = None, seal_key: str | None = None, audit_keep_days: int | None = None,
               metrics_key: str | None = None, webhook_transport=None, webhook_background: bool = True, hosted_demo: bool | None = None) -> FastAPI:
    """lender_keys maps each caller's secret key to "lender-id" or "lender-id:role". Keys are held
    only as hashes. lenders are the connectors that answer requests (see config.load_lenders).
    ussd_key is the key the telecom operator's menu gateway must send."""
    if not secret:
        if not demo:
            raise RuntimeError("Set FINLINE_SECRET to a long private value before running outside demo mode.")
        secret = secrets.token_hex(32)
    if not demo and any(isinstance(c, CsvLender) for c in lenders or []):
        raise RuntimeError(FILE_STAYS_WITH_LENDER)
    keyring = KeyRing(secret)
    # The audit chain's key and the sealing key can each come from their own place (a vault), apart from the secret.
    store = ConsentStore(db_path, chain_key=audit_key.encode() if audit_key else keyring.audit_key())
    seal_secret = seal_key or keyring.secret
    # FaydaPlatform once FaydaVerse issues partner credentials. In the demo the stand-in also holds made-up
    # details for the five made-up people, to fill a lender's form (identity_share.py).
    identity = identity or MockFayda(details_by_fin=DEMO_DETAILS if demo else None)
    peek = getattr(identity, "peek_code", None)   # only the stand-in can show a code on screen
    service = FinlineService(store, identity, keyring, model=load_model(model),
                              challenger=load_model(challenger) if challenger else None, challenger2=challenger2)
    if seal_key:
        from .identity_share import IdentityShares
        service.shares = IdentityShares(store.db, seal_key)
    if not thin_file:
        service.thin_file_model = None
    service.MAX_CHECKS_PER_LENDER_30_DAYS, service.MAX_PEOPLE_PER_LENDER = max_checks_30_days, max_people_per_lender
    # Alert consents: on in the demo so lenders and judges can see them; off for real people until a lawyer
    # confirms the consent wording and the 12-month period (FINLINE_ALERT_CONSENTS=1 turns them on).
    service.ALERT_CONSENTS = demo if alert_consents is None else alert_consents
    if cashflow_model is not None:               # a cash-flow scorecard fitted on real outcomes
        from .cashflow_score import FittedCashflow
        service.cashflow_model = FittedCashflow(cashflow_model)
    service.network.ring_model = ring_model      # a ring model fitted on lenders' fraud reports
    # Machine-drafted languages: shown in the demo only. A real borrower sees text a native speaker approved.
    from . import i18n
    if not inner:   # process-wide settings belong to the real app, never to the test area mounted inside it
        i18n.show_drafts(demo)
        deadlines.configure(holidays or "")
    pilot = PilotLog(store.db, salt=keyring.secret, explore_share=explore_share, explore_lenders=explore_lenders)
    sessions = Sessions(store.db, keyring, SESSION_MINUTES)
    staff = Staff(store.db, seal_secret)   # lender console accounts (staff.py)
    # Outside the demo, a manager signed in to the console must turn on two-step sign-in before using manager pages.
    two_step_for_managers = (not demo) if require_two_step is None else require_two_step
    tickets = Sessions(store.db, keyring, 2, table="login_tickets")           # the hop back from Fayda's sign-in page
    offers = Sessions(store.db, keyring, 10, table="credential_offers")       # a wallet's one-use code
    vc_tokens = Sessions(store.db, keyring, 5, table="credential_tokens")     # a wallet's short access token
    sign_ins = SignIns(store.db)
    issuer_url = (public_url or "http://127.0.0.1:8000").rstrip("/")
    records = vc.Records(store.db, vc.issuer_key(keyring.secret, issuer_pem), issuer_url)
    calibrations = Calibrations(store.db)
    keys: dict[str, str] = {_hash_key(k): v for k, v in (lender_keys or {}).items()}
    bad_roles = {v.partition(":")[2] for v in keys.values()} - set(ROLES) - {""}
    if bad_roles:
        raise ValueError(f"Unknown role in lender keys: {sorted(bad_roles)}. Use one of: {', '.join(ROLES)}.")
    gateway = _hash_key(ussd_key) if ussd_key else None
    cases = CaseTracker(store.db)
    onboarding = Onboarding(store.db, secret=seal_secret)
    lender_limits = limits.LenderLimits(store.db)     # each lender's own starter amount and step-ups
    from . import operations, retention
    audit_keep_days_setting = audit_keep_days   # the timer job's FINLINE_AUDIT_KEEP_DAYS, told to people
    workspace, incidents = operations.PilotWorkspace(store.db), operations.Incidents(store.db)
    pilot_settings = operations.PilotSettings(store.db)
    study = operations.Study(store.db)
    from .invoices import Invoices
    invoices = Invoices(store.db)
    from .integrations import EVENTS as WEBHOOK_EVENTS, Integrations
    if hosted_demo is None:   # a demo on a public server: made-up data, but no calls to private addresses
        hosted_demo = os.environ.get("FINLINE_HOSTED_DEMO") == "1"
    local_ok = demo and not hosted_demo
    integrations = Integrations(store.db, seal_secret, allow_local=local_ok, transport=webhook_transport)
    store.listeners.append(integrations.on_audit)
    from concurrent.futures import ThreadPoolExecutor
    webhook_sender = ThreadPoolExecutor(max_workers=1, thread_name_prefix="finline-webhooks")
    from .notify import Notifier, RecordingGateway
    notifier = Notifier(store.db, sms_gateway or (RecordingGateway() if demo else None))
    # The phone menu keeps one thing per gateway session: how many of its keys chose the language, so the rest of
    # the session (the gateway sends every key pressed so far) is read from the right place. No personal data.
    store.db.execute("CREATE TABLE IF NOT EXISTS menu_sessions (session_id TEXT PRIMARY KEY, skip INTEGER NOT NULL, at TEXT NOT NULL)")
    store.db.commit()
    for connector in lenders or []:
        service.register_lender(connector)

    if demo:
        log.warning("DEMO MODE: made-up people, and one-time codes are returned in API answers. "
                    "Never use demo mode with real people.")
        service.MAX_SIGN_INS_PER_PERSON_PER_HOUR = DEMO_SIGN_INS_PER_HOUR
        people = demo_people(date.today())
        service.register_lender(InMemoryLender(
            "lender-a", "Digital Lender A", {fin: p["loans"] for fin, p in people.items()}))
        service.register_lender(InMemoryLender("lender-b", "Bank B"))
        for username, name, role, password in DEMO_STAFF:   # made-up console accounts for Bank B
            if not store.db.execute("SELECT 1 FROM staff WHERE username = ?", (username,)).fetchone():
                staff.add("lender-b", username, name, role, password, pw_hash=_demo_hash(password))
        for provider_id, made_up in demo_payments(date.today()).items():   # wider data: made-up payment providers
            service.register_provider(InMemoryProvider(provider_id, made_up["name"], made_up["accounts"]))
        keys.update({_hash_key("demo-key-a"): "lender-a", _hash_key("demo-key-b"): "lender-b",
                     _hash_key("demo-key-ops"): "service:operator"})
    else:
        if isinstance(identity, MockFayda):
            log.warning("The Fayda check is still the stand-in (MockFayda). Nobody can approve a request "
                        "until identity.FaydaPlatform is connected (FINLINE_IDENTITY=fayda).")
        if not keyring.in_vault:
            log.warning("The fingerprint key is held by this service. Move it to a vault (FINLINE_VAULT_ADDR) "
                        "before real people's data: a stolen key and database would reveal Fayda numbers.")
        if not service.lenders:
            log.warning("No lenders are connected. Set FINLINE_LENDERS to a lenders file.")
        if gateway is None:
            log.warning("The phone menu is off. Set FINLINE_USSD_KEY to switch it on.")
        if not public_url:
            log.warning("FINLINE_PUBLIC_URL is not set: signed records name http://127.0.0.1:8000 as their issuer.")
        if not issuer_pem:
            log.warning("Signed records use a key derived from the secret. Set FINLINE_ISSUER_KEY to an Ed25519 key.")

    # Members FINline staff switched on (onboarding.switch_on) answer through their checked connection. Every server
    # process reads them from the database and catches up when one is switched on or off.
    built_in = set(service.lenders) | set(service.providers)
    synced: dict = {"version": None, "ids": set(), "pids": set()}

    def sync_members() -> None:
        from .payments import HttpProvider
        version = onboarding.members_version()
        if version == synced["version"]:
            return
        live = {m["lender_id"]: m for m in onboarding.members(with_keys=True) if not m["switched_off_at"]}
        lending = {k: m for k, m in live.items() if m["kind"] != "payment_provider"}
        paying = {k: m for k, m in live.items() if m["kind"] == "payment_provider"}
        lenders = {k: v for k, v in service.lenders.items() if k not in synced["ids"] or k in lending}
        providers = {k: v for k, v in service.providers.items() if k not in synced["pids"] or k in paying}
        for lender_id, m in lending.items():
            if lender_id not in built_in:
                lenders[lender_id] = HttpLender(lender_id, m["name"], m["base_url"], m["connection_key"])
        for provider_id, m in paying.items():   # payment providers answer under consents that include them; never ask
            if provider_id not in built_in:
                providers[provider_id] = HttpProvider(provider_id, m["name"], m["base_url"], m["connection_key"])
        service.lenders, service.providers = lenders, providers   # one assignment each: a running check is not disturbed
        synced["version"], synced["ids"], synced["pids"] = version, set(lending) - built_in, set(paying) - built_in

    sync_members()

    # Pilot settings for the sprint (operations.PilotSettings) override the server's own caps; alerts can only be
    # switched off by a sprint, never on past what the server allows.
    base = {"people": service.MAX_PEOPLE_PER_LENDER, "checks": service.MAX_CHECKS_PER_LENDER_30_DAYS, "alerts": service.ALERT_CONSENTS}
    applied: dict = {"at": "unset"}

    def apply_settings() -> None:
        current = pilot_settings.get()
        if current["updated_at"] == applied["at"]:
            return
        service.MAX_PEOPLE_PER_LENDER = current["max_people_per_lender"] or base["people"]
        service.MAX_CHECKS_PER_LENDER_30_DAYS = current["max_checks_30_days"] or base["checks"]
        service.REPEAT_CONSENTS = current["repeat_on"]
        service.ALERT_CONSENTS = base["alerts"] and current["alerts_on"]
        applied["at"] = current["updated_at"]

    apply_settings()

    app = FastAPI(title="FINline", version="0.23.0")
    from fastapi.middleware.gzip import GZipMiddleware
    app.add_middleware(GZipMiddleware, minimum_size=1000)   # pages shrink about four times: matters on slow phone data
    app.state.service, app.state.pilot, app.state.identity, app.state.demo = service, pilot, identity, demo
    app.state.cases, app.state.onboarding, app.state.sessions = cases, onboarding, sessions
    app.state.staff = staff
    app.state.integrations = integrations
    app.state.records, app.state.calibrations, app.state.sign_ins = records, calibrations, sign_ins
    if demo and hosted_demo:
        app.add_middleware(HostedDemoGuard)

    @app.middleware("http")
    async def send_webhooks(request: Request, call_next):
        response = await call_next(request)
        if webhook_background and integrations.pending:   # sent after the answer, never slowing the request
            integrations.pending = False
            webhook_sender.submit(integrations.deliver_due)
        return response

    @app.middleware("http")
    async def members_up_to_date(request: Request, call_next):
        if request.url.path.startswith(("/v1/", "/ussd")):
            sync_members()
            apply_settings()
        return await call_next(request)

    @app.middleware("http")
    async def safety_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        path = request.url.path
        if path.startswith(("/v1/", "/ussd", "/demo/")):
            response.headers.setdefault("Cache-Control", "no-store")   # answers carry personal data
        if path in ("/", "/lender", "/me", "/connect", "/operator"):
            response.headers.setdefault("Content-Security-Policy", PAGE_POLICY)
        return response

    def fail(exc: FinlineError) -> HTTPException:
        status = {"no_consent": 403, "consent_inactive": 403, "not_a_member": 403, "locked": 403,
                  "not_allowed": 403, "bad_code": 401, "too_many": 429, "already_decided": 409,
                  "identity_failed": 503, "not_locked": 409, "consent_used_up": 403, "pilot_full": 403,
                  "alerts_off": 403, "not_a_customer": 403, "wrong_consent": 403, "no_details": 404,
                  "details_gone": 410, "repeat_off": 403}.get(exc.code, 400)
        return HTTPException(status, {"code": exc.code, "message": exc.message})

    def _who(x_lender_key: str) -> tuple[str, str]:
        hashed = _hash_key(x_lender_key)
        entry = keys.get(hashed) or (onboarding.key_owner(hashed) if x_lender_key else None) \
            or (key_lookup(x_lender_key) if key_lookup and x_lender_key else None)   # the test area: partners' test keys
        if entry is None:
            raise HTTPException(401, {"code": "bad_key", "message": "Unknown lender key."})
        lender_id, _, role = entry.partition(":")
        return lender_id, role or "manager"

    def console_staff(authorization: str = Header(default="")) -> dict | None:
        """The staff member signed in to the lender console, if the call carries their session."""
        return staff.who(authorization[7:]) if authorization.startswith("Bearer ") else None

    def _who_any(x_lender_key: str, authorization: str, on_behalf: str = "", request: Request | None = None) -> tuple[str, str]:
        """A lender's system sends its key; a person at the lender sends their console session; a platform sends its
        own key and X-On-Behalf-Of, and acts as that lender if the lender let it in (integrations.py)."""
        if x_lender_key:
            platform = integrations.platform_of_key(_hash_key(x_lender_key))
            if platform:
                if not on_behalf:
                    raise HTTPException(400, {"code": "on_behalf", "message": "A platform names the lender it acts for: X-On-Behalf-Of."})
                role = integrations.link_role(platform, on_behalf)
                sync_members()
                if on_behalf not in service.lenders and on_behalf not in service.providers:
                    role = None   # a lender FINline switched off: no platform acts for it either
                if role is None:
                    raise HTTPException(403, {"code": "not_granted", "message": "This lender has not let this platform act for it."})
                if request is not None:
                    request.state.platform = platform
                return on_behalf, role
            return _who(x_lender_key)
        member = console_staff(authorization)
        if member is None:
            raise HTTPException(401, {"code": "bad_key", "message": "Sign in to the console, or send a lender key."})
        if member["must_change"]:
            raise HTTPException(403, {"code": "change_password", "message": "Choose your own password first."})
        return member["lender_id"], member["role"]

    def not_by_platform(request: Request) -> None:
        if getattr(request.state, "platform", None):
            raise HTTPException(403, {"code": "lender_only", "message": "Only the lender itself can do this, not a platform acting for it."})

    def caller(request: Request, x_lender_key: str = Header(default=""), authorization: str = Header(default=""),
               x_on_behalf_of: str = Header(default="")) -> tuple[str, str]:
        return _who_any(x_lender_key, authorization, x_on_behalf_of, request)

    def lender(request: Request, x_lender_key: str = Header(default=""), authorization: str = Header(default=""),
               x_on_behalf_of: str = Header(default="")) -> str:
        return _who_any(x_lender_key, authorization, x_on_behalf_of, request)[0]

    def manager(request: Request, x_lender_key: str = Header(default=""), authorization: str = Header(default=""),
                x_on_behalf_of: str = Header(default="")) -> str:
        """Officers run checks. Only managers see money, quality reports and declare forbearance."""
        lender_id, role = _who_any(x_lender_key, authorization, x_on_behalf_of, request)
        if role != "manager":
            raise HTTPException(403, {"code": "role", "message": "This needs a manager's key."})
        if not x_lender_key and two_step_for_managers and not (console_staff(authorization) or {}).get("two_step"):
            raise HTTPException(403, {"code": "need_two_step", "message": "Turn on two-step sign-in first (Account > Security)."})
        return lender_id

    def operator(x_lender_key: str = Header(default="")) -> str:
        """The service's own staff: every case queue, retries, and audit trail upkeep."""
        lender_id, role = _who(x_lender_key)
        if role != "operator":
            raise HTTPException(403, {"code": "role", "message": "This needs a service operator's key."})
        return lender_id

    def shown(consent_id: str, fin_key: str, lender_id: str, channel: str) -> None:
        """The consent funnel: the first time a request is shown on each channel (operations.funnel)."""
        if store.db.execute("SELECT 1 FROM audit WHERE consent_id = ? AND event = 'consent_shown' AND detail = ?",
                            (consent_id, json.dumps({"channel": channel}))).fetchone() is None:
            store.log("consent_shown", fin_key=fin_key, lender_id=lender_id, consent_id=consent_id, detail={"channel": channel})

    def person(authorization: str = Header(default="")) -> str:
        return person_session(authorization)["fin"]

    def person_session(authorization: str = Header(default="")) -> dict:
        found = sessions.info(authorization.removeprefix("Bearer ").strip())
        if found is None:
            raise HTTPException(401, {"code": "no_session", "message": "Prove who you are with a Fayda check first."})
        return found

    def case_scope(who: tuple[str, str]) -> str | None:
        """A lender works only its own cases. The service's staff (None) work every queue."""
        lender_id, role = who
        return None if role == "operator" else lender_id

    # ---- general -------------------------------------------------------------------
    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "demo": demo, "lenders": len(service.lenders),
                "audit_intact": store.verify_audit_chain(quick=True),
                "identity": "stand-in" if isinstance(identity, MockFayda) else "fayda",
                "fingerprint_key": "vault" if service.keyring.in_vault else "held by this service",
                "model": service.model.name, "challenger": service.challenger.name if service.challenger else None,
                "second_challenger": service.challenger2.name if service.challenger2 else None,
                "fayda_sign_in": esignet is not None, "signed_records": True, "database": store.db.kind,
                "alert_consents": service.ALERT_CONSENTS, "cashflow_model": service.cashflow_model.name,
                "ring_model": (service.network.ring_model or {}).get("name")}

    @app.get("/")
    def home():
        return FileResponse(WEB / "index.html")

    # The shared look of every screen: one stylesheet, the score gauge, the mark. Only these names.
    assets = {"finline.css": "text/css", "finline.js": "text/javascript", "mark.svg": "image/svg+xml"}

    @app.get("/assets/{name}")
    def asset(name: str):
        if name not in assets:
            raise HTTPException(404, {"code": "not_found", "message": "No such file."})
        return FileResponse(WEB / "assets" / name, media_type=assets[name], headers={"Cache-Control": "no-cache"})

    @app.get("/lender")
    def lender_screen():
        return FileResponse(WEB / "lender.html")

    @app.get("/me")
    def person_screen():
        return FileResponse(WEB / "me.html")

    @app.get("/app")
    def borrower_app():
        """The borrower app: phone first, the way a person would use FINline inside EthioShare or telebirr."""
        if not (WEB / "app.html").exists():
            raise HTTPException(404, {"code": "no_page", "message": "The app is not built yet."})
        return FileResponse(WEB / "app.html")

    @app.get("/v1/labels")
    def page_labels(page: str = "me", language: str = "en") -> dict:
        """Every label a page shows, in one language. Lines not yet written fall back to English."""
        from .i18n import labels
        if page == "console":   # the lender console swaps each exact English phrase for this language's
            from .i18n import TEXT, t
            return {"phrases": {TEXT[k]["en"]: t(k, language) for k in TEXT if k.startswith("console.")} if language != "en" else {}}
        if page not in ("me", "app"):
            raise HTTPException(404, {"code": "no_page", "message": "No labels for that page."})
        if page == "app":   # the borrower app (/app) uses the person's-page labels and its own
            return {**labels("me", language), **labels("app", language)}
        return labels(page, language)

    @app.get("/v1/languages")
    def languages() -> dict:
        from .i18n import LANGUAGES, SHOW_DRAFTS, drafts_waiting, missing
        return {"languages": LANGUAGES, "still_to_translate": {k: len(v) for k, v in missing().items()},
                "machine_drafts_waiting_review": drafts_waiting(), "machine_drafts_shown": SHOW_DRAFTS}

    @app.post("/v1/admin/retry")
    def retry(staff: str = Depends(operator)) -> list[dict]:
        return service.retry_missed()

    @app.post("/v1/admin/audit/purge")
    def purge_audit(body: PurgeRequest, staff: str = Depends(operator)) -> dict:
        removed = store.purge(body.older_than_days)
        return {"removed": removed, "audit_intact": store.verify_audit_chain()}

    @app.get("/demo/people")
    def demo_list() -> list[dict]:
        if not demo:
            raise HTTPException(404)
        return [{"fin": fin, "label": p["label"]} for fin, p in demo_people(date.today()).items()]

    # ---- lender actions ------------------------------------------------------------
    def age_of(fin: str) -> int | None:
        """The person's age from Fayda's date of birth, where the identity check can give it (the stand-in can; the
        real Fayda gives it only through its own sign-in page). None when not known."""
        get = getattr(identity, "details", None)
        if get is None or not valid_fin(fin):
            return None
        try:
            born = date.fromisoformat(str(get(fin, ("birthdate",)).get("birthdate", ""))[:10])
        except (ValueError, TypeError, AttributeError):
            return None
        today = date.today()
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    @app.post("/v1/consents")
    def request_consent(body: ConsentRequest, lender_id: str = Depends(lender)) -> dict:
        age = age_of(body.fin)
        if age is not None and age < min_age:   # Proclamation 1321/2024 Art. 11(3)-(4): no profiling of a minor
            store.log("consent_refused_minor", lender_id=lender_id)
            raise HTTPException(403, {"code": "minor", "message": f"FINline does not look at the record of anyone under {min_age}."})
        try:
            c = service.request_consent(body.fin, lender_id, body.purpose, body.days,
                                        device_id=body.device_id, phone=body.phone, kind=body.kind,
                                        history_months=body.history_months, max_checks=body.max_checks,
                                        identity_fields=tuple(body.identity_fields),
                                        extra_data=("regular_payments",) if body.regular_payments else ())
        except FinlineError as exc:
            raise fail(exc)
        pilot.follow(c.fin_key, lender_id, consent_started=True)
        from .i18n import t
        lang = store.language(c.fin_key) or "am"
        notified = notifier.text(body.fin, c.fin_key, "request", lang,
                                 t("sms.request", lang, lender=service.lenders[lender_id].name, purpose=c.purpose))
        out = {"consent_id": c.id, "status": c.status, "expires_at": c.expires_at.isoformat(),
               "lender": service.lenders[lender_id].name, "purpose": c.purpose, "history_months": c.history_months,
               "max_checks": c.max_checks, "identity_fields": list(c.identity_fields),
               "regular_payments": "regular_payments" in c.extra_data,
               "consent_record": f"/v1/consents/{c.id}/record", "text_message": notified["status"]}
        message = {lang: " ".join([t("message.consent", lang, lender=out["lender"], purpose=c.purpose, days=body.days,
                                     code="{code}"), scope_text(c, lang, "message")]) for lang in ("en", "am")}
        if demo and peek:
            out["demo_code"] = peek(c.txn_id)  # in real use this goes to the person's phone only
            out["demo_message"] = {lang: text.replace("{code}", out["demo_code"]) for lang, text in message.items()}
        return out

    @app.post("/v1/checks")
    def run_check(request: Request, body: CheckRequest, lender_id: str = Depends(lender), x_staff_id: str = Header(default=""),
                  member: dict | None = Depends(console_staff)) -> dict:
        platform = getattr(request.state, "platform", None)   # a platform acting for this lender is named in the audit trail
        who = (member or {}).get("staff_id") or ((f"platform:{platform}" + (f"/{x_staff_id[:40]}" if x_staff_id else "")) if platform
                                                 else x_staff_id) or None
        try:
            c = service.check(body.fin, lender_id, body.consent_id, sim_changed_days=body.sim_changed_days,
                              amount_requested=body.amount_requested, staff=who)
        except FinlineError as exc:
            raise fail(exc)
        used_model = service.thin_file_model if c.thin_file else service.model
        out = _check_json(c, used_model)
        consent = service.store.get(body.consent_id)
        out["regular_payments"] = c.payments   # beside the score, never in it (payments.py)
        out["consent"] = {"consent_id": consent.id, "history_months": consent.history_months,
                          "history_from": consent_record.window_start(date.today(), consent.history_months).isoformat(),
                          "checks_used": service.checks_used(consent), "max_checks": consent.max_checks,
                          "record": f"/v1/consents/{consent.id}/record"}
        months = body.term_months
        out["default_rate"] = calibrations.default_rate(lender_id, used_model, out["score"], out["band"])
        out["suggested_limit"] = lender_limits.suggest_for(lender_id, out["usable"], out["band"], out["largest_loan_repaid"],
                                                affordable_instalment=body.affordable_monthly_instalment, months=months)
        out["your_policy"] = lender_limits.policy(lender_id, out["usable"], out["score"])
        pilot.follow(service._key(body.fin), lender_id, consent_completed=True, usable_score=bool(out["usable"]))
        out["learning_approval"] = None
        if out["band"] == "weak" and pilot.pick_for_learning(service._key(body.fin), lender_id, body.consent_id):
            out["learning_approval"] = ("Picked at random for 'approve anyway for learning', as your pilot agreement "
                                        "allows. The score is unchanged and the decision is still yours. If you approve, "
                                        "record the outcome so the score can learn from people it advised against.")
        return out

    @app.post("/v1/consents/{consent_id}/decision")
    def record_decision(consent_id: str, body: DecisionRequest, lender_id: str = Depends(lender)) -> dict:
        """Tell the service what you decided. If you refused, send the person the notice that comes back."""
        from .i18n import refusal_notice, sms_parts
        try:
            d = service.record_decision(consent_id, lender_id, body.approved, bureau=body.bureau)
        except FinlineError as exc:
            raise fail(exc)
        consent = store.get(consent_id)
        if consent is not None:
            pilot.follow(consent.fin_key, lender_id, approved=d["approved"], decided_at=datetime.now(timezone.utc).isoformat())
        out = {"consent_id": consent_id, "approved": d["approved"], "notice": None}
        if not d["approved"]:
            name = service.lenders[lender_id].name
            out["notice"] = {lang: refusal_notice(name, d["lowered_by"], lang) for lang in ("en", "am")}
            out["text_messages_needed"] = {lang: sms_parts(text) for lang, text in out["notice"].items()}
            consent = store.get(consent_id)
            theirs = (store.language(consent.fin_key) if consent else None) or "am"
            text = refusal_notice(name, d["lowered_by"], theirs)
            out["notice_for_the_person"] = {"language": theirs, "text": text, "text_messages_needed": sms_parts(text)}
            out["deliver"] = ("Send this notice to the person by text message in their language. "
                              "The person also sees it when they open their own record.")
            if consent:
                notifier.post(consent.fin_key, "refused", lender=name, codes=d["lowered_by"])
        return out

    @app.get("/v1/lender/billing/{month}")
    def billing_statement(month: str, lender_id: str = Depends(manager)) -> dict:
        """A lender's monthly statement: what it owes for its checks, and what it earned by answering."""
        from .billing import statement, terms
        if not (len(month) == 7 and month[4] == "-" and month[:4].isdigit() and month[5:].isdigit() and 1 <= int(month[5:]) <= 12):
            raise HTTPException(400, {"code": "bad_month", "message": "Give the month as YYYY-MM."})
        full = statement(store, month, fayda_fee)
        mine = full["lenders"].get(lender_id, {"checks_made": 0, "fees_owed": 0.0, "checks_answered": 0, "asked": 0,
                                               "answered_in_time": 0, "answer_rate": None, "earns_share": True,
                                               "earned": 0.0, "withheld": 0.0, "net_to_pay": 0.0, "fayda_checks": 0,
                                               "fayda_fees": None})
        return {"month": month, "lender_id": lender_id, "currency": full["currency"], **mine, "terms": terms(),
                "fayda_fee_per_check": fayda_fee, "fayda_fee_note": full["fayda_fee_note"],
                "invoice": next(iter(invoices.list(month=month, lender_id=lender_id)), None)}

    @app.get("/v1/lender/invoices")
    def lender_invoices(lender_id: str = Depends(manager)) -> list[dict]:
        return invoices.list(lender_id=lender_id)

    @app.get("/v1/admin/invoices")
    def admin_invoices(month: str | None = None, staff_id: str = Depends(operator)) -> dict:
        from .billing import statement as full_statement
        out = {"invoices": invoices.list(month=month)}
        if month:
            out["statement"] = full_statement(store, month, fayda_fee)
            names = service.lender_names(set(out["statement"]["lenders"]))
            for k, v in out["statement"]["lenders"].items():
                v["name"] = names.get(k, k)
        return out

    @app.post("/v1/admin/invoices/{month}/issue")
    def admin_issue(month: str, staff_id: str = Depends(operator)) -> list[dict]:
        out = _ops(invoices.issue, store, month, fayda_fee=fayda_fee, allow_open_month=demo)
        store.log("invoices_issued", detail={"month": month, "count": len(out)})
        return out

    @app.post("/v1/admin/invoices/{number}/paid")
    def admin_paid(number: str, body: Reason, staff_id: str = Depends(operator)) -> dict:
        out = _ops(invoices.paid, number, body.reason)
        store.log("invoice_paid", lender_id=out["lender_id"], detail={"number": number})
        return out

    @app.get("/v1/lender/inclusion")
    def lender_inclusion(lender_id: str = Depends(lender), days: int = 90) -> dict:
        """Of this lender's decisions, how many were for people with no record at the National Bank's bureau."""
        return service.inclusion(lender_id, max(1, min(days, 366)))

    @app.get("/v1/lender/limits")
    def get_limits(lender_id: str = Depends(lender)) -> dict:
        """The numbers behind this lender's suggested first limits."""
        return lender_limits.get(lender_id)

    @app.put("/v1/lender/limits")
    def put_limits(body: LimitRules, lender_id: str = Depends(manager), member: dict | None = Depends(console_staff)) -> dict:
        try:
            out = lender_limits.set(lender_id, body.starter, body.weak, body.fair, body.strong, by=(member or {}).get("staff_id"))
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_limits", "message": str(exc)})
        store.log("limits_set", lender_id=lender_id, detail={k: out[k] for k in ("starter", "weak", "fair", "strong")})
        return out

    @app.get("/v1/admin/quality")
    def quality(lender_id: str = Depends(manager)) -> dict:
        from .monitor import lender_answers, lender_quality, staff_review
        return {"lenders": lender_quality(store), "answers": lender_answers(store),
                "staff_to_review": [x for x in staff_review(store) if x["lender_id"] == lender_id]}

    @app.post("/v1/admin/forbearance")
    def declare_forbearance(body: ForbearanceRequest, who: tuple[str, str] = Depends(caller)) -> dict:
        """A lender's manager declares a period for its own loans. Only the service's staff may
        declare one for every lender (a national event), because it changes everyone's scores."""
        from .policy import Forbearance
        lender_id, role = who
        if role not in ("manager", "operator"):
            raise HTTPException(403, {"code": "role", "message": "This needs a manager's key."})
        staff = role == "operator"
        covers = tuple(body.lenders) if (staff or body.lenders) else (lender_id,)
        try:
            f = Forbearance(date.fromisoformat(body.start), date.fromisoformat(body.end), body.label, covers)
        except ValueError:
            raise HTTPException(400, {"code": "bad_dates", "message": "Dates must look like 2026-05-31."})
        try:
            periods = service.declare_forbearance(f, lender_id, service_staff=staff)
        except FinlineError as exc:
            raise fail(exc)
        return {"periods": periods, "applies_to": list(covers) or "every lender"}

    @app.post("/v1/lender/shared-points")
    def shared_point(body: SharedPoint, lender_id: str = Depends(manager)) -> dict:
        service.network.register_shared_point(lender_id, device_id=body.device_id, phone=body.phone)
        return {"registered": True}

    @app.get("/connect")
    def connect_screen():
        return FileResponse(WEB / "connect.html")

    @app.post("/v1/lender/directory")
    def publish_directory(body: DirectoryRequest, lender_id: str = Depends(manager)) -> dict:
        """The lender's customer list. Only listed people are ever asked about at this lender, so no
        lender learns the Fayda number of someone who is not its customer. Numbers become
        fingerprints on arrival and are not kept."""
        return service.publish_directory(lender_id, body.fins, body.remove)

    @app.post("/v1/lender/fraud-reports")
    def fraud_report(body: FraudReport, lender_id: str = Depends(lender)) -> dict:
        try:
            service.report_fraud(body.fin, lender_id, body.reason)
        except FinlineError as exc:
            raise fail(exc)
        return {"reported": True}

    @app.get("/v1/lender/disputes")
    def lender_disputes(lender_id: str = Depends(lender)) -> list[dict]:
        return store.disputes_for_lender(lender_id)

    @app.post("/v1/lender/disputes/{dispute_id}/answer")
    def lender_answer(dispute_id: str, body: DisputeAnswer, lender_id: str = Depends(lender)) -> dict:
        try:
            store.answer_dispute(dispute_id, lender_id, body.outcome, body.answer)
            row = store.db.execute("SELECT fin_key FROM disputes WHERE id = ?", (dispute_id,)).fetchone()
            notifier.post(row["fin_key"], "dispute_corrected" if body.outcome == "corrected" else "dispute_upheld",
                          lender=service.lenders[lender_id].name if lender_id in service.lenders else lender_id,
                          answer=body.answer.strip())
        except KeyError:
            raise HTTPException(404, {"code": "no_dispute", "message": "No such dispute for this lender."})
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_outcome", "message": str(exc)})
        return {"dispute_id": dispute_id, "status": body.outcome}

    @app.get("/v1/lender/corrections")
    def lender_corrections(lender_id: str = Depends(lender)) -> list[dict]:
        """Records this lender used in a check that another lender has since corrected after a dispute
        (Personal Data Protection Proclamation 1321/2024, Art. 27(2)): correct your own copy, and look again
        at any decision that rested on it."""
        out = store.corrections_for_lender(lender_id)
        for x in out:
            x["corrected_by_name"] = getattr(service.lenders.get(x["corrected_by"]), "name", x["corrected_by"])
        return out

    @app.post("/v1/lender/corrections/{notice_id}/seen")
    def lender_correction_seen(notice_id: str, lender_id: str = Depends(lender)) -> dict:
        try:
            store.correction_seen(notice_id, lender_id)
        except KeyError:
            raise HTTPException(404, {"code": "no_notice", "message": "No such notice for this lender, or already marked."})
        return {"notice_id": notice_id, "seen": True}

    _stats_cache: dict = {}

    def cached(name: str, compute):
        """Model statistics read 60 to 90 days of checks: recompute at most once a minute."""
        now_s = datetime.now(timezone.utc).timestamp()
        hit = _stats_cache.get(name)
        if hit and now_s - hit[0] < 60:
            return hit[1]
        value = compute()
        _stats_cache[name] = (now_s, value)
        return value

    @app.get("/v1/models/drift")
    def model_drift(lender_id: str = Depends(manager)) -> dict:
        """Are recent scores spread differently from the scores of the 30 days before? (PSI)"""
        return cached("drift", _drift)

    def _drift() -> dict:
        import json as _json
        from .monitor import drift_status, psi
        now = datetime.now(timezone.utc)
        cut, start = (now - timedelta(days=30)).isoformat(), (now - timedelta(days=60)).isoformat()
        old, new = [], []
        for r in store.db.execute("SELECT ts, detail FROM audit WHERE event = 'check' AND ts >= ?", (start,)):
            sc = _json.loads(r["detail"]).get("score")
            if sc is not None:
                (new if r["ts"] >= cut else old).append(sc)
        if len(old) < 50 or len(new) < 50:
            return {"status": "not enough checks yet", "earlier": len(old), "recent": len(new), "psi": None}
        value = psi(old, new)
        return {"status": drift_status(value), "earlier": len(old), "recent": len(new), "psi": round(value, 4)}

    @app.get("/v1/models/odds")
    def model_odds(lender_id: str = Depends(lender)) -> dict:
        """For each band: how many people in 100 did not repay their next loan when the model was tested."""
        def table(m):
            return {b: band_evidence(m, b) for b in ("strong", "fair", "weak")} if m is not None else None
        return {"shown_model": service.model.name, "shown": table(service.model),
                "challenger_model": service.challenger.name if service.challenger else None,
                "challenger": table(service.challenger)}

    @app.get("/v1/models/comparison")
    def model_comparison(lender_id: str = Depends(manager)) -> dict:
        """How the model lenders see and the challenger scored the same people in the last 90 days
        (bands only, no identities)."""
        return cached("comparison", _comparison)

    def _comparison() -> dict:
        import json as _json
        since = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
        rows = store.db.execute("SELECT detail FROM audit WHERE event = 'check' AND ts >= ?", (since,)).fetchall()
        table: dict[str, int] = {}
        table2: dict[str, int] = {}
        for r in rows:
            d = _json.loads(r["detail"])
            for slot, counts in (("challenger", table), ("challenger2", table2)):
                if slot in d and "error" not in d[slot]:
                    key = f"{d.get('band') or 'none'} / {d[slot].get('band') or 'none'}"
                    counts[key] = counts.get(key, 0) + 1
        return {"shown_model": service.model.name,
                "challenger": service.challenger.name if service.challenger else None,
                "checks": len(rows), "days": 90, "shown_band / challenger_band": table,
                "second_challenger": service.challenger2.name if service.challenger2 else None,
                "shown_band / second_challenger_band": table2}

    # ---- the person's actions --------------------------------------------------------
    @app.post("/v1/consents/{consent_id}/confirm")
    def confirm(consent_id: str, body: ConfirmRequest) -> dict:
        """Demo only. In real use a lender's system must never be able to submit the person's code:
        "read me your code" is how phone fraudsters work. The person approves on the phone menu
        (/ussd) or on their own signed-in page (/v1/me/consents/{id}/confirm)."""
        if not demo:
            raise HTTPException(403, {"code": "person_only", "message": "The person approves on their own phone menu "
                                      "or their own signed-in page. A lender's system cannot send the code."})
        try:
            c = service.confirm_consent(consent_id, body.fin, body.code)
        except FinlineError as exc:
            raise fail(exc)
        return {"consent_id": c.id, "status": c.status, "expires_at": c.expires_at.isoformat()}

    @app.post("/v1/me/otp")
    def me_otp(body: OtpRequest) -> dict:
        try:
            txn_id = service.request_sign_in(body.fin)
        except FinlineError as exc:
            raise fail(exc)
        out = {"txn_id": txn_id}
        if demo and peek:
            out["demo_code"] = peek(txn_id)
        return out

    @app.post("/v1/me/session")
    def me_session(body: SessionRequest) -> dict:
        try:
            ok = service.verify_sign_in(body.fin, body.txn_id, body.code)
        except FinlineError as exc:
            raise fail(exc)
        if not ok:
            raise HTTPException(401, {"code": "bad_code", "message": "The code did not match."})
        return {"token": sessions.start(body.fin), "minutes": SESSION_MINUTES}

    @app.delete("/v1/me/session")
    def me_sign_out(authorization: str = Header(default="")) -> dict:
        sessions.end(authorization.removeprefix("Bearer ").strip())
        return {"signed_out": True}

    @app.get("/v1/me/record")
    def me_record(fin: str = Depends(person), language: str = "en") -> dict:
        from .i18n import reason_phrase, show_when, t
        result, loans, history = service.my_record(fin)
        decisions = [{"when": h["when"], "shown": show_when(h["when"], language), "lender_id": h["lender_id"],
                      "consent_id": h["consent_id"],
                      "approved": h["detail"].get("approved"),
                      "lowered_by": [reason_phrase(c, language) for c in h["detail"].get("lowered_by", [])]}
                     for h in history if h["event"] == "decision"]
        looked = [{"when": h["when"], "shown": show_when(h["when"], language), "event": h["event"], "lender_id": h["lender_id"],
                   "detail": ({"fields": h["detail"].get("fields")} if h["event"] == "identity_given"   # field names, never values
                              else {"purpose": h["detail"].get("purpose")})}   # not the silent model's score or staff ids
                  for h in history if h["event"] in ("check", "check_refused", "record_verified", "cashflow_viewed", "alert_checked",
                                                     "identity_given")]
        return {
            "usable": result.usable, "score": result.score, "band": result.band,
            "band_label": t(f"band.{result.band}", language) if result.band else None,
            "note": "" if result.usable else t("me.no_history", language),
            "reasons": [{"code": x.code, "points": x.points, "text": x.text_in(language),
                         "plain": reason_phrase(x.code, language, x.points)} for x in result.reasons],
            "loans": [{**l.to_dict(), "opened_shown": show_when(l.opened.isoformat(), language)} for l in loans],
            "decisions": decisions,
            "model": result.model,
            "how_to_improve": service.tips(result, language),
            "locked": service.is_locked(fin),
            "language": service.language_of(fin),
            "unlocks_at": service.unlock_pending(fin),
            "unlocks_at_shown": show_when(service.unlock_pending(fin), language),
            "fraud_alert_until": service.fraud_alert(fin),
            "fraud_alert_until_shown": show_when(service.fraud_alert(fin), language),
            "who_has_looked": looked,
            "consents": [h for h in history if h["event"].startswith("consent_")],
            # Display names for every lender id above, so a screen can say "Digital Lender A", not "lender-a"
            "lender_names": service.lender_names({l.lender_id for l in loans} | {h["lender_id"] for h in looked}
                                                 | {d["lender_id"] for d in decisions}),
        }

    @app.get("/v1/me/report")
    def me_report(fin: str = Depends(person), language: str = "en") -> dict:
        """The person's own credit report: everything a lender could see, who looked, every consent, dispute and
        complaint, and their rights. The right of access the National Bank's draft 2026-2030 strategy names for a
        credit bureau (action 14). Fetched live from the lenders; FINline keeps no copy of the loans in it."""
        from .i18n import show_when, t
        made = datetime.now(timezone.utc)
        record = me_record(fin, language)
        today = date.today()
        loans = []
        for d in record["loans"]:
            l = Loan.from_dict(d)
            due = [i for i in l.instalments if i.is_due(today)]
            loans.append({"lender_id": l.lender_id, "loan_id": l.loan_id, "role": l.role, "status": l.status,
                          "group_id": l.group_id, "principal": l.principal, "balance": l.balance,
                          "opened": d["opened"], "opened_shown": d["opened_shown"],
                          "open_now": l.is_open(today), "repaid_in_full": l.repaid_in_full(today),
                          "instalments": len(l.instalments), "due_so_far": len(due),
                          "paid_on_time": sum(1 for i in due if i.paid is not None and i.on_time(today)),
                          "paid_late": sum(1 for i in due if i.paid is not None and not i.on_time(today)),
                          "unpaid_overdue": sum(1 for i in due if i.paid is None or i.paid > today),
                          "longest_delay_days": l.worst_delay(today), "overdue_days_now": l.currently_overdue_days(today)})
        disputes = store.disputes_for_person(service._keys(fin))
        for x in disputes:
            x["shown"], x["answer_due_shown"] = show_when(x["ts"], language), show_when(x["answer_due"], language)
        names = dict(record["lender_names"])
        names.update(service.lender_names({x["lender_id"] for x in disputes}))
        out = {
            "report": "finline-person-report/1",
            "made_at": made.isoformat(), "made_at_shown": show_when(made.isoformat(), language),
            "title": t("app.report_title", language),
            "fetched": t("app.report_fetched", language, when=show_when(made.isoformat(), language) or ""),
            "not_a_credential": t("app.report_not_credential", language),
            "score": {k: record[k] for k in ("usable", "score", "band", "band_label", "note", "reasons", "model")},
            "loans": loans,
            "loans_open_now": sum(1 for l in loans if l["open_now"] and l["role"] == "borrower"),
            "who_has_looked": record["who_has_looked"], "decisions": record["decisions"],
            "consents": me_consents(fin, language),
            "disputes": disputes,
            "complaints": cases.for_person(service._key(fin)),
            "protections": {k: record[k] for k in ("locked", "unlocks_at", "unlocks_at_shown", "fraud_alert_until",
                                                   "fraud_alert_until_shown")},
            "rights": [t(f"app.right_{k}", language) for k in ("see", "dispute", "withdraw", "lock", "review", "complain")],
            "kept": [t(x["key"], language, days=x.get("days")) for x in retention.periods(keep_closed_days, audit_keep_days_setting)],
            "lender_names": names,
        }
        for c in out["consents"]:
            c.pop("demo_code", None)
        out["digest"] = hashlib.sha256(json.dumps(out, sort_keys=True, default=str).encode()).hexdigest()
        store.log("report_viewed", fin_key=service._key(fin))
        return out

    @app.post("/v1/me/erase")
    def me_erase(fin: str = Depends(person), language: str = "en") -> dict:
        """Delete what FINline can delete about the person at once; say what stays and why (Proclamation Art. 28)."""
        from .i18n import t
        out = retention.erase(store.db, service._keys(fin))
        service.network.invalidate()
        store.log("erasure_requested", detail={"deleted": out["deleted"], "kept": out["kept"]})
        return {"deleted": out["deleted"], "kept": [t(k, language) for k in out["kept"]]}

    @app.get("/v1/me/inbox")
    def me_inbox(fin: str = Depends(person), language: str = "en") -> list[dict]:
        """Messages for the person: disputes and cases answered, refusals. Kept under their fingerprint only."""
        return notifier.inbox(service._keys(fin), language)

    @app.post("/v1/me/inbox/read")
    def me_inbox_read(fin: str = Depends(person)) -> dict:
        return {"marked": notifier.mark_read(service._keys(fin))}

    @app.get("/demo/messages")
    def demo_messages() -> list[dict]:
        """Demo only: the text messages an operator would have sent (the number masked)."""
        if not demo or not isinstance(notifier.gateway, RecordingGateway):
            raise HTTPException(404)
        return list(notifier.gateway.sent)

    @app.get("/v1/me/summary")
    def me_summary(fin: str = Depends(person), language: str = "en") -> dict:
        """A short summary of the person's own record, for an app they use (such as EthioShare) to
        show it and for an assistant (such as Tibeb) to explain it. It holds no Fayda number, no
        lender names, no loan numbers, no amounts and no dates."""
        from .i18n import reason_phrase
        result, _, history = service.my_record(fin)
        since = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
        recent = [h for h in history if h["when"] >= since]
        return {
            "usable": result.usable, "score": result.score, "band": result.band,
            "reasons": [{"code": x.code, "points": x.points, "plain": reason_phrase(x.code, language, x.points)}
                        for x in result.reasons],
            "tips": service.tips(result, language),
            "locked": service.is_locked(fin),
            "lendersLooked90Days": len({h["lender_id"] for h in recent if h["event"] == "check"}),
            "refusals90Days": sum(1 for h in recent if h["event"] == "decision" and h["detail"].get("approved") is False),
        }

    @app.post("/v1/me/disputes")
    def me_dispute(body: DisputeRequest, fin: str = Depends(person)) -> dict:
        try:
            return {"dispute_id": service.dispute(fin, body.lender_id, body.loan_id, body.message, body.reason),
                    "fraud_alert_until": service.fraud_alert(fin)}
        except FinlineError as exc:
            raise fail(exc)

    @app.post("/v1/me/consents/{consent_id}/withdraw")
    def me_withdraw(consent_id: str, fin: str = Depends(person)) -> dict:
        try:
            service.withdraw_consent(consent_id, fin)
        except FinlineError as exc:
            raise fail(exc)
        return {"consent_id": consent_id, "status": "revoked"}

    @app.post("/v1/me/consents/{consent_id}/confirm")
    def me_confirm(consent_id: str, body: MyConfirmRequest, who: dict = Depends(person_session)) -> dict:
        """The person, signed in on their own page or app, agrees to a lender's request with the Fayda code.
        Within FRESH_SIGN_IN_MINUTES of "Sign in with Fayda" no second code is needed: that sign-in was a Fayda check."""
        fin = who["fin"]
        fresh = (who["method"] == "fayda_sign_in" and who["started_at"] and
                 datetime.fromisoformat(who["started_at"]) > datetime.now(timezone.utc) - timedelta(minutes=FRESH_SIGN_IN_MINUTES))
        if body.code is None and not fresh:
            raise HTTPException(401, {"code": "code_needed", "message": "Type the code Fayda sent you, or sign in with Fayda again."})
        via_fayda = body.code is None and fresh
        details = service.shares.claim(service._key(fin)) if via_fayda else None   # what Fayda's page released
        try:
            c = service.confirm_consent(consent_id, fin, body.code, fayda_sign_in=via_fayda, details=details)
        except FinlineError as exc:
            raise fail(exc)
        return {"consent_id": c.id, "status": c.status, "expires_at": c.expires_at.isoformat()}

    @app.get("/v1/me/consents")
    def me_consents(fin: str = Depends(person), language: str = "en") -> list[dict]:
        """Every lender allowed to see the record, for what and until when, with a withdraw for each."""
        from .i18n import show_when
        out = []
        for c in service.my_consents(fin):
            consent = service.store.get(c["consent_id"])
            row = {**c, "until_shown": show_when(c["expires_at"], language), "scope_shown": scope_text(consent, language, "me")}
            if c["status"] == "pending":
                shown(consent.id, consent.fin_key, consent.lender_id, "app")
            # The pilot notice: a person asked during the pilot, in the FINline group, is told so.
            row["pilot"] = bool(pilot_settings.get()["sprint"]) and pilot.db.execute(
                "SELECT 1 FROM applications WHERE fin_key = ? AND lender_id = ? AND arm = 'finline' LIMIT 1",
                (consent.fin_key, consent.lender_id)).fetchone() is not None
            if demo and peek and c["status"] == "pending":   # demo only: in real use the code arrives by text message
                row["demo_code"] = peek(consent.txn_id)
            out.append(row)
        return out

    # ---- the consent as a standard, signed record (consent_record.py, docs/CONSENT.md) ---------------
    def consent_record_json(consent) -> dict:
        record = consent_record.build(consent, lender_name=getattr(service.lenders.get(consent.lender_id), "name",
                                                                    consent.lender_id),
                                      issuer_url=issuer_url, given=service.consent_given(consent))
        return {"record": record, "signed": consent_record.sign(record, records.key, records.kid),
                "status": consent_record.status(consent), "checks_used": service.checks_used(consent),
                "check_key_at": f"{issuer_url}/.well-known/jwt-vc-issuer"}

    # ---- the lender console: staff accounts (staff.py) -----------------------------------------------
    def staff_fail(exc: StaffError) -> HTTPException:
        status = {"bad_login": 401, "locked": 429, "taken": 409, "no_staff": 404, "last_manager": 409, "need_code": 401,
                  "bad_code": 401}.get(exc.code, 400)
        return HTTPException(status, {"code": exc.code, "message": exc.message})

    @app.post("/v1/console/login")
    def console_login(body: StaffLogin) -> dict:
        try:
            got = staff.login(body.username, body.password, body.code)
        except StaffError as exc:
            raise staff_fail(exc)
        store.log("staff_signed_in", lender_id=got["lender_id"], detail={"staff": got["staff_id"]})
        return {**got, "lender": getattr(service.lenders.get(got["lender_id"]), "name", got["lender_id"])}

    def signed_in(authorization: str) -> dict:
        member = console_staff(authorization)
        if member is None:
            raise HTTPException(401, {"code": "no_session", "message": "Sign in to the console."})
        return member

    @app.post("/v1/console/password")
    def console_password(body: PasswordChange, authorization: str = Header(default="")) -> dict:
        member = signed_in(authorization)
        try:
            staff.change_password(member["staff_id"], body.old, body.new, keep_token=authorization[7:])
        except StaffError as exc:
            raise staff_fail(exc)
        store.log("staff_password_changed", lender_id=member["lender_id"], detail={"staff": member["staff_id"]})
        return {"changed": True}

    @app.post("/v1/console/two-step/start")
    def two_step_start(authorization: str = Header(default="")) -> dict:
        member = signed_in(authorization)
        try:
            return staff.start_two_step(member["staff_id"])
        except StaffError as exc:
            raise staff_fail(exc)

    @app.post("/v1/console/two-step/confirm")
    def two_step_confirm(body: TwoStepCode, authorization: str = Header(default="")) -> dict:
        member = signed_in(authorization)
        try:
            staff.confirm_two_step(member["staff_id"], body.code)
        except StaffError as exc:
            raise staff_fail(exc)
        store.log("staff_two_step_on", lender_id=member["lender_id"], detail={"staff": member["staff_id"]})
        return {"two_step": True}

    @app.post("/v1/console/team/{staff_id}/reset")
    def console_reset(staff_id: str, lender_id: str = Depends(manager), member: dict | None = Depends(console_staff),
                      _: None = Depends(not_by_platform)) -> dict:
        try:
            temporary = staff.reset_password(lender_id, staff_id)
        except StaffError as exc:
            raise staff_fail(exc)
        store.log("staff_password_reset", lender_id=lender_id, detail={"staff": staff_id, "by": (member or {}).get("staff_id")})
        return {"staff_id": staff_id, "one_time_password": temporary,
                "note": "Give it to them in person. They choose their own password when they next sign in."}

    @app.post("/v1/console/logout")
    def console_logout(authorization: str = Header(default="")) -> dict:
        if authorization.startswith("Bearer "):
            staff.logout(authorization[7:])
        return {"signed_out": True}

    @app.get("/v1/console/me")
    def console_me(member: dict | None = Depends(console_staff)) -> dict:
        if member is None:
            raise HTTPException(401, {"code": "no_session", "message": "Sign in to the console."})
        return {**member, "lender": getattr(service.lenders.get(member["lender_id"]), "name", member["lender_id"])}

    @app.get("/v1/console/team")
    def console_team(lender_id: str = Depends(manager)) -> list[dict]:
        return staff.team(lender_id)

    @app.post("/v1/console/team")
    def console_add(body: StaffAdd, lender_id: str = Depends(manager), member: dict | None = Depends(console_staff),
                    _: None = Depends(not_by_platform)) -> dict:
        try:
            staff_id = staff.add(lender_id, body.username, body.name, body.role, body.password)
        except StaffError as exc:
            raise staff_fail(exc)
        store.log("staff_added", lender_id=lender_id, detail={"staff": staff_id, "role": body.role,
                                                               "by": (member or {}).get("staff_id")})
        return {"staff_id": staff_id}

    @app.post("/v1/console/team/{staff_id}/active")
    def console_active(staff_id: str, body: StaffActive, lender_id: str = Depends(manager),
                       member: dict | None = Depends(console_staff), _: None = Depends(not_by_platform)) -> dict:
        try:
            staff.set_active(lender_id, staff_id, body.active)
        except StaffError as exc:
            raise staff_fail(exc)
        store.log("staff_active" if body.active else "staff_switched_off", lender_id=lender_id,
                  detail={"staff": staff_id, "by": (member or {}).get("staff_id")})
        return {"staff_id": staff_id, "active": body.active}

    @app.get("/v1/lender/requests")
    def lender_requests(lender_id: str = Depends(lender), limit: int = 50) -> list[dict]:
        """This lender's recent consent requests and where each stands. No Fayda numbers: FINline never keeps
        them, so to run a check the lender's staff type the applicant's number again from the application."""
        rows = store.db.execute("SELECT id FROM consents WHERE lender_id = ? ORDER BY created_at DESC LIMIT ?",
                                (lender_id, max(1, min(limit, 200)))).fetchall()
        out = []
        for r in rows:
            c = store.get(r["id"])
            decided = store.db.execute("SELECT detail FROM audit WHERE event = 'decision' AND consent_id = ? "
                                       "ORDER BY seq DESC LIMIT 1", (c.id,)).fetchone()
            out.append({"consent_id": c.id, "purpose": c.purpose, "kind": c.kind, "status": consent_record.status(c),
                        "requested_at": c.created_at.isoformat(), "valid_until": c.expires_at.isoformat(),
                        "checks_used": service.checks_used(c), "max_checks": c.max_checks,
                        "decision": (json.loads(decided["detail"]).get("approved") if decided else None),
                        "identity_fields": list(c.identity_fields), "regular_payments": "regular_payments" in c.extra_data})
        return out

    @app.post("/v1/console/file-check")
    def console_file_check(body: FileCheck, lender_id: str = Depends(lender)) -> dict:
        """How FINline reads this lender's loan file: the columns, the first rows (Fayda numbers masked, dates in both
        calendars), every problem with its line, and the profile to save. Nothing is stored or logged: in real use
        the file stays with the lender, whose connector reads it with the same profile (connector_server.py)."""
        try:
            reading = importer.read(body.file_text, body.profile)
        except ValueError as exc:   # a profile that cannot be used
            raise HTTPException(400, {"code": "bad_profile", "message": str(exc)})
        return importer.report(reading, preview=8, limit=500)

    @app.get("/demo/console-accounts")
    def demo_console_accounts() -> list[dict]:
        if not demo:
            raise HTTPException(404)
        return [{"username": u, "password": pw, "role": role, "lender": "Bank B"} for u, _, role, pw in DEMO_STAFF]

    @app.get("/console")
    def console_page():
        return FileResponse(WEB / "console.html")

    @app.get("/v1/consents/{consent_id}/identity")
    def lender_identity(consent_id: str, lender_id: str = Depends(lender)) -> dict:
        """Fill the application form from Fayda: the details the person agreed to give this lender, verified by
        Fayda, given once. FINline deletes its sealed copy as it hands them over (identity_share.py)."""
        try:
            out = service.identity_for(consent_id, lender_id)
        except FinlineError as exc:
            raise fail(exc)
        note = "Verified by Fayda and given once: FINline no longer holds them."
        return {**out, "note": note + (" Demo mode: these details are made up." if demo else "")}

    @app.get("/v1/consents/{consent_id}/record")
    def lender_consent_record(consent_id: str, lender_id: str = Depends(lender)) -> dict:
        """The consent this lender holds, as a signed record it can keep with the loan file."""
        consent = service.store.get(consent_id)
        if consent is None or consent.lender_id != lender_id:
            raise HTTPException(404, {"code": "no_consent", "message": "This lender holds no such consent."})
        return consent_record_json(consent)

    @app.get("/v1/me/consents/{consent_id}/record")
    def my_consent_record(consent_id: str, fin: str = Depends(person)) -> dict:
        consent = service.store.get(consent_id)
        if consent is None or consent.fin_key not in service._keys(fin):
            raise HTTPException(404, {"code": "no_consent", "message": "No such consent for this person."})
        return consent_record_json(consent)

    @app.post("/v1/consent-records/verify")
    def verify_consent_record(body: dict) -> dict:
        """Anyone holding a signed consent record can check it: FINline's signature, and whether the consent
        is still active now (a signed record never proves that by itself: the person may have withdrawn)."""
        token = str(body.get("signed", ""))[:20000]
        try:
            record = consent_record.verify(token, records.jwk)
        except Exception:   # noqa: BLE001 - any failure is the same answer: not a FINline consent record
            return {"valid": False, "problems": ["The signature does not check out, or this is not a FINline consent record."]}
        consent = service.store.get(record["id"])
        return {"valid": True, "record": record, "status_now": consent_record.status(consent) if consent else "unknown"}

    @app.get("/v1/me/holders")
    def me_holders(fin: str = Depends(person)) -> dict:
        return service.holders(fin)

    @app.post("/v1/me/decisions/{consent_id}/review")
    def me_ask_review(consent_id: str, body: ReviewRequest, fin: str = Depends(person)) -> dict:
        """Ask for a person at the lender to look at a refusal again. It becomes a case in that lender's queue."""
        keys = service._keys(fin)
        refused = [h for h in store.history_for(keys) if h["event"] == "decision" and h["consent_id"] == consent_id
                   and h["detail"].get("approved") is False]
        if not refused:
            raise HTTPException(404, {"code": "no_refusal", "message": "No refusal of yours under that consent."})
        lender_id = refused[-1]["lender_id"]
        language = body.language if body.language in ("am", "om", "ti", "so", "en") else "am"
        case = cases.open(keys[0], "human_review", "app", language, body.note or "Human review asked for", opened_by=lender_id)
        store.log("human_review_requested", fin_key=keys[0], lender_id=lender_id, consent_id=consent_id,
                  detail={"case_id": case["id"]})
        return {"case_id": case["id"], "next_step": case["next_step"], "contacts": case["contacts"]}

    @app.post("/v1/me/fraud-alert")
    def me_fraud_alert(body: AlertRequest, fin: str = Depends(person)) -> dict:
        """Lighter than a lock: lenders can still ask, but every check tells them to confirm it is really you."""
        return {"fraud_alert_until": service.set_fraud_alert(fin, body.on)}

    @app.post("/v1/me/language")
    def me_language(body: LanguageRequest, fin: str = Depends(person)) -> dict:
        """The person's language, kept for the phone menu, their page and the notices lenders send them."""
        try:
            service.set_language(fin, body.language)
        except FinlineError as exc:
            raise fail(exc)
        return {"language": body.language}

    @app.post("/v1/me/lock")
    def me_lock(body: LockRequest, fin: str = Depends(person), language: str = "en") -> dict:
        """Locking is immediate. Unlocking takes effect 24 hours later; locking again cancels it."""
        from .i18n import show_when
        at = service.lock(fin, body.locked)
        return {"locked": service.is_locked(fin), "unlocks_at": at, "unlocks_at_shown": show_when(at, language)}

    # ---- basic phones: approve by menu code, no internet needed ------------------------
    @app.post("/ussd")
    def ussd(body: UssdRequest, x_gateway_key: str = Header(default="")) -> dict:
        """Follows the request shape used by African USSD gateways. Replies start with CON (menu
        continues) or END (session over).

        Only the telecom operator's gateway may call this: it must send X-Gateway-Key, and on
        every request the Fayda number it matched to the caller's phone. Outside demo mode the
        menu stays off until FINLINE_USSD_KEY is set. Of the session only its id is kept, for an hour, with
        the number of keys that chose the language."""
        from .i18n import fit_screen, screen_limit, show_date, show_when, t
        if gateway is None and not demo:
            raise HTTPException(503, {"code": "menu_off", "message": "The phone menu is not connected to a telecom operator."})
        if gateway is not None and not hmac.compare_digest(_hash_key(x_gateway_key), gateway):
            raise HTTPException(401, {"code": "bad_gateway_key", "message": "Unknown gateway key."})
        from .i18n import LANGUAGE_MENU, language_from_menu
        fin = body.fin
        if not fin:
            return {"reply": "END " + t("menu.no_match", body.language or "en")}
        name = lambda lender_id: getattr(service.lenders.get(lender_id), "name", lender_id)
        try:
            key = service._key(fin)
        except FinlineError:
            return {"reply": "END " + t("menu.no_match", body.language or "en")}
        sid = body.sessionId
        row = store.db.execute("SELECT skip FROM menu_sessions WHERE session_id = ?", (sid,)).fetchone()
        skip = row["skip"] if row else 0           # keys this session already used to choose the language
        steps = [x for x in body.text.split("*") if x != ""][skip:]
        # The language: the person's own stored choice, else the operator's setting, else ask once, as telebirr does.
        lang = service.language_of(fin) or (body.language if body.language in ("en", "am", "om", "ti", "so") else None)
        if lang is None:
            if not steps or language_from_menu(steps[0]) is None:
                return {"reply": "CON " + LANGUAGE_MENU}
            lang = language_from_menu(steps[0])
            service.set_language(fin, lang)
            steps = steps[1:]
            now = datetime.now(timezone.utc)
            store.db.execute("DELETE FROM menu_sessions WHERE at < ?", ((now - timedelta(hours=1)).isoformat(),))
            store.db.execute("INSERT INTO menu_sessions (session_id, skip, at) VALUES (?, ?, ?) "
                             "ON CONFLICT (session_id) DO UPDATE SET skip = excluded.skip, at = excluded.at", (sid, skip + 1, now.isoformat()))
            store.db.commit()
        if steps and steps[0] == "7":            # change language at any time
            if len(steps) == 1 or language_from_menu(steps[1]) is None:
                return {"reply": "CON " + LANGUAGE_MENU}
            lang = language_from_menu(steps[1])
            service.set_language(fin, lang)
            return {"reply": "END " + t("menu.language_saved", lang)}
        pending = store.pending_for(key)
        if not steps:
            if not pending:
                return {"reply": "CON " + t("menu.title", lang) + "\n" + t("menu.no_request", lang) + "\n"
                        + t("menu.consents_option", lang) + "\n" + t("menu.language_option", lang)}
            c = pending[0]
            shown(c.id, c.fin_key, c.lender_id, "menu")
            if c.kind == "alerts":
                months = max(1, round((c.expires_at - c.created_at).days / 30))
                return {"reply": "CON " + fit_screen("menu.ask_alerts", lang, lender=name(c.lender_id), months=months)}
            if c.kind == "repeat":
                months = max(1, round((c.expires_at - c.created_at).days / 30))
                return {"reply": "CON " + fit_screen("menu.ask_repeat", lang, lender=name(c.lender_id), months=months)}
            return {"reply": "CON " + fit_screen("menu.ask", lang, lender=name(c.lender_id), purpose=c.purpose)}
        choice = steps[0]
        if choice == "9":
            service.lock(fin, True)
            return {"reply": "END " + t("menu.locked", lang)}
        if choice == "8":
            service.set_fraud_alert(fin, True)
            return {"reply": "END " + t("menu.alert_set", lang)}
        if choice == "0":   # unlocking needs a fresh Fayda code, and lifts the lock only 24 hours later
            if not service.is_locked(fin):
                return {"reply": "END " + t("menu.not_locked", lang)}
            if service.unlock_pending(fin):
                return {"reply": "END " + t("menu.unlock_wait", lang, when=show_when(service.unlock_pending(fin), lang))}
            try:
                if len(steps) == 1:
                    service.request_unlock_code(fin)
                    return {"reply": "CON " + t("menu.enter_code", lang)}
                at = service.unlock_with_code(fin, steps[1])
            except FinlineError as exc:
                key = {"identity_failed": "menu.try_later", "too_many": "menu.too_many"}.get(exc.code, "menu.bad_code")
                return {"reply": "END " + t(key, lang)}
            return {"reply": "END " + t("menu.unlock_wait", lang, when=show_when(at, lang))}
        if choice == "6":   # withdraw a consent: no code needed, since it only takes access away
            active = [x for x in service.my_consents(fin) if x["status"] == "active"][:5]
            if not active:
                return {"reply": "END " + t("menu.no_consents", lang)}
            if len(steps) == 1:
                head = t("menu.withdraw_pick", lang)
                names = [x["lender"] for x in active]
                keep = max(len(n) for n in names)
                screen = lambda: "\n".join([head] + [f"{i}. {n if len(n) <= keep else n[:keep].rstrip() + '...'}"
                                                     for i, n in enumerate(names, 1)])
                while len(screen()) > screen_limit(screen()) and keep > 4:
                    keep -= 1
                return {"reply": "CON " + screen()}
            if not (steps[1].isdigit() and 1 <= int(steps[1]) <= len(active)):
                return {"reply": "END " + t("menu.bad_choice", lang)}
            picked = active[int(steps[1]) - 1]
            if len(steps) == 2:
                return {"reply": "CON " + fit_screen("menu.withdraw_confirm", lang, shorten=("lender",), lender=picked["lender"])}
            if steps[2] != "1":
                return {"reply": "END " + t("menu.kept", lang)}
            service.withdraw_consent(picked["consent_id"], fin)
            return {"reply": "END " + fit_screen("menu.withdrawn", lang, shorten=("lender",), lender=picked["lender"])}
        if not pending:
            return {"reply": "END " + t("menu.none_pending", lang)}
        c = pending[0]
        if choice == "2":
            store.revoke(c)
            return {"reply": "END " + t("menu.refused", lang)}
        if choice == "1":
            if len(steps) == 1:
                return {"reply": "CON " + t("menu.enter_code", lang)}
            try:
                service.confirm_consent(c.id, fin, steps[1])
            except FinlineError as exc:
                return {"reply": "END " + t("menu.try_later" if exc.code == "identity_failed" else "menu.bad_code", lang)}
            return {"reply": "END " + t("menu.agreed", lang, lender=name(c.lender_id),
                                        date=show_date(c.expires_at.date(), lang))}
        return {"reply": "END " + t("menu.bad_choice", lang)}

    # ---- cases: one tracked case per problem, across every channel ----------------------
    @app.post("/v1/cases")
    def case_open(body: CaseOpen, who: tuple[str, str] = Depends(caller)) -> dict:
        try:
            return cases.open(service._key(body.fin), body.kind, body.channel, body.language, body.note,
                              opened_by=case_scope(who))
        except FinlineError as exc:
            raise fail(exc)
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_case", "message": str(exc)})

    @app.post("/v1/cases/{case_id}")
    def case_update(case_id: str, body: CaseUpdate, who: tuple[str, str] = Depends(caller)) -> dict:
        try:
            out = (cases.close(case_id, body.outcome, body.channel, body.note, opened_by=case_scope(who)) if body.outcome
                   else cases.note(case_id, body.channel, body.note or "Update", opened_by=case_scope(who)))
            if body.note.strip():
                row = store.db.execute("SELECT fin_key FROM cases WHERE id = ?", (case_id,)).fetchone()
                notifier.post(row["fin_key"], "case_answered", case=case_id, answer=body.note.strip())
            return out
        except KeyError:
            raise HTTPException(404, {"code": "no_case", "message": "No such case."})
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_case", "message": str(exc)})

    @app.get("/v1/cases/options")
    def case_options(lender_id: str = Depends(lender)) -> dict:
        """The kinds of problem, where each goes, and the channels, languages and outcomes a case can use."""
        from .cases import CHANNELS, LANGUAGES as CASE_LANGUAGES, OUTCOMES, ROUTES
        from .i18n import LANGUAGES
        return {"kinds": [{"kind": k, "route": r, "next_step": step} for k, (r, step) in ROUTES.items()],
                "routes": sorted({r for r, _ in ROUTES.values()}),
                "channels": list(CHANNELS), "outcomes": list(OUTCOMES),
                "languages": {code: LANGUAGES[code] for code in CASE_LANGUAGES}}

    @app.get("/v1/cases/metrics")
    def case_metrics(lender_id: str = Depends(lender)) -> dict:
        return cases.metrics()

    @app.get("/v1/cases/queue/{route}")
    def case_queue(route: str, who: tuple[str, str] = Depends(caller)) -> list[dict]:
        return cases.queue(route, opened_by=case_scope(who))

    @app.post("/v1/me/complaints")
    def me_complaint(body: ComplaintRequest, fin: str = Depends(person)) -> dict:
        """A complaint, about FINline or about a lender, tracked under one case number and answered in writing
        by a set date (the sandbox directive's Art. 16)."""
        if body.lender_id is not None and body.lender_id not in service.lenders:
            raise HTTPException(400, {"code": "unknown_lender", "message": "That lender is not connected."})
        language = body.language if body.language in ("am", "om", "ti", "so", "en") else "am"
        key = service._key(fin)
        kind = "lender_complaint" if body.lender_id else "complaint"
        case = cases.open(key, kind, "app", language, body.note.strip(), opened_by=body.lender_id)
        store.log("complaint_opened", fin_key=key, lender_id=body.lender_id, detail={"case_id": case["id"], "kind": kind})
        return {"case_id": case["id"], "next_step": case["next_step"], "answer_by": case["answer_by"]}

    @app.get("/v1/me/cases")
    def my_cases(fin: str = Depends(person)) -> list[dict]:
        return cases.for_person(service._key(fin))

    # ---- onboarding: an institution connects itself -----------------------------------
    def _partner_call(fn, *args):
        from .onboarding import Busy
        try:
            return fn(*args)
        except Busy as exc:
            raise HTTPException(429, {"code": "busy", "message": str(exc)})
        except KeyError:
            raise HTTPException(404, {"code": "no_partner", "message": "No such partner or question."})
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_step", "message": str(exc)})

    @app.post("/v1/partners")
    def partner_request(body: PartnerRequest) -> dict:
        return _partner_call(onboarding.request, body.name, body.kind)

    @app.get("/v1/partners/{pid}")
    def partner_status(pid: str) -> dict:
        return _partner_call(onboarding.status, pid)

    @app.post("/v1/partners/{pid}/documents")
    def partner_documents(pid: str, body: PartnerDocuments) -> dict:
        return _partner_call(onboarding.submit_documents, pid, body.documents)

    @app.post("/v1/partners/{pid}/conformance")
    def partner_conformance(pid: str, body: PartnerFile) -> dict:
        return _partner_call(lambda: onboarding.run_conformance(pid, body.file_text, profile=body.profile))

    @app.get("/v1/onboarding/kinds")
    def onboarding_kinds() -> list[dict]:
        """The kinds of institution that can connect, and the document each is asked for."""
        from .onboarding import kinds
        return kinds()

    @app.post("/v1/partners/{pid}/live-check")
    def partner_live_check(pid: str, body: PartnerLive) -> dict:
        """Call the lender's own HTTPS address for the five test people and check every answer."""
        return _partner_call(lambda: onboarding.run_live_check(pid, body.url, body.api_key, allow_local=local_ok))

    @app.post("/v1/partners/{pid}/key")
    def partner_collect_key(pid: str) -> dict:
        """The member's first manager key, shown once."""
        out = _partner_call(onboarding.collect_key, pid)
        store.log("member_key_collected", lender_id=out["lender_id"], detail={"partner": pid})
        return out

    # ---- FINline's own staff: switch lenders on, handle the exceptions ------------------
    @app.get("/v1/admin/partners")
    def admin_partners(staff_id: str = Depends(operator)) -> dict:
        return {"partners": onboarding.waiting(), "members": onboarding.members(),
                "open_questions": onboarding.open_questions(), "metrics": onboarding.metrics()}

    @app.post("/v1/admin/partners/{pid}/switch-on")
    def admin_switch_on(pid: str, body: SwitchOn, staff_id: str = Depends(operator),
                        x_staff_id: str = Header(default="")) -> dict:
        if not body.licence_checked:
            raise HTTPException(400, {"code": "licence_not_checked",
                                      "message": "Check the licence or registration with its issuer first."})
        by = x_staff_id.strip()[:60] or staff_id
        out = _partner_call(lambda: onboarding.switch_on(pid, by, set(service.lenders)))
        sync_members()
        store.log("member_switched_on", lender_id=out["lender_id"],
                  detail={"partner": pid, "by": by, "licence_checked": True, "note": body.note.strip()})
        return out

    @app.post("/v1/admin/partners/{pid}/refuse")
    def admin_refuse(pid: str, body: Reason, staff_id: str = Depends(operator), x_staff_id: str = Header(default="")) -> dict:
        out = _partner_call(onboarding.refuse, pid, body.reason)
        store.log("member_refused", detail={"partner": pid, "by": x_staff_id.strip()[:60] or staff_id, "reason": body.reason})
        return out

    @app.post("/v1/admin/members/{member_id}/off")
    def admin_switch_off(member_id: str, body: Reason, staff_id: str = Depends(operator),
                         x_staff_id: str = Header(default="")) -> dict:
        out = _partner_call(onboarding.switch_off, member_id, body.reason)
        with store.db.transaction():   # its console accounts stop too, and their sessions end at once
            store.db.execute("UPDATE staff SET active = 0 WHERE lender_id = ?", (member_id,))
            store.db.execute("DELETE FROM staff_sessions WHERE staff_id IN (SELECT id FROM staff WHERE lender_id = ?)", (member_id,))
            integrations.revoke_all(member_id)   # and every platform it let in
        sync_members()
        store.log("member_switched_off", lender_id=member_id,
                  detail={"by": x_staff_id.strip()[:60] or staff_id, "reason": body.reason})
        return out

    @app.post("/v1/admin/members/{member_id}/new-key")
    def admin_new_key(member_id: str, staff_id: str = Depends(operator), x_staff_id: str = Header(default="")) -> dict:
        out = _partner_call(onboarding.new_key, member_id)
        store.log("member_new_key", lender_id=member_id, detail={"by": x_staff_id.strip()[:60] or staff_id})
        return out

    @app.post("/v1/admin/questions/{qid}/answer")
    def admin_answer(qid: str, body: Reason, staff_id: str = Depends(operator)) -> dict:
        _partner_call(onboarding.answer, qid, body.reason)
        return {"question_id": qid, "answered": True}

    # ---- running the pilot (operations.py): lists, incidents, live view, reports --------------------
    def _ops(fn, *args, **kw):
        try:
            return fn(*args, **kw)
        except KeyError:
            raise HTTPException(404, {"code": "not_found", "message": "Not found."})
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_request", "message": str(exc)})

    def staff_name(staff_id: str, x_staff_id: str) -> str:
        return x_staff_id.strip()[:60] or staff_id

    @app.get("/v1/admin/pilot/items")
    def pilot_items(list: str = "requirements", staff_id: str = Depends(operator)) -> list[dict]:
        return _ops(workspace.items, list)

    @app.post("/v1/admin/pilot/items")
    def pilot_item_add(body: PilotItemNew, staff_id: str = Depends(operator)) -> dict:
        return _ops(workspace.add, body.list, body.area, body.text, body.owner)

    @app.post("/v1/admin/pilot/items/{item_id}")
    def pilot_item_change(item_id: str, body: PilotItemChange, staff_id: str = Depends(operator),
                          x_staff_id: str = Header(default="")) -> dict:
        out = _ops(workspace.update, item_id, status=body.status, owner=body.owner, note=body.note)
        if body.sign_by:
            out = _ops(workspace.sign, item_id, body.sign_by)
            store.log("pilot_item_signed", detail={"item": item_id, "by": body.sign_by, "staff": staff_name(staff_id, x_staff_id)})
        return out

    @app.get("/v1/admin/pilot/charter")
    def pilot_charter(staff_id: str = Depends(operator)) -> dict:
        return workspace.charter()

    @app.get("/v1/admin/incidents")
    def incident_list(staff_id: str = Depends(operator)) -> list[dict]:
        return incidents.all()

    @app.post("/v1/admin/incidents")
    def incident_open(body: IncidentNew, staff_id: str = Depends(operator), x_staff_id: str = Header(default="")) -> dict:
        out = _ops(incidents.open, body.kind, body.severity, body.summary, staff_name(staff_id, x_staff_id),
                   people_affected=body.people_affected, lenders_affected=body.lenders_affected)
        store.log("incident_opened", detail={"incident": out["id"], "kind": body.kind, "severity": body.severity})
        return out

    @app.post("/v1/admin/incidents/{incident_id}")
    def incident_change(incident_id: str, body: IncidentChange, staff_id: str = Depends(operator),
                        x_staff_id: str = Header(default="")) -> dict:
        by = staff_name(staff_id, x_staff_id)
        out = _ops(incidents.get, incident_id)
        if body.note:
            out = _ops(incidents.note, incident_id, body.note, by)
        if body.reported_to:
            out = _ops(incidents.reported, incident_id, body.reported_to, by)
            store.log("incident_reported", detail={"incident": incident_id, "to": body.reported_to})
        if body.close_outcome:
            out = _ops(incidents.close, incident_id, body.close_outcome, by)
            store.log("incident_closed", detail={"incident": incident_id})
        return out

    @app.get("/v1/admin/incidents/{incident_id}/report")
    def incident_report(incident_id: str, staff_id: str = Depends(operator)) -> dict:
        return {"incident_id": incident_id, "text": _ops(incidents.report_text, incident_id)}

    def open_disputes_overdue() -> int:
        today = date.today().isoformat()
        return sum(1 for r in store.db.execute("SELECT ts FROM disputes WHERE status = 'open'")
                   if deadlines.answer_by(r["ts"], "record_dispute").isoformat() < today)

    def cases_overdue() -> int:
        return sum(1 for r in store.db.execute("SELECT id FROM cases WHERE status != 'closed'")
                   if cases.get(r["id"]).get("overdue"))

    @app.get("/v1/admin/live")
    def live_view(staff_id: str = Depends(operator)) -> dict:
        """What staff watch during the pilot: the last 24 hours. No person is named."""
        from .monitor import lender_answers
        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        count = lambda event: store.db.execute("SELECT COUNT(*) AS n FROM audit WHERE event = ? AND ts >= ?", (event, since)).fetchone()["n"]
        answers = lender_answers(store, days=1)
        names = service.lender_names(set(answers))
        open_incidents = [i for i in incidents.all() if not i["closed_at"]]
        return {"checks_24h": count("check"), "checks_refused_24h": count("check_refused"),
                "consents_asked_24h": count("consent_requested"), "consents_given_24h": count("consent_given"),
                "decisions_24h": count("decision"),
                "lenders": [{"lender_id": k, "name": names.get(k, k), **v, "below_80": v["answer_rate"] < 0.8}
                            for k, v in sorted(answers.items())],
                "disputes_overdue": open_disputes_overdue(), "cases_overdue": cases_overdue(),
                "incidents_open": len(open_incidents), "incident_reports_overdue": sum(1 for i in open_incidents if i["report_overdue"]),
                "institutions_waiting": sum(1 for p in onboarding.waiting() if p["ready"]),
                "funnel_24h": operations.funnel(store, 1)}

    def weekly_report(lender_only: str | None = None) -> dict:
        from .monitor import lender_answers
        since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        q = lambda sql, *a: store.db.execute(sql, a).fetchone()["n"]
        answers = lender_answers(store, days=7)
        if lender_only:
            answers = {k: v for k, v in answers.items() if k == lender_only}
        names = service.lender_names(set(answers) | ({lender_only} if lender_only else set()))
        lender_filter = " AND lender_id = ?" if lender_only else ""
        extra = (lender_only,) if lender_only else ()
        disputes = {"opened": q("SELECT COUNT(*) AS n FROM disputes WHERE ts >= ?" + lender_filter, since, *extra),
                    "answered": q("SELECT COUNT(*) AS n FROM disputes WHERE answered_at >= ?" + lender_filter, since, *extra),
                    "corrected": q("SELECT COUNT(*) AS n FROM disputes WHERE answered_at >= ? AND status = 'corrected'" + lender_filter, since, *extra)}
        out = {"week_ending": date.today().isoformat(), "lender": names.get(lender_only) if lender_only else None,
               "funnel": operations.funnel(store, 7, lender_only), "decision_times": operations.decision_times(store, 7, lender_only),
               "answers": {names.get(k, k): v for k, v in answers.items()}, "disputes": disputes}
        if not lender_only:
            out["pilot"] = pilot.metrics()
            out["incidents"] = [{k: i[k] for k in ("id", "kind", "severity", "opened_at", "reported_at", "closed_at")}
                                for i in incidents.all() if i["opened_at"] >= since or not i["closed_at"]]
            out["complaints_opened"] = q("SELECT COUNT(*) AS n FROM cases WHERE opened_at >= ?", since)
        f = out["funnel"]
        lines = [f"# FINline weekly report{' for ' + out['lender'] if out['lender'] else ''}, week ending {out['week_ending']}", "",
                 f"- Consent requests: {f['asked']}; seen {f['seen']} (phone menu {f['seen_on_menu']}, app {f['seen_in_app']}); "
                 f"agreed {f['agreed']}; refused {f['refused']}; no answer {f['no_answer']}.",
                 f"- Median minutes from request to agreement: {f['median_minutes_to_agree'] if f['median_minutes_to_agree'] is not None else 'none yet'}."]
        lines += [f"- {n}: answered {v['answered']} of {v['asked']} questions in time ({v['answer_rate']:.0%})"
                  + ("; below the 80% bar" if v["answer_rate"] < 0.8 else "") for n, v in out["answers"].items()]
        lines += [f"- Disputes: {disputes['opened']} opened, {disputes['answered']} answered, {disputes['corrected']} corrected."]
        if "pilot" in out:
            for arm in ("finline", "control"):
                m = out["pilot"][arm]
                lines.append(f"- {'FINline' if arm == 'finline' else 'Control'} group: {m['applicants']} applicants, approval rate "
                             f"{m['approval_rate'] if m['approval_rate'] is not None else 'n/a'}, first instalments on time "
                             f"{m['first_instalment_on_time_rate'] if m['first_instalment_on_time_rate'] is not None else 'n/a'}.")
            lines.append(f"- Incidents this week or still open: {len(out['incidents'])}. Complaints opened: {out['complaints_opened']}.")
        out["markdown"] = "\n".join(lines)
        return out

    @app.get("/v1/admin/reports/weekly")
    def admin_weekly(staff_id: str = Depends(operator)) -> dict:
        return weekly_report()

    @app.get("/v1/lender/weekly")
    def lender_weekly(lender_id: str = Depends(lender)) -> dict:
        """The same weekly report, for one lender's own numbers."""
        return weekly_report(lender_id)

    @app.get("/v1/lender/decision-times")
    def lender_decision_times(lender_id: str = Depends(lender), days: int = 30) -> dict:
        return operations.decision_times(store, max(1, min(days, 366)), lender_id).get(lender_id, {"decisions": 0})

    @app.get("/v1/admin/pilot/sample-size")
    def pilot_sample_size(p_control: float, uplift: float, repay_rate: float = 0.9, margin: float = 0.05,
                          staff_id: str = Depends(operator)) -> dict:
        """People per group for the core metric, and repaid first instalments per group for the guardrail."""
        core = _ops(operations.sample_size, p_control, p_control + uplift)
        guard = _ops(operations.noninferiority_size, repay_rate, margin)
        return {"core_per_group": core, "guardrail_per_group": guard,
                "text": f"To see approvals for people with no bureau record rise from {p_control:.0%} to {p_control + uplift:.0%}: "
                        f"{core:,} decided applicants with no bureau record in each group (5% significance, 80% power). "
                        f"To show first instalments are repaid no worse than control by more than {margin:.0%} points "
                        f"(both near {repay_rate:.0%}): {guard:,} approved applicants with a first instalment due, in each group."}

    @app.get("/v1/admin/pilot/final")
    def pilot_final(margin: float = 0.05, staff_id: str = Depends(operator)) -> dict:
        return operations.final_report(pilot, margin=margin)

    @app.get("/v1/admin/study")
    def study_list(staff_id: str = Depends(operator)) -> dict:
        return {"sessions": study.all(), "summary": study.summary(), "tasks": operations.STUDY_TASKS}

    @app.post("/v1/admin/study")
    def study_add(body: StudySession, staff_id: str = Depends(operator)) -> dict:
        return _ops(study.add, **body.model_dump())

    # ---- webhooks and platforms (integrations.py) ------------------------------------------------------
    def _int(fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except KeyError:
            raise HTTPException(404, {"code": "not_found", "message": "No such platform."})
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_request", "message": str(exc)})

    @app.get("/v1/lender/webhooks")
    def lender_webhook(lender_id: str = Depends(manager)) -> dict:
        return {"endpoint": integrations.endpoint("lender", lender_id), "events": list(WEBHOOK_EVENTS)}

    @app.put("/v1/lender/webhooks")
    def lender_webhook_set(body: WebhookSet, lender_id: str = Depends(manager)) -> dict:
        out = _int(integrations.set_endpoint, "lender", lender_id, body.url, body.events)
        store.log("webhook_set", lender_id=lender_id, detail={"url": body.url, "events": out["events"]})
        return out

    @app.delete("/v1/lender/webhooks")
    def lender_webhook_remove(lender_id: str = Depends(manager)) -> dict:
        removed = integrations.remove_endpoint("lender", lender_id)
        store.log("webhook_removed", lender_id=lender_id)
        return {"removed": removed}

    @app.post("/v1/lender/webhooks/test")
    def lender_webhook_test(lender_id: str = Depends(manager)) -> dict:
        n = integrations.emit("ping", lender_id, {"message": "A test from FINline."})
        if not n:
            raise HTTPException(400, {"code": "no_endpoint", "message": "Register a webhook address first."})
        return {"queued": n}

    @app.get("/v1/lender/platforms")
    def lender_platforms(request: Request, lender_id: str = Depends(manager)) -> list[dict]:
        not_by_platform(request)
        return integrations.for_lender(lender_id)

    @app.put("/v1/lender/platforms/{platform_id}")
    def lender_platform_grant(request: Request, platform_id: str, body: PlatformGrant, lender_id: str = Depends(manager),
                              member: dict | None = Depends(console_staff)) -> dict:
        not_by_platform(request)
        out = _int(integrations.grant, lender_id, platform_id, body.role, (member or {}).get("staff_id"))
        store.log("platform_granted", lender_id=lender_id, detail={"platform": platform_id, "role": body.role})
        return out

    @app.delete("/v1/lender/platforms/{platform_id}")
    def lender_platform_revoke(request: Request, platform_id: str, lender_id: str = Depends(manager)) -> dict:
        not_by_platform(request)
        revoked = integrations.revoke(lender_id, platform_id)
        store.log("platform_revoked", lender_id=lender_id, detail={"platform": platform_id})
        return {"revoked": revoked}

    def platform_only(x_lender_key: str = Header(default="")) -> str:
        pid = integrations.platform_of_key(_hash_key(x_lender_key)) if x_lender_key else None
        if pid is None:
            raise HTTPException(401, {"code": "bad_key", "message": "This needs a platform key."})
        return pid

    @app.get("/v1/platform/me")
    def platform_me(pid: str = Depends(platform_only)) -> dict:
        """The lenders that have let this platform act for them."""
        me = next(p for p in integrations.platforms() if p["platform_id"] == pid)
        names = service.lender_names({l["lender_id"] for l in me["lenders"]})
        return {**me, "lenders": [{**l, "name": names.get(l["lender_id"], l["lender_id"])} for l in me["lenders"]],
                "webhook": integrations.endpoint("platform", pid)}

    @app.put("/v1/platform/webhooks")
    def platform_webhook_set(body: WebhookSet, pid: str = Depends(platform_only)) -> dict:
        """One address for the events of every lender this platform serves; each event names its lender_id."""
        return _int(integrations.set_endpoint, "platform", pid, body.url, body.events)

    @app.get("/v1/admin/platforms")
    def admin_platforms(staff_id: str = Depends(operator)) -> list[dict]:
        return integrations.platforms()

    @app.post("/v1/admin/platforms")
    def admin_platform_new(body: PlatformNew, staff_id: str = Depends(operator), x_staff_id: str = Header(default="")) -> dict:
        out = _int(integrations.create_platform, body.name)
        store.log("platform_created", detail={"platform": out["platform_id"], "by": staff_name(staff_id, x_staff_id)})
        return out

    @app.post("/v1/admin/platforms/{platform_id}/new-key")
    def admin_platform_key(platform_id: str, staff_id: str = Depends(operator)) -> dict:
        out = _int(integrations.platform_new_key, platform_id)
        store.log("platform_new_key", detail={"platform": platform_id})
        return out

    @app.post("/v1/admin/platforms/{platform_id}/off")
    def admin_platform_off(platform_id: str, staff_id: str = Depends(operator)) -> dict:
        _int(integrations.platform_off, platform_id)
        store.log("platform_switched_off", detail={"platform": platform_id})
        return {"platform_id": platform_id, "switched_off": True}

    demo_hooks: list = []

    @app.post("/demo/webhook-receiver")
    async def demo_webhook_receiver(request: Request) -> dict:
        """Demo only: a lender's webhook receiver, to watch events arrive."""
        if not demo:
            raise HTTPException(404)
        body = await request.body()
        demo_hooks.insert(0, {"signature": request.headers.get("FINline-Signature", ""), "event": json.loads(body or b"{}")})
        del demo_hooks[30:]
        return {"received": True}

    @app.get("/demo/webhook-receiver")
    def demo_webhook_log() -> list:
        if not demo:
            raise HTTPException(404)
        return demo_hooks

    @app.get("/metrics")
    def metrics(x_metrics_key: str = Header(default=""), authorization: str = Header(default="")):
        """For monitoring (Prometheus text format). Counts only: no person, no Fayda number; lender ids only.
        Needs FINLINE_METRICS_KEY sent as X-Metrics-Key; open without one only in the demo."""
        from fastapi.responses import PlainTextResponse
        from .monitor import lender_answers
        if metrics_key:   # sent as X-Metrics-Key, or as a bearer token (Prometheus's own "authorization" setting)
            sent = x_metrics_key or authorization.removeprefix("Bearer ").strip()
            if not hmac.compare_digest(_hash_key(sent), _hash_key(metrics_key)):
                raise HTTPException(401, {"code": "bad_key", "message": "Unknown metrics key."})
        elif not demo:
            raise HTTPException(404)
        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        count = lambda event: store.db.execute("SELECT COUNT(*) AS n FROM audit WHERE event = ? AND ts >= ?", (event, since)).fetchone()["n"]
        open_incidents = [i for i in incidents.all() if not i["closed_at"]]
        lines = ["# FINline metrics. Counts only; no personal data.",
                 "finline_up 1",
                 f"finline_audit_chain_ok {int(store.verify_audit_chain(quick=True))}",
                 f"finline_checks_24h {count('check')}",
                 f"finline_checks_refused_24h {count('check_refused')}",
                 f"finline_consents_asked_24h {count('consent_requested')}",
                 f"finline_consents_given_24h {count('consent_given')}",
                 f"finline_disputes_overdue {open_disputes_overdue()}",
                 f"finline_cases_overdue {cases_overdue()}",
                 f"finline_incidents_open {len(open_incidents)}",
                 f"finline_incident_reports_overdue {sum(1 for i in open_incidents if i['report_overdue'])}",
                 f"finline_members_on {sum(1 for m in onboarding.members() if not m['switched_off_at'])}"]
        lines += [f'finline_lender_answer_rate{{lender="{k}"}} {v["answer_rate"]}' for k, v in sorted(lender_answers(store, days=7).items())]
        return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    @app.get("/operator")
    def operator_page() -> FileResponse:
        return FileResponse(WEB / "operator.html")

    @app.get("/demo/past-loans.csv")
    def demo_past_loans():
        """Demo only: a made-up lender's past loans, to try "Test the score" on."""
        if not demo:
            raise HTTPException(404)
        from fastapi.responses import PlainTextResponse
        from .synth import make_people
        lines = ["fin,loan_id,principal,opened,due,amount,paid"]
        for person in make_people(600, date.today(), seed=11):
            for l in person.loans:
                lines += [f"{person.fin},{l.loan_id},{l.principal:.0f},{l.opened},{i.due},{i.amount:.0f},{i.paid or ''}" for i in l.instalments]
        return PlainTextResponse("\n".join(lines) + "\n", media_type="text/csv")

    @app.post("/demo/provider-api/payments")
    def demo_provider_api(body: OtpRequest, authorization: str = Header(default="")) -> dict:
        """Demo only: a payment provider's live link (a made-up electricity company), to try the live check on."""
        if not demo:
            raise HTTPException(404)
        if authorization != "Bearer demo-provider-key":
            raise HTTPException(401, {"code": "bad_key", "message": "Unknown key."})
        made_up = demo_payments(date.today())["provider-power"]["accounts"].get(body.fin, [])
        return {"accounts": [{"kind": a.kind, "account_ref": a.account_ref,
                              "payments": [{"due": x.due.isoformat(), "amount": x.amount, "paid": x.paid.isoformat() if x.paid else None}
                                           for x in a.payments]} for a in made_up]}

    @app.post("/demo/lender-api/records")
    def demo_lender_api(body: OtpRequest, authorization: str = Header(default="")) -> dict:
        """Demo only: a lender's live connection, answering for the made-up people, to try the live check on."""
        if not demo:
            raise HTTPException(404)
        if authorization != "Bearer demo-lender-key":
            raise HTTPException(401, {"code": "bad_key", "message": "Unknown key."})
        person = demo_people(date.today()).get(body.fin)
        return {"loans": [l.to_dict() for l in (person["loans"] if person else [])]}

    @app.post("/v1/partners/{pid}/questions")
    def partner_ask(pid: str, body: PartnerQuestion) -> dict:
        return _partner_call(onboarding.ask, pid, body.question)

    @app.get("/v1/onboarding/metrics")
    def onboarding_metrics(lender_id: str = Depends(lender)) -> dict:
        return onboarding.metrics()

    # ---- pilot ---------------------------------------------------------------------
    @app.post("/v1/pilot/applications")
    def pilot_open(body: ApplicationRequest, lender_id: str = Depends(lender)) -> dict:
        try:
            key = service._key(body.fin)
        except FinlineError as exc:
            raise fail(exc)
        app_id, arm = pilot.open_application(key, lender_id, body.has_bureau_record)
        return {"application_id": app_id, "arm": arm}

    @app.patch("/v1/pilot/applications/{app_id}")
    def pilot_update(app_id: str, body: ApplicationUpdate, lender_id: str = Depends(lender)) -> dict:
        fields = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in body.model_dump().items() if v is not None}
        try:
            pilot.record(app_id, lender_id=lender_id, **fields)   # a lender changes only its own applications
        except KeyError:
            raise HTTPException(404, {"code": "no_application", "message": "No such application."})
        return {"application_id": app_id, "updated": sorted(fields)}

    @app.get("/v1/pilot/applications")
    def pilot_list(lender_id: str = Depends(lender)) -> list[dict]:
        """This lender's own pilot applications: group, consent, decision and first instalment. No Fayda number."""
        return pilot.for_lender(lender_id)

    @app.get("/v1/admin/pilot/settings")
    def get_pilot_settings(staff_id: str = Depends(operator)) -> dict:
        return {**pilot_settings.get(), "sprints": operations.SPRINTS, "server_alerts_allowed": base["alerts"]}

    @app.put("/v1/admin/pilot/settings")
    def put_pilot_settings(body: PilotSettingsBody, staff_id: str = Depends(operator), x_staff_id: str = Header(default="")) -> dict:
        out = _ops(pilot_settings.set, **body.model_dump(), by=staff_name(staff_id, x_staff_id))
        apply_settings()
        store.log("pilot_settings", detail={k: out[k] for k in ("sprint", "max_people_per_lender", "max_checks_30_days", "repeat_on", "alerts_on")})
        return out

    @app.put("/v1/lender/cutoffs")
    def put_cutoffs(body: Cutoffs, lender_id: str = Depends(manager)) -> dict:
        try:
            out = lender_limits.set_cutoffs(lender_id, body.approve_from, body.review_from)
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_cutoffs", "message": str(exc)})
        store.log("cutoffs_set", lender_id=lender_id, detail=out or {})
        return {"cutoffs": out}

    @app.post("/v1/lender/past-loans-test")
    def past_loans_test(body: PastLoans, lender_id: str = Depends(manager)) -> dict:
        """Test the score on this lender's own past loans (holdout.py). Read in memory; nothing is kept or logged
        but the counts. With calibrate, this lender's default rates are set from the result."""
        from . import holdout
        reading = importer.read(body.file_text, body.profile)
        if not reading.rows:
            raise HTTPException(400, {"code": "unreadable", "message": "; ".join(reading.problem_texts()[:5]) or "No rows could be read."})
        groups = None
        if body.groups_text:
            groups = {}
            for line in body.groups_text.splitlines():
                fin, _, group = line.partition(",")
                if fin.strip().isdigit() and group.strip():
                    groups[fin.strip()] = group.strip()[:40]
        try:
            out = holdout.run(reading.loans(lender_id), bad_days=body.bad_days, groups=groups)
        except ValueError as exc:
            raise HTTPException(400, {"code": "nothing_to_test", "message": str(exc)})
        outcomes = out.pop("outcomes")
        out["problems"] = reading.problem_texts()[:10]
        out["calibration"] = None
        if body.calibrate:
            try:
                out["calibration"] = calibrations.save(lender_id, service.model.name, [(sc, bool(d)) for sc, d in outcomes])
            except ValueError as exc:
                out["calibration"] = {"error": str(exc)}
        store.log("past_loans_tested", lender_id=lender_id, detail={"loans": out["loans_tested"], "scored": out["scored"],
                                                                     "calibrated": bool(out["calibration"] and "error" not in out["calibration"])})
        return out

    @app.get("/v1/pilot/metrics")
    def pilot_metrics(lender_id: str = Depends(lender)) -> dict:
        return pilot.metrics()

    # ---- a signed copy of the record for the person's wallet (credentials.py) ------------------
    def _record_facts(fin: str, language: str = "en") -> dict:
        result, _, _ = service.my_record(fin)
        f = result.facts
        ev = band_evidence(service.model, result.band)
        return {"usable": result.usable, "score": result.score, "band": result.band, "model": result.model,
                "reasons": [{"code": x.code, "points": x.points, "text": x.text_in(language)} for x in result.reasons],
                "loans_repaid": f.get("loans_repaid", 0),
                "on_time_percent": round(100 * f["on_time_share"]) if f.get("on_time_share") is not None else None,
                "loans_open_now": f.get("loans_open_now", 0),
                "group_loans_repaid": f.get("group_loans_repaid", 0),
                "guarantees_open": f.get("guarantees_open", 0),
                "record_date": date.today().isoformat(),
                "band_repaid_next_loan": ev["repaid_next_loan"] if ev else None,
                "band_measured_on": ev["measured_on"] if ev else None}

    @app.get("/.well-known/jwt-vc-issuer")
    def record_issuer_keys() -> dict:
        """FINline's public key, so anyone can check a signed record without asking FINline."""
        return {"issuer": issuer_url, "jwks": records.jwks()}

    @app.get("/.well-known/openid-credential-issuer")
    def record_issuer_metadata() -> dict:
        return {"credential_issuer": issuer_url, "authorization_servers": [issuer_url],
                "credential_endpoint": f"{issuer_url}/credential", "nonce_endpoint": f"{issuer_url}/nonce",
                "display": [{"name": "FINline", "locale": "en"}, {"name": "ፊንላይን", "locale": "am"}],
                "credential_configurations_supported": {vc.CONFIG_ID: {
                    "format": "dc+sd-jwt", "vct": vc.VCT, "scope": vc.CONFIG_ID,
                    "cryptographic_binding_methods_supported": ["jwk"],
                    "credential_signing_alg_values_supported": ["EdDSA"],
                    "proof_types_supported": {"jwt": {"proof_signing_alg_values_supported": ["ES256", "EdDSA"]}},
                    "display": [{"name": "Repayment record", "locale": "en",
                                 "description": "How you have repaid loans, signed by FINline. You choose what to show."},
                                {"name": "የብድር ክፍያ መዝገብ", "locale": "am"}]}}}

    @app.get("/.well-known/oauth-authorization-server")
    def record_token_server() -> dict:
        return {"issuer": issuer_url, "token_endpoint": f"{issuer_url}/token",
                "grant_types_supported": ["urn:ietf:params:oauth:grant-type:pre-authorized_code"],
                "pre-authorized_grant_anonymous_access_supported": True}

    @app.post("/v1/me/credential")
    def me_credential(body: MyRecordRequest, fin: str = Depends(person)) -> dict:
        """A signed copy of the person's own record, to save or share. Not tied to a wallet key."""
        try:
            facts = _record_facts(fin, body.language if body.language in ("en", "am", "om", "ti", "so") else "en")
        except FinlineError as exc:
            raise fail(exc)
        out = records.issue(fin, service._key(fin), facts)
        store.log("record_issued", fin_key=service._key(fin), detail={"record_id": out["jti"], "wallet": False})
        return {**out, "check_key_at": f"{issuer_url}/.well-known/jwt-vc-issuer"}

    @app.get("/v1/me/credentials")
    def me_credentials(fin: str = Depends(person), language: str = "en") -> list[dict]:
        from .i18n import show_when
        return [{**r, "issued_shown": show_when(r["issued_at"], language)} for r in records.list_for(service._keys(fin))]

    @app.post("/v1/me/credentials/{record_id}/stop")
    def me_stop_credential(record_id: str, fin: str = Depends(person)) -> dict:
        if not records.revoke(record_id, service._keys(fin)):
            raise HTTPException(404, {"code": "no_record", "message": "No working record of yours with that id."})
        store.log("record_stopped", fin_key=service._key(fin), detail={"record_id": record_id})
        return {"record_id": record_id, "stopped": True}

    @app.post("/v1/me/credential-offer")
    def me_credential_offer(fin: str = Depends(person)) -> dict:
        """Start putting the record into the person's wallet (OpenID4VCI, pre-authorised code). The
        page shows the QR code; the wallet asks for the PIN, which only this page shows."""
        try:
            service._within_limit("record_offered", fin, 5, "Too many wallet requests in the last hour. Try later.")
        except FinlineError as exc:
            raise fail(exc)
        code = offers.start(fin)
        offer = {"credential_issuer": issuer_url, "credential_configuration_ids": [vc.CONFIG_ID],
                 "grants": {"urn:ietf:params:oauth:grant-type:pre-authorized_code": {
                     "pre-authorized_code": code,
                     "tx_code": {"length": 6, "input_mode": "numeric", "description": "The PIN on your FINline page"}}}}
        uri = "openid-credential-offer://?" + urlencode({"credential_offer": json.dumps(offer, separators=(",", ":"))})
        out = {"offer_uri": uri, "pin": vc.offer_pin(keyring.secret, code), "expires_in": 600, "qr_svg": None}
        try:
            import segno
            out["qr_svg"] = segno.make(uri, error="m").svg_inline(scale=3, border=2)
        except ImportError:
            pass
        return out

    @app.post("/token")
    async def record_token(request: Request):
        form = {k: v[0] for k, v in parse_qs((await request.body()).decode(errors="replace")).items()}
        if form.get("grant_type") != "urn:ietf:params:oauth:grant-type:pre-authorized_code":
            return JSONResponse({"error": "unsupported_grant_type"}, 400)
        code = form.get("pre-authorized_code", "")
        found = offers.info(code) if code else None
        if found is None:
            return JSONResponse({"error": "invalid_grant", "error_description": "The offer has ended or was used."}, 400)
        key = service._key(found["fin"])
        if not hmac.compare_digest(form.get("tx_code", ""), vc.offer_pin(keyring.secret, code)):
            store.log("record_offer_wrong_pin", fin_key=key)
            if store.count_recent("record_offer_wrong_pin", fin_key=key, minutes=10) >= 3:
                offers.end(code)        # three wrong PINs end the offer, so the PIN cannot be guessed
            return JSONResponse({"error": "invalid_grant", "error_description": "The PIN is wrong."}, 400)
        if offers.take(code) is None:
            return JSONResponse({"error": "invalid_grant", "error_description": "The offer was already used."}, 400)
        token = vc_tokens.start(found["fin"])
        return JSONResponse({"access_token": token, "token_type": "Bearer", "expires_in": 300,
                             "c_nonce": vc.token_nonce(keyring.secret, token), "c_nonce_expires_in": 300},
                            headers={"Cache-Control": "no-store"})

    @app.post("/nonce")
    def record_nonce():
        return JSONResponse({"c_nonce": records.new_nonce()}, headers={"Cache-Control": "no-store"})

    @app.post("/credential")
    def record_credential(body: CredentialRequest, authorization: str = Header(default="")):
        token = authorization.removeprefix("Bearer ").strip()
        found = vc_tokens.info(token) if token else None
        if found is None:
            return JSONResponse({"error": "invalid_token"}, 401)
        if (body.credential_configuration_id or vc.CONFIG_ID) != vc.CONFIG_ID:
            return JSONResponse({"error": "unknown_credential_configuration"}, 400)
        proofs = [body.proof.get("jwt")] if body.proof and body.proof.get("proof_type") == "jwt" else \
                 (body.proofs or {}).get("jwt") or []
        if not proofs or not isinstance(proofs[0], str):
            return JSONResponse({"error": "invalid_proof", "error_description": "The wallet must prove it holds a key."}, 400)
        expected = vc.token_nonce(keyring.secret, token)
        try:
            holder = vc.check_proof(proofs[0], issuer_url,
                                    lambda n: isinstance(n, str) and (hmac.compare_digest(n, expected) or records.use_nonce(n)))
        except jose.JoseError as exc:
            return JSONResponse({"error": "invalid_proof", "error_description": str(exc)}, 400)
        if vc_tokens.take(token) is None:
            return JSONResponse({"error": "invalid_token"}, 401)
        fin = found["fin"]
        try:
            facts = _record_facts(fin)
        except FinlineError as exc:
            return JSONResponse({"error": "credential_request_denied", "error_description": exc.message}, 400)
        out = records.issue(fin, service._key(fin), facts, holder_jwk=holder)
        store.log("record_issued", fin_key=service._key(fin), detail={"record_id": out["jti"], "wallet": True})
        return JSONResponse({"credentials": [{"credential": out["credential"]}], "credential": out["credential"]},
                            headers={"Cache-Control": "no-store"})

    @app.post("/v1/credentials/verify")
    def verify_record(body: VerifyRequest, lender_id: str = Depends(lender)) -> dict:
        """Check a record a person showed: FINline's signature, expiry, the wallet's signature, that it
        belongs to this applicant (send their Fayda number), and that the person has not stopped it.
        A lender can check the signature offline with the key at /.well-known/jwt-vc-issuer; this adds the rest."""
        if body.fin is not None and not valid_fin(body.fin):
            raise HTTPException(422, {"code": "bad_fin", "message": "A Fayda number is 12 digits."})
        result = vc.verify(body.presentation, records.jwk, fin=body.fin, audience=body.audience, nonce=body.nonce,
                           revoked=records.is_revoked)
        owner = records.owner(result["record_id"]) if result["record_id"] else None
        if owner:           # the person sees every lender that checked their record
            store.log("record_verified", fin_key=owner, lender_id=lender_id,
                      detail={"valid": result["valid"], "record_id": result["record_id"]})
        return result

    # ---- Sign in with Fayda (eSignet) --------------------------------------------------------
    @app.get("/v1/me/fayda/start")
    def fayda_start(language: str = "am", consent: str = "", back: str = "/me"):
        """consent: start the sign-in to agree to this request. If it asks Fayda for details for the lender's form,
        Fayda's page asks the person for exactly those, as Singpass does for Myinfo."""
        if esignet is None:
            raise HTTPException(404, {"code": "fayda_sign_in_off", "message": "Sign in with Fayda is not connected yet."})
        wanted = service.store.get(consent) if consent else None
        extra = wanted.identity_fields if wanted is not None and wanted.status == "pending" else ()
        back = back if back in ("/me", "/app") else "/me"   # only FINline's own pages: never an open redirect
        state, nonce, verifier = sign_ins.start(consent_id=wanted.id if wanted is not None else None, return_to=back)
        try:
            url = esignet.authorize_url(state, nonce, verifier, ui_locales=f"{language if language in ('am', 'en') else 'am'} en",
                                        extra_claims=extra)
        except ESignetError as exc:
            raise HTTPException(503, {"code": "fayda_unreachable", "message": str(exc)})
        return RedirectResponse(url, status_code=302)

    @app.get("/v1/me/fayda/callback")
    def fayda_callback(code: str = "", state: str = "", error: str = ""):
        if esignet is None:
            raise HTTPException(404, {"code": "fayda_sign_in_off", "message": "Sign in with Fayda is not connected yet."})
        found = sign_ins.take(state) if state else None
        if error or not code or found is None:
            back = found[3] if found else "/me"
            reason = error if error in CALLBACK_ERRORS else ("expired" if not found else "failed")
            return RedirectResponse(f"{back}#fayda=failed" + (f"&reason={reason}" if error else ""), status_code=302)
        nonce, verifier, for_consent, back = found
        try:
            claims = esignet.exchange(code, verifier, nonce)
            fin = esignet.fin(claims)
        except ESignetError as exc:
            log.warning("Sign in with Fayda failed: %s (%s); claims received: %s; detail: %s", exc, exc.code,
                        esignet.last_claim_names, esignet.last_failure)
            return RedirectResponse(f"{back}#fayda=failed" + (f"&reason={exc.code}" if exc.code in TOKEN_ERRORS or exc.code == "no_fin" else ""),
                                    status_code=302)
        store.log("fayda_sign_in", fin_key=service._key(fin))
        agree = ""
        if for_consent:
            details = from_esignet(claims)
            if details:   # sealed in the database for the agreement that follows within minutes
                service.shares.hold(service._key(fin), details, FRESH_SIGN_IN_MINUTES)
            agree = f"&agree={for_consent}"
        # A short one-use ticket in the page address (after #, so it is never sent to a server);
        # the page swaps it at once for a session.
        return RedirectResponse(f"{back}#ticket={tickets.start(fin, method='fayda_sign_in')}{agree}", status_code=302)

    if esignet is not None and urlparse(esignet.s.redirect_uri).path == "/callback":
        # Fayda's published test clients return to http://localhost:3000/callback: the same handler answers there
        app.add_api_route("/callback", fayda_callback, methods=["GET"], include_in_schema=False)

    @app.get("/v1/me/fayda/reasons")
    def fayda_reasons(language: str = "en") -> dict:
        """Plain words for each reason a Fayda sign-in can fail, in the person's language, for the app to show."""
        from .i18n import TEXT, t
        return {k.split(".", 2)[2]: t(k, language) for k in TEXT if k.startswith("fayda.reason.")}

    @app.post("/v1/me/session/ticket")
    def me_session_ticket(body: TicketRequest) -> dict:
        found = tickets.take(body.ticket)
        if found is None:
            raise HTTPException(401, {"code": "bad_ticket", "message": "The sign-in has ended. Sign in with Fayda again."})
        return {"token": sessions.start(found["fin"], method="fayda_sign_in"), "minutes": SESSION_MINUTES,
                "method": "fayda_sign_in"}

    # ---- cash-flow view, default rates, calibration -------------------------------------------
    @app.post("/v1/lender/alerts/check")
    def alert_check(body: CheckRequest, lender_id: str = Depends(lender)) -> dict:
        """Under an alert consent, at most once a day: has this customer fallen behind with another lender?
        Send the Fayda number you already hold; FINline does not keep it. Yes/no alerts only."""
        try:
            return service.alert_check(body.fin, lender_id, body.consent_id)
        except FinlineError as exc:
            raise fail(exc)

    @app.post("/v1/cashflow")
    def cashflow_view(body: CashflowRequest, lender_id: str = Depends(lender)) -> dict:
        """A statement the applicant gave the lender, summarised under the same consent as the check.
        Separate from the score, and never stored."""
        try:
            return service.cashflow_view(body.fin, lender_id, body.consent_id, body.transactions)
        except FinlineError as exc:
            raise fail(exc)

    @app.post("/v1/lender/calibration")
    def calibrate(body: CalibrationRequest, lender_id: str = Depends(manager)) -> dict:
        """Fit default rates to this lender's own past loans. Send scores and outcomes only."""
        try:
            out = calibrations.save(lender_id, body.model or service.model.name, [(sc, bool(d)) for sc, d in body.outcomes])
        except ValueError as exc:
            raise HTTPException(400, {"code": "too_few", "message": str(exc)})
        store.log("calibrated", lender_id=lender_id, detail={"people": out["people"], "model": out["model"]})
        return out

    @app.get("/v1/lender/calibration")
    def calibration(lender_id: str = Depends(manager)) -> dict:
        return calibrations.get(lender_id, service.model.name) or {
            "groups": None, "note": "Not calibrated yet. Default rates come from the model's own test, by band."}

    if test_area is None:
        test_area = demo
    if test_area:
        def build_test_area() -> FastAPI:
            holder: dict = {}

            def test_key_owner(raw: str) -> str | None:
                r = store.db.execute("SELECT id, name FROM partners WHERE test_key = ?", (raw,)).fetchone()
                if r is None:
                    return None
                lender_id = "test-" + r["id"][:8]
                inner = holder["app"].state.service
                if lender_id not in inner.lenders:   # it answers too, with no loans, so it may ask
                    inner.register_lender(InMemoryLender(lender_id, r["name"] + " (test area)"))
                return lender_id + ":manager"
            holder["app"] = create_app(demo=True, secret=secrets.token_hex(32), test_area=False, key_lookup=test_key_owner,
                                        inner=True, hosted_demo=True)   # never reaches private addresses
            return holder["app"]
        app.mount("/test", TestArea(build_test_area))
    return app


TEST_PEOPLE = frozenset(f"10000000000{i}" for i in range(1, 6))


def _fins_in(body: bytes) -> list[str]:
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return []
    found: list[str] = []

    def walk(x) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "fin" and isinstance(v, str):
                    found.append(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return found


class HostedDemoGuard:
    """A demo on a public server: only the five made-up people, the shared demo accounts and FINline staff
    settings cannot be changed by one visitor for everyone, and no request body over 1 MB."""

    FROZEN = ("/v1/admin/", "/v1/console/password", "/v1/console/two-step", "/v1/console/team")
    MAX_BODY = 1_000_000

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path, method = scope["path"], scope["method"]
        if method not in ("GET", "HEAD", "OPTIONS") and path.startswith(self.FROZEN):
            await JSONResponse({"detail": {"code": "demo_frozen", "message":
                                "In the public demo these settings are shared by every visitor, so they cannot be changed."}},
                               status_code=403)(scope, receive, send)
            return
        body, more = b"", True
        while more:
            message = await receive()
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > self.MAX_BODY:
                await JSONResponse({"detail": {"code": "too_large", "message": "That request is too large."}},
                                   status_code=413)(scope, receive, send)
                return
        query_fins = [v for k, vals in parse_qs(scope.get("query_string", b"").decode()).items() if k == "fin" for v in vals]
        if any(f not in TEST_PEOPLE for f in _fins_in(body) + query_fins):
            await JSONResponse({"detail": {"code": "test_people_only", "message":
                                "The public demo knows only the made-up people 100000000001 to 100000000005."}},
                               status_code=403)(scope, receive, send)
            return
        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()
        await self.app(scope, replay, send)


class TestArea:
    """The test area at /test: the same API as the service, on its own in-memory database with the five made-up
    people and the made-up lenders, where codes come back in the answers. An institution uses the test key it got
    at the documents step (X-Lender-Key) and builds against it before it is switched on. Any Fayda number other
    than the five made-up ones is refused before it reaches the service. Built on first use."""

    __test__ = False   # not a pytest class

    def __init__(self, build) -> None:
        self._build, self._app = build, None
        self._lock = __import__("threading").Lock()

    async def __call__(self, scope, receive, send) -> None:
        if self._app is None:
            with self._lock:
                if self._app is None:
                    self._app = self._build()
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        body, more = b"", True
        while more:
            message = await receive()
            body += message.get("body", b"")
            more = message.get("more_body", False)
        if any(f not in TEST_PEOPLE for f in _fins_in(body)):
            await JSONResponse({"detail": {"code": "test_people_only", "message":
                                "The test area knows only the made-up people 100000000001 to 100000000005."}},
                               status_code=403)(scope, receive, send)
            return
        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()
        await self._app(scope, replay, send)


def app_from_env() -> FastAPI:
    s = Settings.from_env()
    return create_app(demo=s.demo, db_path=s.db_path, secret=s.secret, lender_keys=s.lender_keys,
                      model=s.model, challenger=s.challenger, lenders=s.lenders, ussd_key=s.ussd_key,
                      identity=s.identity, explore_share=s.explore_share, explore_lenders=s.explore_lenders,
                      challenger2=s.challenger2, esignet=s.esignet, issuer_pem=s.issuer_pem, public_url=s.public_url,
                      holidays=s.holidays, max_checks_30_days=s.max_checks_30_days,
                      max_people_per_lender=s.max_people_per_lender, thin_file=s.thin_file,
                      alert_consents=s.alert_consents, cashflow_model=s.cashflow_model, ring_model=s.ring_model,
                      fayda_fee=s.fayda_fee, sms_gateway=s.sms_gateway, keep_closed_days=s.keep_closed_days,
                      min_age=s.min_age, audit_key=s.audit_key, seal_key=s.seal_key, audit_keep_days=s.audit_keep_days,
                      metrics_key=s.metrics_key,
                      test_area=s.demo or os.environ.get("FINLINE_TEST_AREA") == "1")


app = app_from_env()
