"""HTTP interface.

Lenders call it with their own key (header X-Lender-Key). People act for themselves after a
Fayda check. Run it locally with:

    uvicorn faydascore.api:app --reload

In demo mode (the default when run this way without FAYDASCORE_SECRET) it starts with made-up
lenders and people, and shows the one-time code on screen instead of sending it to a phone.
Settings for real use are listed in `faydascore/config.py`.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import AwareDatetime, BaseModel, Field

from .cases import CaseTracker
from .config import ROLES, Settings
from .connectors import InMemoryLender, LenderConnector
from .consent import MIN_AUDIT_KEEP_DAYS, ConsentStore
from .identity import IdentityProvider, KeyRing, MockFayda
from .onboarding import Onboarding
from .pilot import PilotLog
from .score import band_evidence, load_model
from .service import CheckResult, FaydaScoreError, FaydaScoreService
from .sessions import Sessions
from .synth import demo_people

WEB = Path(__file__).resolve().parent.parent / "web"
SESSION_MINUTES = 10
DEMO_SIGN_INS_PER_HOUR = 30   # the demo screens sign in on every click; real use keeps the stricter limit
PAGE_POLICY = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
               "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
log = logging.getLogger("faydascore")


class ConsentRequest(BaseModel):
    fin: str
    purpose: str = Field(min_length=3, max_length=200)
    days: int = Field(default=7, ge=1, le=30)
    device_id: str | None = Field(default=None, max_length=200)   # optional; only a fingerprint is kept
    phone: str | None = Field(default=None, max_length=30)        # optional; only a fingerprint is kept


class ConfirmRequest(BaseModel):
    fin: str = Field(max_length=12)
    code: str = Field(pattern=r"^[0-9]{6}$")


class MyConfirmRequest(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class DirectoryRequest(BaseModel):
    """A lender's customer list: the Fayda numbers it holds loans for, and any to take off."""
    fins: list[str] = Field(default_factory=list, max_length=50_000)
    remove: list[str] = Field(default_factory=list, max_length=50_000)


class DecisionRequest(BaseModel):
    approved: bool


class CheckRequest(BaseModel):
    fin: str
    consent_id: str
    sim_changed_days: int | None = Field(default=None, ge=0)      # from the telecom operator, where known
    amount_requested: float | None = Field(default=None, gt=0)    # sets the price tier and one warning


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
    language: str = Field(default="en", max_length=5)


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
    kind: str = "lender"


class PartnerDocuments(BaseModel):
    documents: dict[str, str]


class PartnerFile(BaseModel):
    file_text: str = Field(max_length=2_000_000)


class PartnerLive(BaseModel):
    url: str = Field(min_length=8, max_length=300)
    api_key: str = Field(min_length=1, max_length=300)   # used for this check only, never stored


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
        "lenders_asked": c.lenders_asked,
        "lenders_answered": c.lenders_answered,
        "lenders_not_reached": list(c.lenders_failed),
        "lenders_not_asked_no_list": list(c.not_asked),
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
               challenger2=None) -> FastAPI:
    """lender_keys maps each caller's secret key to "lender-id" or "lender-id:role". Keys are held
    only as hashes. lenders are the connectors that answer requests (see config.load_lenders).
    ussd_key is the key the telecom operator's menu gateway must send."""
    if not secret:
        if not demo:
            raise RuntimeError("Set FAYDASCORE_SECRET to a long private value before running outside demo mode.")
        secret = secrets.token_hex(32)
    keyring = KeyRing(secret)
    store = ConsentStore(db_path, chain_key=keyring.audit_key())
    identity = identity or MockFayda()   # FaydaPlatform once FaydaVerse issues partner credentials
    peek = getattr(identity, "peek_code", None)   # only the stand-in can show a code on screen
    service = FaydaScoreService(store, identity, keyring, model=load_model(model),
                              challenger=load_model(challenger) if challenger else None, challenger2=challenger2)
    pilot = PilotLog(store.db, salt=keyring.secret, explore_share=explore_share, explore_lenders=explore_lenders)
    sessions = Sessions(store.db, keyring, SESSION_MINUTES)
    keys: dict[str, str] = {_hash_key(k): v for k, v in (lender_keys or {}).items()}
    bad_roles = {v.partition(":")[2] for v in keys.values()} - set(ROLES) - {""}
    if bad_roles:
        raise ValueError(f"Unknown role in lender keys: {sorted(bad_roles)}. Use one of: {', '.join(ROLES)}.")
    gateway = _hash_key(ussd_key) if ussd_key else None
    cases = CaseTracker(store.db)
    onboarding = Onboarding(store.db)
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
        keys.update({_hash_key("demo-key-a"): "lender-a", _hash_key("demo-key-b"): "lender-b",
                     _hash_key("demo-key-ops"): "service:operator"})
    else:
        if isinstance(identity, MockFayda):
            log.warning("The Fayda check is still the stand-in (MockFayda). Nobody can approve a request "
                        "until identity.FaydaPlatform is connected (FAYDASCORE_IDENTITY=fayda).")
        if not keyring.in_vault:
            log.warning("The fingerprint key is held by this service. Move it to a vault (FAYDASCORE_VAULT_ADDR) "
                        "before real people's data: a stolen key and database would reveal Fayda numbers.")
        if not service.lenders:
            log.warning("No lenders are connected. Set FAYDASCORE_LENDERS to a lenders file.")
        if gateway is None:
            log.warning("The phone menu is off. Set FAYDASCORE_USSD_KEY to switch it on.")

    app = FastAPI(title="FaydaScore", version="0.10.0")
    app.state.service, app.state.pilot, app.state.identity, app.state.demo = service, pilot, identity, demo
    app.state.cases, app.state.onboarding, app.state.sessions = cases, onboarding, sessions

    @app.middleware("http")
    async def safety_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        path = request.url.path
        if path.startswith(("/v1/", "/ussd", "/demo/")):
            response.headers.setdefault("Cache-Control", "no-store")   # answers carry personal data
        if path in ("/", "/lender", "/me", "/connect"):
            response.headers.setdefault("Content-Security-Policy", PAGE_POLICY)
        return response

    def fail(exc: FaydaScoreError) -> HTTPException:
        status = {"no_consent": 403, "consent_inactive": 403, "not_a_member": 403, "locked": 403,
                  "not_allowed": 403, "bad_code": 401, "too_many": 429, "already_decided": 409,
                  "identity_failed": 503, "not_locked": 409}.get(exc.code, 400)
        return HTTPException(status, {"code": exc.code, "message": exc.message})

    def _who(x_lender_key: str) -> tuple[str, str]:
        entry = keys.get(_hash_key(x_lender_key))
        if entry is None:
            raise HTTPException(401, {"code": "bad_key", "message": "Unknown lender key."})
        lender_id, _, role = entry.partition(":")
        return lender_id, role or "manager"

    def caller(x_lender_key: str = Header(default="")) -> tuple[str, str]:
        return _who(x_lender_key)

    def lender(x_lender_key: str = Header(default="")) -> str:
        return _who(x_lender_key)[0]

    def manager(x_lender_key: str = Header(default="")) -> str:
        """Officers run checks. Only managers see money, quality reports and declare forbearance."""
        lender_id, role = _who(x_lender_key)
        if role != "manager":
            raise HTTPException(403, {"code": "role", "message": "This needs a manager's key."})
        return lender_id

    def operator(x_lender_key: str = Header(default="")) -> str:
        """The service's own staff: every case queue, retries, and audit trail upkeep."""
        lender_id, role = _who(x_lender_key)
        if role != "operator":
            raise HTTPException(403, {"code": "role", "message": "This needs a service operator's key."})
        return lender_id

    def person(authorization: str = Header(default="")) -> str:
        fin = sessions.who(authorization.removeprefix("Bearer ").strip())
        if fin is None:
            raise HTTPException(401, {"code": "no_session", "message": "Prove who you are with a Fayda check first."})
        return fin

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
                "second_challenger": service.challenger2.name if service.challenger2 else None}

    @app.get("/")
    def home():
        return FileResponse(WEB / "index.html")

    @app.get("/lender")
    def lender_screen():
        return FileResponse(WEB / "lender.html")

    @app.get("/me")
    def person_screen():
        return FileResponse(WEB / "me.html")

    @app.get("/v1/labels")
    def page_labels(page: str = "me", language: str = "en") -> dict:
        """Every label a page shows, in one language. Lines not yet written fall back to English."""
        from .i18n import labels
        if page not in ("me",):
            raise HTTPException(404, {"code": "no_page", "message": "No labels for that page."})
        return labels(page, language)

    @app.get("/v1/languages")
    def languages() -> dict:
        from .i18n import LANGUAGES, missing
        return {"languages": LANGUAGES, "still_to_translate": {k: len(v) for k, v in missing().items()}}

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
    @app.post("/v1/consents")
    def request_consent(body: ConsentRequest, lender_id: str = Depends(lender)) -> dict:
        try:
            c = service.request_consent(body.fin, lender_id, body.purpose, body.days,
                                        device_id=body.device_id, phone=body.phone)
        except FaydaScoreError as exc:
            raise fail(exc)
        from .i18n import t
        out = {"consent_id": c.id, "status": c.status, "expires_at": c.expires_at.isoformat(),
               "lender": service.lenders[lender_id].name, "purpose": c.purpose}
        message = {lang: t("message.consent", lang, lender=out["lender"], purpose=c.purpose, days=body.days,
                           code="{code}") for lang in ("en", "am")}
        if demo and peek:
            out["demo_code"] = peek(c.txn_id)  # in real use this goes to the person's phone only
            out["demo_message"] = {lang: text.replace("{code}", out["demo_code"]) for lang, text in message.items()}
        return out

    @app.post("/v1/checks")
    def run_check(body: CheckRequest, lender_id: str = Depends(lender), x_staff_id: str = Header(default="")) -> dict:
        try:
            out = _check_json(service.check(body.fin, lender_id, body.consent_id,
                                            sim_changed_days=body.sim_changed_days,
                                            amount_requested=body.amount_requested, staff=x_staff_id or None),
                              service.model)
        except FaydaScoreError as exc:
            raise fail(exc)
        out["learning_approval"] = None
        if out["band"] == "weak" and pilot.pick_for_learning(service._key(body.fin), lender_id, body.consent_id):
            out["learning_approval"] = ("Picked at random for 'approve anyway for learning', as your pilot agreement "
                                        "allows. The score is unchanged and the decision is still yours. If you approve, "
                                        "record the outcome so the score can learn from people it advised against.")
        return out

    @app.post("/v1/consents/{consent_id}/decision")
    def record_decision(consent_id: str, body: DecisionRequest, lender_id: str = Depends(lender)) -> dict:
        """Tell the service what you decided. If you refused, send the person the notice that comes back."""
        from .i18n import refusal_notice
        try:
            d = service.record_decision(consent_id, lender_id, body.approved)
        except FaydaScoreError as exc:
            raise fail(exc)
        out = {"consent_id": consent_id, "approved": d["approved"], "notice": None}
        if not d["approved"]:
            name = service.lenders[lender_id].name
            out["notice"] = {lang: refusal_notice(name, d["lowered_by"], lang) for lang in ("en", "am")}
            out["deliver"] = ("Send this notice to the person by text message in their language. "
                              "The person also sees it when they open their own record.")
        return out

    @app.get("/v1/lender/billing/{month}")
    def billing_statement(month: str, lender_id: str = Depends(manager)) -> dict:
        from .billing import statement
        full = statement(store, month)
        mine = full["lenders"].get(lender_id, {"checks_made": 0, "fees_owed": 0.0, "checks_answered": 0, "earned": 0.0, "net_to_pay": 0.0})
        return {"month": month, "lender_id": lender_id, **mine}

    @app.get("/v1/admin/quality")
    def quality(lender_id: str = Depends(manager)) -> dict:
        from .monitor import lender_quality, staff_review
        return {"lenders": lender_quality(store), "staff_to_review": [x for x in staff_review(store) if x["lender_id"] == lender_id]}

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
        except FaydaScoreError as exc:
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
        except FaydaScoreError as exc:
            raise fail(exc)
        return {"reported": True}

    @app.get("/v1/lender/disputes")
    def lender_disputes(lender_id: str = Depends(lender)) -> list[dict]:
        return store.disputes_for_lender(lender_id)

    @app.post("/v1/lender/disputes/{dispute_id}/answer")
    def lender_answer(dispute_id: str, body: DisputeAnswer, lender_id: str = Depends(lender)) -> dict:
        try:
            store.answer_dispute(dispute_id, lender_id, body.outcome, body.answer)
        except KeyError:
            raise HTTPException(404, {"code": "no_dispute", "message": "No such dispute for this lender."})
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_outcome", "message": str(exc)})
        return {"dispute_id": dispute_id, "status": body.outcome}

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
        except FaydaScoreError as exc:
            raise fail(exc)
        return {"consent_id": c.id, "status": c.status, "expires_at": c.expires_at.isoformat()}

    @app.post("/v1/me/otp")
    def me_otp(body: OtpRequest) -> dict:
        try:
            txn_id = service.request_sign_in(body.fin)
        except FaydaScoreError as exc:
            raise fail(exc)
        out = {"txn_id": txn_id}
        if demo and peek:
            out["demo_code"] = peek(txn_id)
        return out

    @app.post("/v1/me/session")
    def me_session(body: SessionRequest) -> dict:
        try:
            ok = service.verify_sign_in(body.fin, body.txn_id, body.code)
        except FaydaScoreError as exc:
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
                   "detail": {"purpose": h["detail"].get("purpose")}}   # not the silent model's score or staff ids
                  for h in history if h["event"] in ("check", "check_refused")]
        return {
            "usable": result.usable, "score": result.score, "band": result.band,
            "band_label": t(f"band.{result.band}", language) if result.band else None,
            "note": "" if result.usable else t("me.no_history", language),
            "reasons": [{"code": x.code, "points": x.points, "text": x.text_in(language),
                         "plain": reason_phrase(x.code, language, x.points)} for x in result.reasons],
            "loans": [l.to_dict() for l in loans],
            "decisions": decisions,
            "model": result.model,
            "how_to_improve": service.tips(result, language),
            "locked": service.is_locked(fin),
            "unlocks_at": service.unlock_pending(fin),
            "unlocks_at_shown": show_when(service.unlock_pending(fin), language),
            "fraud_alert_until": service.fraud_alert(fin),
            "fraud_alert_until_shown": show_when(service.fraud_alert(fin), language),
            "who_has_looked": looked,
            "consents": [h for h in history if h["event"].startswith("consent_")],
        }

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
        except FaydaScoreError as exc:
            raise fail(exc)

    @app.post("/v1/me/consents/{consent_id}/withdraw")
    def me_withdraw(consent_id: str, fin: str = Depends(person)) -> dict:
        try:
            service.withdraw_consent(consent_id, fin)
        except FaydaScoreError as exc:
            raise fail(exc)
        return {"consent_id": consent_id, "status": "revoked"}

    @app.post("/v1/me/consents/{consent_id}/confirm")
    def me_confirm(consent_id: str, body: MyConfirmRequest, fin: str = Depends(person)) -> dict:
        """The person, signed in on their own page or app, agrees to a lender's request with the Fayda code."""
        try:
            c = service.confirm_consent(consent_id, fin, body.code)
        except FaydaScoreError as exc:
            raise fail(exc)
        return {"consent_id": c.id, "status": c.status, "expires_at": c.expires_at.isoformat()}

    @app.get("/v1/me/consents")
    def me_consents(fin: str = Depends(person), language: str = "en") -> list[dict]:
        """Every lender allowed to see the record, for what and until when, with a withdraw for each."""
        from .i18n import show_when
        return [{**c, "until_shown": show_when(c["expires_at"], language)} for c in service.my_consents(fin)]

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
        menu stays off until FAYDASCORE_USSD_KEY is set. Nothing about the session is kept here."""
        from .i18n import show_date, show_when, t
        if gateway is None and not demo:
            raise HTTPException(503, {"code": "menu_off", "message": "The phone menu is not connected to a telecom operator."})
        if gateway is not None and not hmac.compare_digest(_hash_key(x_gateway_key), gateway):
            raise HTTPException(401, {"code": "bad_gateway_key", "message": "Unknown gateway key."})
        lang = body.language
        fin = body.fin
        if not fin:
            return {"reply": "END " + t("menu.no_match", lang)}
        name = lambda lender_id: getattr(service.lenders.get(lender_id), "name", lender_id)
        try:
            key = service._key(fin)
        except FaydaScoreError:
            return {"reply": "END " + t("menu.no_match", lang)}
        pending = store.pending_for(key)
        steps = [x for x in body.text.split("*") if x != ""]
        if not steps:
            if not pending:
                return {"reply": "CON " + t("menu.title", lang) + "\n" + t("menu.no_request", lang)}
            c = pending[0]
            return {"reply": "CON " + t("menu.ask", lang, lender=name(c.lender_id), purpose=c.purpose)}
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
            except FaydaScoreError as exc:
                key = {"identity_failed": "menu.try_later", "too_many": "menu.too_many"}.get(exc.code, "menu.bad_code")
                return {"reply": "END " + t(key, lang)}
            return {"reply": "END " + t("menu.unlock_wait", lang, when=show_when(at, lang))}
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
            except FaydaScoreError as exc:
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
        except FaydaScoreError as exc:
            raise fail(exc)
        except ValueError as exc:
            raise HTTPException(400, {"code": "bad_case", "message": str(exc)})

    @app.post("/v1/cases/{case_id}")
    def case_update(case_id: str, body: CaseUpdate, who: tuple[str, str] = Depends(caller)) -> dict:
        try:
            if body.outcome:
                return cases.close(case_id, body.outcome, body.channel, body.note, opened_by=case_scope(who))
            return cases.note(case_id, body.channel, body.note or "Update", opened_by=case_scope(who))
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
        return _partner_call(onboarding.run_conformance, pid, body.file_text)

    @app.post("/v1/partners/{pid}/live-check")
    def partner_live_check(pid: str, body: PartnerLive) -> dict:
        """Call the lender's own HTTPS address for the five test people and check every answer."""
        return _partner_call(lambda: onboarding.run_live_check(pid, body.url, body.api_key, allow_local=demo))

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
        except FaydaScoreError as exc:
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

    @app.get("/v1/pilot/metrics")
    def pilot_metrics(lender_id: str = Depends(lender)) -> dict:
        return pilot.metrics()

    return app


def app_from_env() -> FastAPI:
    s = Settings.from_env()
    return create_app(demo=s.demo, db_path=s.db_path, secret=s.secret, lender_keys=s.lender_keys,
                      model=s.model, challenger=s.challenger, lenders=s.lenders, ussd_key=s.ussd_key,
                      identity=s.identity, explore_share=s.explore_share, explore_lenders=s.explore_lenders,
                      challenger2=s.challenger2)


app = app_from_env()
