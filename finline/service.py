"""The FINline service: ties consent, lender connectors and the score together.

Rules it enforces:
  1. No check without an active consent for that person and that lender.
  2. A lender can ask only if it also answers (it must have a connector of its own).
  3. Loan details are fetched, scored and discarded. Only the result is returned, and only
     the result (band, score, reason codes) is written to the audit trail. No copy of anyone's
     loan history is kept.
  4. The score advises. It never returns "approve" or "reject".
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from .connectors import LenderConnector
from .consent import REPEAT_CHECKS_PER_30_DAYS, REPEAT_MAX_CHECKS, Consent, ConsentStore
from .fayda import FaydaError
from .identity import IdentityProvider, KeyRing, valid_fin
from .models import Loan
from .monitor import Signal, record_signals, request_signals
from .network import Network
from . import consent_record, policy
from .billing import price_for
from .monitor import amount_signal
from .score import PointsTable, ScoreModel, ScoreResult


class FinlineError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message

    def __reduce__(self):   # so the error survives being passed between processes (several servers, job pools)
        return (FinlineError, (self.code, self.message))


@dataclass(frozen=True)
class CheckResult:
    result: ScoreResult
    lenders_asked: int
    lenders_answered: int
    lenders_failed: tuple[str, ...]
    oldest_data_as_of: date | None
    signals: tuple[Signal, ...] = ()
    left_out: dict | None = None
    not_asked: tuple[str, ...] = ()     # connected lenders never asked, because they have sent no customer list
    thin_file: bool = False             # scored by the thin-file model: the record was too short for the main one
    payments: dict | None = None        # the regular-payments view, when the consent includes it (payments.py)


FORBEARANCE_SCHEMA = """
CREATE TABLE IF NOT EXISTS forbearance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_day TEXT NOT NULL,
    end_day TEXT NOT NULL,
    label TEXT NOT NULL,
    lenders TEXT NOT NULL,
    declared_by TEXT,
    declared_at TEXT NOT NULL
);
"""


class FinlineService:
    MAX_REQUESTS_PER_PERSON_PER_HOUR = 5   # stops a lender or a fraudster flooding someone's phone
    MAX_SIGN_INS_PER_PERSON_PER_HOUR = 5   # the same, for codes a person asks for to see their own record
    MAX_CHECKS_PER_LENDER_PER_HOUR = 2000
    MAX_OPEN_DISPUTES = 5                  # disputed loans leave the score; a cap stops disputing a whole record away
    MAX_CHECKS_PER_CONSENT = 3             # one application needs a check, perhaps a second after the person adds a loan; not a month of watching
    MAX_CHECKS_PER_LENDER_30_DAYS: int | None = None   # a pilot's limit (sandbox test plan); off unless set
    MAX_PEOPLE_PER_LENDER: int | None = None           # a pilot's limit on how many people take part; off unless set
    ALERT_CONSENTS = False                 # year-long alert consents: off until a lawyer confirms them (FINLINE_ALERT_CONSENTS)
    REPEAT_CONSENTS = True                 # six-month repeat-borrowing consents; a pilot sprint can switch them off

    ALERTS = {
        "LATE_ELSEWHERE_30": "More than 30 days late on a loan with another lender.",
        "NEW_LOANS_ELSEWHERE_3": "Three or more new loans with other lenders in the last 90 days.",
        "ENDED_BADLY_ELSEWHERE": "A loan with another lender was written off or sent to collections.",
    }
    MAX_VIEWS_PER_PERSON_PER_HOUR = 60     # a person's own view asks every lender, so it is limited too
    FETCH_SECONDS = 8.0                    # lenders are asked at the same time; slower ones count as not reached

    # Tables whose rows are moved to the newest key version when the person is next seen.
    # The audit trail is not among them: it is never rewritten, and is searched under every version.
    PERSON_TABLES = ("consents", "disputes", "freezes", "fraud_alerts", "directory", "links", "fraud_reports", "cases",
                     "applications", "credentials", "languages")

    def __init__(self, store: ConsentStore, identity: IdentityProvider, secret: "str | dict[int, str] | KeyRing",
                 model: ScoreModel | None = None, challenger: ScoreModel | None = None,
                 challenger2: ScoreModel | None = None) -> None:
        self.store, self.identity = store, identity
        self.keyring = KeyRing(secret)
        from .identity_share import IdentityShares
        self.shares = IdentityShares(store.db, self.keyring.secret)
        self._fresh: set[str] = set()   # people already moved to the newest key in this process
        self.lenders: dict[str, LenderConnector] = {}
        self.providers: dict = {}   # payment providers: they answer, never ask (payments.py)
        self.model: ScoreModel = model or PointsTable()      # the model lenders see ("champion")
        self.challenger = challenger                          # scored silently and logged, never shown
        # Thin files: the points table needs three instalments due, but most telebirr loans are repaid in one
        # payment. Where the main model cannot score, a model that can score from one payment answers instead
        # (the fitted scorecard), clearly marked. The FaydaVerse brief's first measure counts exactly these people.
        self.thin_file_model = (challenger if challenger is not None and getattr(challenger, "min_due_instalments", 99)
                                < getattr(self.model, "min_due_instalments", 0) else None)
        self.challenger2 = challenger2                        # a second silent one (the 28-fact model), off by default
        from .cashflow_score import CashflowPoints
        self.cashflow_model = CashflowPoints()                # or FittedCashflow, from FINLINE_CASHFLOW_MODEL
        self.network = Network(store.db, self.keyring)
        store.db.executescript(FORBEARANCE_SCHEMA)
        self._pool = ThreadPoolExecutor(max_workers=16, thread_name_prefix="lender-fetch")
        store.db.execute("CREATE TABLE IF NOT EXISTS directory (fin_key TEXT, lender_id TEXT, PRIMARY KEY (fin_key, lender_id))")
        store.db.execute("CREATE TABLE IF NOT EXISTS directory_lenders (lender_id TEXT PRIMARY KEY, updated_at TEXT NOT NULL)")
        store.db.execute("CREATE TABLE IF NOT EXISTS retries (consent_id TEXT, lender_id TEXT, since TEXT, "
                         "PRIMARY KEY (consent_id, lender_id))")

    def register_provider(self, provider) -> None:
        """A payment provider (utility, Equb, SACCO, school): it answers under consents that include
        regular payments, and never asks (payments.py)."""
        self.providers[provider.provider_id] = provider

    def _payments(self, fin: str, day: date, months: int) -> dict:
        from .payments import summarise
        asked = [(pid, self._pool.submit(p.fetch, fin)) for pid, p in self.providers.items()]
        deadline, accounts, failed = time.monotonic() + self.FETCH_SECONDS, [], []
        for pid, answer in asked:
            try:
                accounts.extend(answer.result(timeout=max(0.0, deadline - time.monotonic())))
            except Exception:   # one provider being down must not block the answer
                failed.append(pid)
        view = summarise(accounts, day, consent_record.window_start(day, months),
                         {pid: p.name for pid, p in self.providers.items()})
        return {**view, "providers_asked": len(asked), "providers_failed": failed}

    def register_lender(self, connector: LenderConnector) -> None:
        self.lenders[connector.lender_id] = connector
        known = getattr(connector, "_loans", None)      # file and in-memory lenders know their people up front
        if isinstance(known, dict):
            self.publish_directory(connector.lender_id, list(known))

    def publish_directory(self, lender_id: str, fins: list[str], remove: list[str] = ()) -> dict:
        """A lender tells the service WHOSE records it holds (never what is in them), as Fayda
        numbers that are turned into fingerprints on arrival. A lender is asked about a person
        only if its list names them: a lender that sends no list is never asked, so no lender
        learns the Fayda number of someone who is not its customer. At national scale this also
        stops every check from going to every lender in the country."""
        valid = [f.strip() for f in fins if valid_fin(f.strip())]
        gone = [f.strip() for f in remove if valid_fin(f.strip())]
        keys = self.keyring.fingerprints(valid)   # one batch, so a vault is asked once per thousand people
        with self.store.db.transaction():
            self.store.db.executemany("INSERT INTO directory VALUES (?,?) ON CONFLICT DO NOTHING", [(k, lender_id) for k in keys])
            for fin in gone:                      # under every key version, so an old fingerprint goes too
                for k in self.keyring.all_keys(fin):
                    self.store.db.execute("DELETE FROM directory WHERE fin_key = ? AND lender_id = ?", (k, lender_id))
            self.store.db.execute("INSERT INTO directory_lenders VALUES (?, ?) ON CONFLICT (lender_id) DO UPDATE SET "
                                  "updated_at = excluded.updated_at", (lender_id, datetime.now(timezone.utc).isoformat()))
        return {"added": len(keys), "removed": len(gone), "ignored": len(fins) + len(remove) - len(valid) - len(gone)}

    def _listed_lenders(self) -> set[str]:
        return {r["lender_id"] for r in self.store.db.execute("SELECT lender_id FROM directory_lenders")}

    def _key(self, fin: str) -> str:
        if not valid_fin(fin):
            raise FinlineError("bad_fin", "A Fayda number is 12 digits.")
        key = self.keyring.key(fin)
        if self.keyring.rotated and key not in self._fresh:
            self._move_to_newest_key(fin, key)
        return key

    def _keys(self, fin: str) -> list[str]:
        """The person's fingerprint under every key version, for searching the audit trail."""
        self._key(fin)
        return self.keyring.all_keys(fin)

    def _move_to_newest_key(self, fin: str, key: str) -> None:
        old = self.keyring.old_keys(fin)
        present = self.store.db.tables()
        with self.store.db.transaction():
            for table in self.PERSON_TABLES:
                if table in present:
                    self.store.db.move_key(table, "fin_key", key, old)
        self.network.invalidate()          # the ring index holds fingerprints under the old key
        if len(self._fresh) > 100_000:
            self._fresh.clear()
        self._fresh.add(key)

    def rows_on_old_keys(self) -> dict:
        """How many rows still use an older key version. Remove an old version only when 'records' is 0."""
        prefix = self.keyring.current_prefix()
        if prefix is None:
            return {"records": 0, "audit": 0}
        present = self.store.db.tables()
        count = lambda table: self.store.db.execute(
            f"SELECT COUNT(*) AS n FROM {table} WHERE fin_key IS NOT NULL AND fin_key NOT LIKE ?", (prefix + "%",)).fetchone()["n"]
        return {"records": sum(count(t) for t in self.PERSON_TABLES if t in present), "audit": count("audit")}

    # ---- forbearance: kept in the database, so a restart does not change anyone's score ----
    @property
    def forbearance(self) -> tuple[policy.Forbearance, ...]:
        return tuple(policy.Forbearance(date.fromisoformat(r["start_day"]), date.fromisoformat(r["end_day"]),
                                        r["label"], tuple(json.loads(r["lenders"])))
                     for r in self.store.db.execute("SELECT * FROM forbearance ORDER BY id"))

    def declare_forbearance(self, period: policy.Forbearance, declared_by: str, *, service_staff: bool = False) -> int:
        """A lender may declare a period only for its own loans. A period for every lender, or
        for other lenders, changes everyone's scores, so only the service's own staff may declare it."""
        if period.end < period.start:
            raise FinlineError("bad_dates", "The end is before the start.")
        if not service_staff and period.lenders != (declared_by,):
            raise FinlineError("not_allowed", "A lender can declare a period only for its own loans.")
        with self.store.db.transaction():
            self.store.db.execute(
                "INSERT INTO forbearance (start_day, end_day, label, lenders, declared_by, declared_at) VALUES (?,?,?,?,?,?)",
                (period.start.isoformat(), period.end.isoformat(), period.label, json.dumps(list(period.lenders)),
                 declared_by, datetime.now(timezone.utc).isoformat()))
            self.store.log("forbearance_declared", lender_id=declared_by,
                           detail={"start": period.start.isoformat(), "end": period.end.isoformat(),
                                   "label": period.label, "lenders": list(period.lenders) or "all"})
        return len(self.forbearance)

    def _require_member(self, lender_id: str) -> None:
        if lender_id not in self.lenders:
            raise FinlineError("not_a_member", "Only lenders that also answer requests may ask.")

    # ---- consent -------------------------------------------------------------------
    def request_consent(self, fin: str, lender_id: str, purpose: str, days: int = 7, *,
                        device_id: str | None = None, phone: str | None = None, kind: str = "application",
                        history_months: int = consent_record.DEFAULT_HISTORY_MONTHS, max_checks: int | None = None,
                        identity_fields: tuple[str, ...] = (), extra_data: tuple[str, ...] = ()) -> Consent:
        self._require_member(lender_id)
        key = self._key(fin)
        if kind == "repeat" and not self.REPEAT_CONSENTS:
            raise FinlineError("repeat_off", "Repeat-borrowing consents are not switched on in this pilot sprint.")
        if kind == "alerts" and not self.ALERT_CONSENTS:
            raise FinlineError("alerts_off", "Alert consents are switched off until a lawyer has confirmed them.")
        if kind in ("alerts", "repeat"):   # only for a lender the person already borrows from
            keys = self.keyring.all_keys(fin)
            holds = self.store.db.execute(f"SELECT 1 FROM directory WHERE lender_id = ? AND fin_key IN ({', '.join('?' * len(keys))})",
                                          (lender_id, *keys)).fetchone()
            if holds is None:
                raise FinlineError("not_a_customer", "Only a lender that already lends to this person can ask for alerts."
                                   if kind == "alerts" else
                                   "Only a lender this person already borrows from can ask to look before each new loan.")
        if self.store.is_frozen(key):
            self.store.log("consent_blocked_locked", fin_key=key, lender_id=lender_id)
            raise FinlineError("locked", "This person has locked their record. They must unlock it first.")
        if self.MAX_PEOPLE_PER_LENDER is not None:
            known = self.store.db.execute("SELECT 1 FROM consents WHERE lender_id = ? AND fin_key IN ({}) LIMIT 1".format(
                ", ".join("?" * len(self.keyring.all_keys(fin)))), (lender_id, *self.keyring.all_keys(fin))).fetchone()
            people = self.store.db.execute("SELECT COUNT(DISTINCT fin_key) AS n FROM consents WHERE lender_id = ?",
                                           (lender_id,)).fetchone()["n"]
            if known is None and people >= self.MAX_PEOPLE_PER_LENDER:
                raise FinlineError("pilot_full", f"This lender's pilot is full: {self.MAX_PEOPLE_PER_LENDER} people.")
        self._within_limit("code_sent_for_consent", fin, self.MAX_REQUESTS_PER_PERSON_PER_HOUR,
                           "Too many requests for this person in the last hour. Try later.", lender_id=lender_id)
        self.network.observe(key, device_id=device_id, phone=phone)
        txn_id = self._ask_fayda(self.identity.request_otp, fin)
        try:
            if kind == "repeat":   # up to 4 checks for each month the consent runs
                cap = min(REPEAT_MAX_CHECKS, REPEAT_CHECKS_PER_30_DAYS * -(-days // 30))
                return self.store.start(key, lender_id, purpose, txn_id, days, kind, history_months=history_months,
                                        max_checks=min(max_checks or cap, cap), identity_fields=tuple(identity_fields),
                                        max_checks_cap=cap, extra_data=tuple(extra_data))
            return self.store.start(key, lender_id, purpose, txn_id, days, kind, history_months=history_months,
                                    max_checks=max_checks or self.MAX_CHECKS_PER_CONSENT,
                                    identity_fields=tuple(identity_fields), max_checks_cap=self.MAX_CHECKS_PER_CONSENT,
                                    extra_data=tuple(extra_data))
        except ValueError as exc:
            raise FinlineError("bad_consent", str(exc)) from exc

    def confirm_consent(self, consent_id: str, fin: str, code: str | None, *, fayda_sign_in: bool = False,
                        details: dict | None = None) -> Consent:
        """The person agrees, with the Fayda code sent for this request. fayda_sign_in=True instead
        means the person signed in on Fayda's own page moments ago (the API checks how recently),
        which is itself a Fayda check, so no second code is asked for."""
        keys = self._keys(fin)
        consent = self.store.get(consent_id)
        if consent is None or consent.fin_key not in keys:
            raise FinlineError("no_consent", "No such consent request for this person.")
        if consent.status != "pending":
            raise FinlineError("consent_state", f"This consent is already {consent.status}.")
        if not fayda_sign_in and not (code and self._ask_fayda(self.identity.verify_otp, fin, consent.txn_id, code)):
            self.store.log("consent_check_failed", fin_key=consent.fin_key, lender_id=consent.lender_id,
                           consent_id=consent.id)
            raise FinlineError("bad_code", "The code did not match.")
        self.store.activate(consent, how="fayda_sign_in" if fayda_sign_in else "code")
        if consent.identity_fields:   # the lender's form, filled from Fayda (identity_share.py)
            source = "fayda_sign_in" if details is not None else "fayda"
            if details is None:
                ask = getattr(self.identity, "details", None)
                details = ask(fin, consent.identity_fields) if ask else {}
            given = self.shares.put(consent, details or {}, source)
            self.store.log("identity_ready", fin_key=consent.fin_key, lender_id=consent.lender_id, consent_id=consent.id,
                           detail={"fields": given, "asked": list(consent.identity_fields)})
        return self.store.get(consent_id)  # type: ignore[return-value]

    def withdraw_consent(self, consent_id: str, fin: str) -> None:
        keys = self._keys(fin)
        consent = self.store.get(consent_id)
        if consent is None or consent.fin_key not in keys:
            raise FinlineError("no_consent", "No such consent for this person.")
        self.store.revoke(consent)
        self.shares.drop(consent.id)   # Fayda details the lender has not collected yet are deleted at once

    # ---- the check -----------------------------------------------------------------
    @staticmethod
    def _timed(fetch, fin: str) -> tuple[list[Loan], int]:
        """One lender's answer and how long it took, in milliseconds (for the per-lender report)."""
        start = time.monotonic()
        found = fetch(fin)
        return found, round((time.monotonic() - start) * 1000)

    def _collect(self, fin: str, skip: str | None) -> tuple[list[Loan], int, list[str], date | None, list[str], dict]:
        loans: list[Loan] = []
        failed: list[str] = []
        oldest: date | None = None
        keys = self._keys(fin)
        marks = ", ".join("?" * len(keys))
        holders = {r["lender_id"] for r in self.store.db.execute(
            f"SELECT lender_id FROM directory WHERE fin_key IN ({marks})", keys)}
        listed = self._listed_lenders()
        others = [(lender_id, connector) for lender_id, connector in self.lenders.items()
                  if lender_id != skip]   # the asking lender already knows its own records
        targets = [(lender_id, connector) for lender_id, connector in others if lender_id in holders]
        not_asked = sorted(lender_id for lender_id, _ in others if lender_id not in listed)
        # Every lender is asked at once, with one shared time limit, so a slow lender delays the answer
        # by at most FETCH_SECONDS however many lenders there are.
        asked = [(lender_id, connector, self._pool.submit(self._timed, connector.fetch, fin)) for lender_id, connector in targets]
        deadline = time.monotonic() + self.FETCH_SECONDS
        answer_ms: dict[str, int] = {}
        for lender_id, connector, answer in asked:
            try:
                found, answer_ms[lender_id] = answer.result(timeout=max(0.0, deadline - time.monotonic()))
                loans.extend(found)
                fresh = connector.fresh_as_of()
                if fresh is not None and (oldest is None or fresh < oldest):
                    oldest = fresh
            except Exception:  # one lender being down or slow must not block the answer from the others
                failed.append(lender_id)
        return loans, len(asked), failed, oldest, not_asked, answer_ms

    def check(self, fin: str, lender_id: str, consent_id: str, as_of: date | None = None, *,
              sim_changed_days: int | None = None, amount_requested: float | None = None,
              staff: str | None = None) -> CheckResult:
        key, consent = self._usable_consent(fin, lender_id, consent_id, staff)

        with self.store.db.transaction():   # reserve the check first, so checks sent together cannot pass the caps
            if self.store.count_recent("check_started", lender_id=lender_id) >= self.MAX_CHECKS_PER_LENDER_PER_HOUR:
                raise FinlineError("too_many", "This lender has reached its hourly limit of checks.")
            if (self.MAX_CHECKS_PER_LENDER_30_DAYS is not None and self.store.count_recent(
                    "check_started", lender_id=lender_id, minutes=30 * 24 * 60) >= self.MAX_CHECKS_PER_LENDER_30_DAYS):
                raise FinlineError("too_many", "This lender has reached its pilot limit of checks for 30 days.")
            if self.checks_used(consent) >= consent.max_checks:   # what the person agreed to, in the consent record
                raise FinlineError("consent_used_up", f"This consent allows {consent.max_checks} checks. "
                                      "Ask the person again.")
            if consent.kind == "repeat":
                if self.store.is_frozen(key):   # a lock stops repeat checks at once: the basic-phone way to stop it
                    self.store.log("check_refused", fin_key=key, lender_id=lender_id, consent_id=consent.id,
                                   detail={"why": "record locked"})
                    raise FinlineError("locked", "This person has locked their record. Repeat checks are stopped.")
                since = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
                recent = self.store.db.execute("SELECT COUNT(*) AS n FROM audit WHERE event = 'check_started' "
                                               "AND consent_id = ? AND ts >= ?", (consent.id, since)).fetchone()["n"]
                if recent >= REPEAT_CHECKS_PER_30_DAYS:
                    raise FinlineError("repeat_limit", f"A repeat consent allows {REPEAT_CHECKS_PER_30_DAYS} checks "
                                       "in any 30 days.")
            self.store.log("check_started", lender_id=lender_id, consent_id=consent.id)
        return self._run_check(fin, key, consent, lender_id, as_of, sim_changed_days, amount_requested, staff)

    def _usable_consent(self, fin: str, lender_id: str, consent_id: str, staff: str | None = None,
                        kind: str = "application") -> tuple[str, Consent]:
        """The person's active consent for this lender, or a refusal that is written to the audit trail."""
        self._require_member(lender_id)
        key = self._key(fin)
        consent = self.store.get(consent_id)
        if consent is None or consent.fin_key not in self.keyring.all_keys(fin) or consent.lender_id != lender_id:
            self.store.log("check_refused", fin_key=key, lender_id=lender_id,
                           detail={"why": "no matching consent", "staff": staff})
            raise FinlineError("no_consent", "There is no consent from this person for this lender.")
        if not consent.is_active():
            self.store.log("check_refused", fin_key=key, lender_id=lender_id, consent_id=consent.id,
                           detail={"why": f"consent is {consent.status} or expired"})
            raise FinlineError("consent_inactive", "The consent is not active. Ask the person again.")
        if consent.kind != kind and not (kind == "application" and consent.kind == "repeat"):
            self.store.log("check_refused", fin_key=key, lender_id=lender_id, consent_id=consent.id,
                           detail={"why": f"a {consent.kind} consent cannot be used for this"})
            raise FinlineError("wrong_consent", "An alert consent gives yes/no alerts only, never a check."
                                  if consent.kind == "alerts" else
                                  "This consent is for one application. Alerts need a separate alert consent.")
        return key, consent

    def alert_check(self, fin: str, lender_id: str, consent_id: str, as_of: date | None = None) -> dict:
        """Under an alert consent: has the person fallen behind with another lender? Yes/no alerts only,
        never the score or any loan. At most once a day per consent. The lender sends the Fayda number it
        already holds, so FINline never has to keep it."""
        key, consent = self._usable_consent(fin, lender_id, consent_id, kind="alerts")
        with self.store.db.transaction():
            recent = self.store.db.execute("SELECT checked_at FROM alert_state WHERE consent_id = ?", (consent.id,)).fetchone()
            if recent and datetime.fromisoformat(recent["checked_at"]) > datetime.now(timezone.utc) - timedelta(hours=23):
                raise FinlineError("too_many", "Alerts can be checked once a day.")
        loans, *_ = self._collect(fin, skip=lender_id)
        day = as_of or date.today()
        loans = [l for l in loans if consent_record.in_window(l, day, consent.history_months)]
        disputed = {(r["lender_id"], r["loan_id"]) for r in self.store.db.execute(
            "SELECT lender_id, loan_id FROM disputes WHERE fin_key = ? AND status = 'open'", (key,))}
        counted, _ = policy.apply(loans, day, self.forbearance, disputed)
        own = [l for l in counted if l.own and l.opened <= day]
        now_codes = []
        if any(l.is_open(day) and l.currently_overdue_days(day) > 30 for l in own):
            now_codes.append("LATE_ELSEWHERE_30")
        if sum(1 for l in own if (day - l.opened).days <= 90) >= 3:
            now_codes.append("NEW_LOANS_ELSEWHERE_3")
        if any(l.status in ("written_off", "in_collection") for l in own):
            now_codes.append("ENDED_BADLY_ELSEWHERE")
        before = set(json.loads(recent["codes"])) if recent else set()
        new = [c for c in now_codes if c not in before]
        checked = datetime.now(timezone.utc).isoformat()
        with self.store.db.transaction():
            self.store.db.execute("INSERT INTO alert_state VALUES (?,?,?) ON CONFLICT (consent_id) DO UPDATE SET "
                                  "codes = excluded.codes, checked_at = excluded.checked_at",
                                  (consent.id, json.dumps(now_codes), checked))
            self.store.log("alert_checked", fin_key=key, lender_id=lender_id, consent_id=consent.id,
                           detail={"alerts": now_codes, "new": new})
        describe = lambda codes: [{"code": c, "text": self.ALERTS[c]} for c in codes]
        return {"consent_id": consent.id, "alerts_now": describe(now_codes), "new_since_last_check": describe(new),
                "checked_at": checked,
                "note": ("Yes/no alerts only. The person sees every alert check. Use them to look after this loan, "
                         "never for unsolicited offers of credit (FCP/01/2020 Art. 5.3.8).")}

    def _run_check(self, fin, key, consent, lender_id, as_of, sim_changed_days, amount_requested, staff) -> CheckResult:
        loans, asked, failed, oldest, not_asked, answer_ms = self._collect(fin, skip=lender_id)
        day = as_of or date.today()
        # Only the history the person agreed to share (consent_record.in_window): debts still owed always count
        loans = [l for l in loans if consent_record.in_window(l, day, consent.history_months)]
        answered_by = sorted({l.lender_id for l in loans})
        disputed = {(r["lender_id"], r["loan_id"]) for r in self.store.db.execute(
            "SELECT lender_id, loan_id FROM disputes WHERE fin_key = ? AND status = 'open'", (key,))}
        loans, left_out = policy.apply(loans, day, self.forbearance, disputed)
        result, thin = self._score(loans, day)
        detail = {"usable": result.usable, "band": result.band, "score": result.score, "model": result.model,
                  "reasons": [{"code": x.code, "points": x.points} for x in result.reasons],
                  "purpose": consent.purpose, "lenders_answered": asked - len(failed), "answered_by": answered_by,
                  "answer_ms": answer_ms, "lenders_failed": sorted(failed),   # per-lender speed and misses (monitor.lender_answers)
                  "price": price_for(amount_requested), "staff": staff, "left_out": left_out,
                  "history_months": consent.history_months}
        payments = self._payments(fin, day, consent.history_months) if "regular_payments" in consent.extra_data else None
        if payments is not None:   # counts only, never amounts or account numbers
            detail["payments"] = {"due": payments["due"], "on_time": payments["on_time"],
                                  "kinds": [k["kind"] for k in payments["kinds"]]}
        for slot, silent in (("challenger", self.challenger), ("challenger2", self.challenger2)):
            if silent is None:
                continue
            try:   # a silent model failing must never block a lender's check
                other = silent.score(loans, day)
                detail[slot] = {"model": other.model, "usable": other.usable, "band": other.band, "score": other.score}
            except Exception as exc:
                detail[slot] = {"model": getattr(silent, "name", "?"), "error": type(exc).__name__}
        with self.store.db.transaction():
            self.store.log("check", fin_key=key, lender_id=lender_id, consent_id=consent.id, detail=detail)
            self.store.db.execute("DELETE FROM retries WHERE consent_id = ?", (consent.id,))
            for missed in failed:
                self.store.db.execute("INSERT INTO retries VALUES (?,?,?) ON CONFLICT DO NOTHING",
                                      (consent.id, missed, datetime.now(timezone.utc).isoformat()))
        alert = [Signal("FRAUD_ALERT", "warning", "The person has set a fraud alert. Confirm it is really them "
                        "in another way before lending, even though the code was right.")] if self.store.alert_until(key) else []
        if self.store.unlocked_recently(key):
            alert.append(Signal("RECENT_UNLOCK", "warning", "The person unlocked their record in the last 7 days. "
                                "Confirm it is really them in another way before lending."))
        signals = tuple(alert + request_signals(self.store, self.keyring.all_keys(fin)) + record_signals(loans, day)
                        + self.network.signals(key, sim_changed_days=sim_changed_days)
                        + amount_signal(result.facts.get("largest_loan_repaid", 0.0), amount_requested))
        return CheckResult(result, asked, asked - len(failed), tuple(failed), oldest, signals, left_out, tuple(not_asked), thin,
                           payments)

    def _score(self, loans: list[Loan], day: date):
        result = self.model.score(loans, day)
        if not result.usable and self.thin_file_model is not None:
            other = self.thin_file_model.score(loans, day)
            if other.usable:
                return other, True
        return result, False

    MAX_CASHFLOW_PER_LENDER_PER_HOUR = 2000

    def cashflow_view(self, fin: str, lender_id: str, consent_id: str, rows: list[dict], as_of: date | None = None) -> dict:
        """A statement the person gave the lender, summarised under the same consent as the check.
        Separate from the score, and never stored: only the number of transactions and the label
        go into the audit trail."""
        from . import cashflow
        key, consent = self._usable_consent(fin, lender_id, consent_id)
        try:
            txns = cashflow.parse(rows)
        except ValueError as exc:
            raise FinlineError("bad_statement", str(exc)) from exc
        with self.store.db.transaction():
            if self.store.count_recent("cashflow_viewed", lender_id=lender_id) >= self.MAX_CASHFLOW_PER_LENDER_PER_HOUR:
                raise FinlineError("too_many", "This lender has reached its hourly limit of cash-flow views.")
            f = cashflow.facts(txns, as_of or date.today())
            v = cashflow.view(f)
            self.store.log("cashflow_viewed", fin_key=key, lender_id=lender_id, consent_id=consent.id,
                           detail={"transactions": f["transactions"], "label": v["label"]})
        return {"facts": f, "view": v, "cashflow_score": self.cashflow_model.score(f),
                "note": "A separate view. It never changes the repayment score. The statement was not kept."}

    def record_decision(self, consent_id: str, lender_id: str, approved: bool, bureau: str | None = None) -> dict:
        """The lender says what it decided after a check. A refusal comes back with the score
        reasons that lowered the score, so the lender can tell the person why, and the person
        sees the same in their own record."""
        consent = self.store.get(consent_id)
        if consent is None or consent.lender_id != lender_id:
            raise FinlineError("no_consent", "There is no consent from this person for this lender.")
        rows = self.store.db.execute("SELECT event, detail FROM audit WHERE consent_id = ? AND lender_id = ? "
                                     "AND event IN ('check', 'decision') ORDER BY seq", (consent_id, lender_id)).fetchall()
        checks = [json.loads(r["detail"]) for r in rows if r["event"] == "check"]
        if not checks:
            raise FinlineError("no_check", "Record a decision only after a check.")
        if any(r["event"] == "decision" for r in rows):
            raise FinlineError("already_decided", "A decision is already recorded for this consent.")
        lowered = [] if approved else [x["code"] for x in checks[-1].get("reasons", []) if x["points"] < 0]
        detail = {"approved": approved, "lowered_by": lowered}
        if bureau is not None:   # whether the applicant has a record at the National Bank's bureau; never its contents
            detail["bureau"] = bureau
        self.store.log("decision", fin_key=consent.fin_key, lender_id=lender_id, consent_id=consent_id, detail=detail)
        return {"approved": approved, "lowered_by": lowered}

    def inclusion(self, lender_id: str, days: int = 90) -> dict:
        """The pilot's aim, for one lender: of its decisions, how many were for people with no record at the
        National Bank's bureau, and how many of those it approved."""
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        rows = [json.loads(r["detail"]) for r in self.store.db.execute(
            "SELECT detail FROM audit WHERE event = 'decision' AND lender_id = ? AND ts >= ?", (lender_id, since))]
        said = [d for d in rows if d.get("bureau") in ("no_record", "has_record")]
        none = [d for d in said if d["bureau"] == "no_record"]
        return {"days": days, "decisions": len(rows), "bureau_checked": len(said),
                "no_bureau_record": len(none), "approved_with_no_bureau_record": sum(1 for d in none if d.get("approved")),
                "not_checked": sum(1 for d in rows if d.get("bureau") == "not_checked")}

    # ---- what a person can do for themselves ----------------------------------------
    def request_sign_in(self, fin: str) -> str:
        """Send a one-time code so a person can see their own record. Limited per hour, so nobody
        can flood a person's phone with codes."""
        self._within_limit("sign_in_code_sent", fin, self.MAX_SIGN_INS_PER_PERSON_PER_HOUR,
                           "Too many codes were asked for in the last hour. Try later.")
        return self._ask_fayda(self.identity.request_otp, fin)

    def _within_limit(self, event: str, fin: str, limit: int, message: str, lender_id: str | None = None) -> None:
        """Count and record in one locked step, so requests sent at the same moment cannot all pass."""
        keys = self._keys(fin)
        with self.store.db.transaction():
            if self.store.count_recent(event, fin_key=keys) >= limit:
                raise FinlineError("too_many", message)
            self.store.log(event, fin_key=keys[0], lender_id=lender_id)

    def verify_sign_in(self, fin: str, txn_id: str, code: str) -> bool:
        return self._ask_fayda(self.identity.verify_otp, fin, txn_id, code)

    @staticmethod
    def _ask_fayda(call, *args):
        """Fayda being down is not the person's fault and must not count as a wrong code."""
        try:
            return call(*args)
        except FaydaError as exc:
            raise FinlineError("identity_failed", "The Fayda check is not answering. Please try again shortly.") from exc

    def my_record(self, fin: str, as_of: date | None = None) -> tuple[ScoreResult, list[Loan], list[dict]]:
        """The person's own view: their score, their loans, and who has looked. Caller must
        already have proved who they are with a Fayda check."""
        key = self._key(fin)
        self._within_limit("self_view", fin, self.MAX_VIEWS_PER_PERSON_PER_HOUR,
                           "Too many views of this record in the last hour. Try later.")
        loans, *_ = self._collect(fin, skip=None)
        day = as_of or date.today()
        disputed = {(r["lender_id"], r["loan_id"]) for r in self.store.db.execute(
            "SELECT lender_id, loan_id FROM disputes WHERE fin_key = ? AND status = 'open'", (key,))}
        counted, _ = policy.apply(loans, day, self.forbearance, disputed)
        return self._score(counted, day)[0], loans, self.store.history_for(self.keyring.all_keys(fin))

    def retry_missed(self) -> list[dict]:
        """Try again every lender that did not answer an earlier check. Run this on a timer.
        Returns the checks worth re-running, so the asking lender can be told."""
        ready = []
        for r in self.store.db.execute("SELECT consent_id, lender_id FROM retries").fetchall():
            consent = self.store.get(r["consent_id"])
            connector = self.lenders.get(r["lender_id"])
            if consent is None or not consent.is_active() or connector is None:
                self.store.db.execute("DELETE FROM retries WHERE consent_id = ? AND lender_id = ?", tuple(r))
                continue
            try:
                connector.fetch("000000000000")   # a harmless probe: is the lender answering again?
            except Exception:
                continue
            self.store.db.execute("DELETE FROM retries WHERE consent_id = ? AND lender_id = ?", tuple(r))
            self.store.log("lender_answering_again", fin_key=consent.fin_key, lender_id=consent.lender_id,
                           consent_id=consent.id, detail={"lender_back": r["lender_id"]})
            ready.append({"consent_id": consent.id, "asking_lender": consent.lender_id, "lender_back": r["lender_id"]})
        self.store.db.commit()
        return ready

    def report_fraud(self, fin: str, lender_id: str, reason: str) -> None:
        self._require_member(lender_id)
        if not reason.strip():
            raise FinlineError("bad_report", "Say what happened.")
        key = self._key(fin)
        self.network.report_fraud(key, lender_id, reason)
        self.store.log("fraud_reported", fin_key=key, lender_id=lender_id)

    def lock(self, fin: str, locked: bool) -> str | None:
        """Locking is immediate. Unlocking waits UNLOCK_WAIT_HOURS: returns when the lock will lift."""
        return self.store.set_frozen(self._key(fin), locked)

    def is_locked(self, fin: str) -> bool:
        return self.store.is_frozen(self._key(fin))

    def unlock_pending(self, fin: str) -> str | None:
        return self.store.unlock_at(self._key(fin))

    def request_unlock_code(self, fin: str) -> str:
        """The phone menu asks for a Fayda code before it starts an unlock."""
        key = self._key(fin)
        if not self.store.is_frozen(key):
            raise FinlineError("not_locked", "The record is not locked.")
        self._within_limit("unlock_code_sent", fin, self.MAX_SIGN_INS_PER_PERSON_PER_HOUR,
                           "Too many codes asked for in the last hour. Try later.")
        txn_id = self._ask_fayda(self.identity.request_otp, fin)
        self.store.set_unlock_txn(key, txn_id)
        return txn_id

    def unlock_with_code(self, fin: str, code: str) -> str:
        key = self._key(fin)
        txn_id = self.store.unlock_txn(key)
        if not txn_id or not self._ask_fayda(self.identity.verify_otp, fin, txn_id, code):
            self.store.log("unlock_code_failed", fin_key=key)
            raise FinlineError("bad_code", "The code did not match.")
        at = self.store.schedule_unlock(key)
        if at is None:
            raise FinlineError("not_locked", "The record is not locked.")
        return at

    @staticmethod
    def tip_keys(result: ScoreResult) -> list[str]:
        f = result.facts
        if not result.usable:
            return ["tip.start"]
        out = []
        if f.get("worst_current_overdue_days", 0) > 7:
            out.append("tip.overdue")
        if f.get("loans_open_now", 0) >= 2:
            out.append("tip.many_open")
        if (f.get("on_time_share") or 1) < 0.9 or f.get("last_loan_delay_days", 0) > 3:
            out.append("tip.on_time")
        if f.get("loans_repaid", 0) < 3:
            out.append("tip.more_loans")
        if (f.get("days_since_last_activity") or 0) > 365:
            out.append("tip.old")
        return out or ["tip.good"]

    @classmethod
    def tips(cls, result: ScoreResult, lang: str = "en") -> list[str]:
        """Plain advice on what would raise the score. Shown to the person, never to lenders."""
        from .i18n import t
        return [t(k, lang) for k in cls.tip_keys(result)]

    def dispute(self, fin: str, lender_id: str, loan_id: str, message: str, reason: str = "other") -> str:
        if lender_id not in self.lenders:
            raise FinlineError("unknown_lender", "That lender is not connected.")
        if not message.strip():
            raise FinlineError("bad_dispute", "Say what is wrong with the entry.")
        key = self._key(fin)
        keys = self._keys(fin)
        marks = ", ".join("?" * len(keys))
        db = self.store.db
        if db.execute(f"SELECT COUNT(*) AS n FROM disputes WHERE fin_key IN ({marks}) AND status = 'open'", keys).fetchone()["n"] >= self.MAX_OPEN_DISPUTES:
            raise FinlineError("too_many", "Wait for the lenders to answer your open disputes first.")
        same = db.execute(f"SELECT status, answered_at FROM disputes WHERE fin_key IN ({marks}) AND lender_id = ? AND loan_id = ? "
                          "ORDER BY ts DESC LIMIT 1", (*keys, lender_id, loan_id)).fetchone()
        if same and same["status"] == "open":
            raise FinlineError("bad_dispute", "This loan is already disputed. The lender must answer first.")
        if same and same["status"] == "upheld" and same["answered_at"] and \
                datetime.fromisoformat(same["answered_at"]) > datetime.now(timezone.utc) - timedelta(days=365):
            raise FinlineError("bad_dispute", "The lender answered this dispute already. Ask for a human review, or complain to the National Bank.")
        try:   # only a loan the lender really holds for this person can be disputed
            held = {l.loan_id for l in self.lenders[lender_id].fetch(fin)}
        except Exception as exc:
            raise FinlineError("bad_dispute", "That lender cannot be reached now. Please try again later.") from exc
        if loan_id not in held:
            raise FinlineError("bad_dispute", "That lender holds no such loan for you.")
        try:
            dispute_id = self.store.open_dispute(key, lender_id, loan_id, message, reason)
        except ValueError as exc:
            raise FinlineError("bad_dispute", str(exc)) from exc
        if reason == "identity_theft":   # as US law does: a claim of identity theft also warns every lender
            self.store.set_alert(key, True, reason="identity theft reported in a dispute")
        return dispute_id

    def my_consents(self, fin: str) -> list[dict]:
        """Who may see the record, for what and until when: the person's own consent dashboard."""
        out = []
        for c in self.store.consents_for(self._keys(fin)):
            state = "expired" if c.status != "revoked" and c.expires_at <= datetime.now(timezone.utc) else c.status
            out.append({"consent_id": c.id, "lender_id": c.lender_id, "kind": c.kind,
                        "history_months": c.history_months, "max_checks": c.max_checks,
                        "checks_used": self.checks_used(c), "identity_fields": list(c.identity_fields),
                        "extra_data": list(c.extra_data),
                        "months": max(1, round((c.expires_at - c.created_at).days / 30)),
                        "lender": getattr(self.lenders.get(c.lender_id), "name", c.lender_id),
                        "purpose": c.purpose, "status": state, "expires_at": c.expires_at.isoformat(),
                        "can_withdraw": state in ("pending", "active")})
        return out

    def identity_for(self, consent_id: str, lender_id: str) -> dict:
        """The Fayda-verified details for this lender's form, once, under an active consent that names them."""
        consent = self.store.get(consent_id)
        if consent is None or consent.lender_id != lender_id or not consent.identity_fields:
            raise FinlineError("no_details", "This consent does not ask Fayda for any details.")
        if not consent.is_active():
            raise FinlineError("consent_inactive", "The consent is not active. Ask the person again.")
        got = self.shares.take(consent.id, lender_id)
        if got is None:
            raise FinlineError("no_details", "No details are waiting for this consent.")
        if "gone" in got:
            raise FinlineError("details_gone", "These details were given once already, or were not collected within "
                               "a day. Ask the person again.")
        self.store.log("identity_given", fin_key=consent.fin_key, lender_id=lender_id, consent_id=consent.id,
                       detail={"fields": sorted(got["details"])})
        return {"consent_id": consent.id, "details": got["details"], "verified_by": "Fayda", "source": got["source"],
                "asked": list(consent.identity_fields), "missing": [f for f in consent.identity_fields if f not in got["details"]]}

    def checks_used(self, consent: Consent) -> int:
        return self.store.db.execute("SELECT COUNT(*) AS n FROM audit WHERE event = 'check_started' AND consent_id = ?",
                                     (consent.id,)).fetchone()["n"]

    def consent_given(self, consent: Consent) -> dict | None:
        """How and when the person agreed, from the audit trail; None while the request waits."""
        r = self.store.db.execute("SELECT ts, detail FROM audit WHERE event = 'consent_given' AND consent_id = ? "
                                  "ORDER BY ts LIMIT 1", (consent.id,)).fetchone()
        if r is None:
            return None
        how = json.loads(r["detail"] or "{}").get("how", "code")
        return {"method": "fayda_sign_in" if how == "fayda_sign_in" else "fayda_one_time_code", "at": r["ts"]}

    def lender_names(self, lender_ids) -> dict[str, str]:
        """Display names of connected lenders; an id the service does not know stays as it is."""
        return {i: getattr(self.lenders.get(i), "name", i) for i in lender_ids if i}

    def holders(self, fin: str) -> dict:
        """Which lenders hold records about this person (their customer list names them), and which
        connected lenders are never asked because they have sent no list yet."""
        keys = self._keys(fin)
        marks = ", ".join("?" * len(keys))
        listed = {r["lender_id"] for r in self.store.db.execute(
            f"SELECT lender_id FROM directory WHERE fin_key IN ({marks})", keys)}
        name = lambda lender_id: getattr(self.lenders.get(lender_id), "name", lender_id)
        sent_list = self._listed_lenders()
        return {"hold_your_records": sorted(name(x) for x in listed if x in self.lenders),
                "not_asked_no_list": sorted(name(x) for x in self.lenders if x not in sent_list)}

    def set_language(self, fin: str, lang: str) -> None:
        from .i18n import LANGUAGES
        if lang not in LANGUAGES:
            raise FinlineError("bad_language", f"Choose one of: {', '.join(LANGUAGES)}.")
        self.store.set_language(self._key(fin), lang)

    def language_of(self, fin: str) -> str | None:
        return self.store.language(self._keys(fin))

    def set_fraud_alert(self, fin: str, on: bool) -> str | None:
        key = self._key(fin)
        self.store.set_alert(key, on)
        return self.store.alert_until(key)

    def fraud_alert(self, fin: str) -> str | None:
        return self.store.alert_until(self._key(fin))
