"""Self-serve onboarding: an institution connects itself, in days.

Built for two uses:
  - in FINline: connecting a new lender
  - FaydaVerse challenge 02: connecting a bank or company to Fayda takes about 14 days today;
    the aim is a guided path from request to go-live, with a test area and answers in one
    place, so that staff handle only the exceptions

The path has five stages. A stage only completes when its checks pass, and the checks are run
by the system, not by a person. The measures in the challenge 02 brief come out of `metrics()`.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from base64 import b64decode, b64encode
from urllib.parse import urlparse

from . import importer

SCHEMA = """
CREATE TABLE IF NOT EXISTS partners (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    stage TEXT NOT NULL,
    live_at TEXT,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    test_key TEXT,
    live_url TEXT,
    live_checked_at TEXT,
    documents TEXT,
    connection_key TEXT,
    lender_id TEXT,
    switched_on_at TEXT,
    switched_on_by TEXT,
    key_waiting TEXT,
    key_collected_at TEXT,
    refused_at TEXT,
    refused_reason TEXT
);
CREATE TABLE IF NOT EXISTS members (
    lender_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    partner_id TEXT NOT NULL,
    base_url TEXT NOT NULL,
    connection_key TEXT NOT NULL,
    switched_on_at TEXT NOT NULL,
    switched_on_by TEXT NOT NULL,
    switched_off_at TEXT,
    switched_off_reason TEXT
);
CREATE TABLE IF NOT EXISTS member_keys (
    key_hash TEXT PRIMARY KEY,
    lender_id TEXT NOT NULL,
    role TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS partner_stages (
    partner_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    entered_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE TABLE IF NOT EXISTS partner_questions (
    id TEXT PRIMARY KEY,
    partner_id TEXT NOT NULL,
    asked_at TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT,
    answered_at TEXT,
    answered_by TEXT
);
"""

STAGES = ("request", "documents", "test_area", "conformance", "live")
REQUIRED_DOCUMENTS = ("licence", "data_protection_contact", "technical_contact")   # for a bank; see documents_for

# The kinds of institution that lend in Ethiopia, and the paper that shows each may lend. Banks, microfinance
# institutions and capital goods finance (leasing) companies are licensed by the National Bank of Ethiopia.
# SACCOs are registered by the cooperative authority (federal or regional), not licensed by the National Bank;
# the National Bank has said it will oversee them too, but no final rule was found (November 2026).
KINDS = {
    "bank": {"name": "Bank", "document": "licence",
             "what": "Your licence from the National Bank of Ethiopia", "from": "from the National Bank of Ethiopia"},
    "microfinance": {"name": "Microfinance institution", "document": "licence",
                     "what": "Your licence from the National Bank of Ethiopia", "from": "from the National Bank of Ethiopia"},
    "sacco": {"name": "Savings and credit cooperative (SACCO)", "document": "registration",
              "what": "Your registration certificate from the cooperative authority that registered you (federal or regional)",
              "from": "from the cooperative authority that registered you, federal or regional"},
    "digital_lender": {"name": "Digital lender", "document": "licence",
                       "what": "The licence that lets you lend, or the licence of the bank or microfinance institution "
                               "whose loans you offer",
                       "from": "yours, or that of the bank or microfinance institution whose loans you offer"},
    "leasing": {"name": "Capital goods finance (leasing) company", "document": "licence",
                "what": "Your licence from the National Bank of Ethiopia", "from": "from the National Bank of Ethiopia"},
    "payment_provider": {"name": "Payment provider (utility, Equb platform, school, landlord)", "document": "registration",
                         "what": "Your business registration or licence, and who issued it",
                         "from": "your business registration or licence, and who issued it"},
    "other": {"name": "Other lender", "document": "licence",
              "what": "The licence or registration that lets you lend, and who issued it",
              "from": "the licence or registration that lets you lend, and who issued it"},
}
KIND_ALIASES = {"": "other", "lender": "other", "mfi": "microfinance", "cooperative": "sacco", "lease": "leasing"}
CONTACT_DOCUMENTS = ("data_protection_contact", "technical_contact")


def kind_of(kind: str) -> str:
    """The institution kind, from what was sent. The old value "lender" still works and means "other"."""
    k = (kind or "").strip().lower()
    k = KIND_ALIASES.get(k, k)
    if k not in KINDS:
        raise ValueError(f"Choose the kind of institution: {', '.join(KINDS)}.")
    return k


def _stored_kind(kind: str) -> str:
    """A partner's kind as stored. Partners made before kinds were fixed may hold any word: they count as "other"."""
    try:
        return kind_of(kind)
    except ValueError:
        return "other"


def documents_for(kind: str) -> tuple[str, ...]:
    return (KINDS[_stored_kind(kind)]["document"],) + CONTACT_DOCUMENTS


def kinds() -> list[dict]:
    """Every kind of institution, and the document each is asked for."""
    return [{"kind": k, "name": v["name"], "document": v["document"], "what": v["what"]} for k, v in KINDS.items()]


# Answers in one place. A question that matches is answered at once; the rest go to staff.
ANSWERS = {
    "format": "Send your loan file as your system makes it, one row per instalment: the Fayda number, your loan number, "
              "the amount lent, the day it was given, the due date, the instalment amount and the day it was paid (empty "
              "if not yet). FINline's own names are fin, loan_id, principal, opened, due, amount, paid, with dates like "
              "2026-05-31. Other layouts work too: column names from core banking systems or Excel, in English or "
              "Amharic; Gregorian or Ethiopian dates; amounts like 'Br 3,000.00'; commas, semicolons or tabs. The file "
              "check shows how it read each column and gives you a profile to save and correct.",
    "sacco": "SACCOs connect like any lender. A SACCO is registered by the cooperative authority (federal or regional), "
             "not licensed by the National Bank of Ethiopia, so choose 'SACCO' and send that registration certificate. "
             "The National Bank has said it will oversee SACCOs too; no final rule has been issued yet. An Excel sheet "
             "saved as CSV works, with Amharic headers and Ethiopian dates.",
    "test": "Your test key works only in the test area, at /test on this service (for example POST /test/v1/consents with "
            "X-Lender-Key set to your test key), and only with the made-up Fayda numbers 100000000001 to 100000000005. "
            "Codes come back in the answers there. The guide is docs/API.md; every endpoint is listed at /test/docs.",
    "consent": "No record is requested without the person's approval through a Fayda check. A consent names you, the purpose and an end date: "
               "at most 30 days for one application, or up to 6 months for a repeat-borrowing consent, which only a lender the person "
               "already borrows from may ask for.",
    "fee": "The asking lender pays per check: 0.5% of the loan being considered, at least 10 and at most 1,000 birr. 40% of each "
           "fee goes to the lenders whose records answered, if at least 80% of the questions sent to them that month were answered "
           "in time. These are proposed prices, not yet agreed with lenders.",
    "live": "When your checks pass, a person at FINline checks your licence or registration with its issuer and switches you on. "
            "You then collect your own key once from this page. No meeting is needed.",
    "data": "Records stay in your systems. The service keeps no copy of loan details. For real use it will be hosted in Ethiopia, "
            "as the Personal Data Protection Proclamation requires (No. 1321/2024, Art. 22).",
    "bureau": "Answer only from your own loan records. Never pass on data you obtained from the National Bank's Credit "
              "Reference System: the directive forbids it (CRB/02/2019 Art. 7.12). You must still check that system "
              "before every loan (Art. 8.1); FINline adds to it, it does not replace it.",
}
KEYWORDS = {"sacco": ("sacco", "cooperative", "co-operative", "savings and credit", "ኅብረት ሥራ", "ህብረት ስራ"),
            "bureau": ("bureau", "credit reference", "national bank", "crb"),
            "format": ("format", "column", "csv", "file", "field"), "test": ("test", "sandbox", "key"),
            "consent": ("consent", "approval", "permission"), "fee": ("fee", "price", "cost", "pay"),
            "live": ("go live", "go-live", "production", "how long"), "data": ("data", "store", "copy", "host")}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def check_file(text: str, profile: dict | None = None) -> dict:
    """Conformance check for a lender's file. Returns every problem found, with its line.

    A file in FINline's own format is checked exactly as before and gets the same short answer. A file in
    any other layout is read through a profile (finline/importer.py): the one given, or one suggested from
    the file. The answer then also says how each column was read ("Disbursement Date -> opened"), which
    columns were not used, notes on dates and status words, and the profile to save and correct."""
    reading = importer.read(text, profile, max_problems=importer.MAX_PROBLEMS)
    problems = reading.problem_texts()
    if reading.layout == "finline":
        missing = [p for p in problems if p.startswith("Missing columns")]
        return {"passed": not problems, "rows": 0 if missing else reading.lines, "problems": missing or problems}
    return {"passed": not problems, "rows": reading.lines, "problems": problems, "layout": reading.layout,
            "mapping": reading.mapping, "mapping_text": [f"{m['column']} → {m['field']}" for m in reading.mapping],
            "unused": reading.unused, "notes": reading.notes, "profile": reading.profile,
            "preview": [importer.preview_row(r) for r in reading.rows[:3]]}


TEST_FINS = tuple(f"10000000000{i}" for i in range(1, 6))   # the made-up people every test area uses
LIVE_TIMEOUT = 5.0
LIVE_MAX_BYTES = 1_000_000


LIVE_PERSON_SECONDS = 5.0      # the whole answer for one test person, however slowly it trickles in
LIVE_TOTAL_SECONDS = 20.0      # the whole check
LIVE_AT_ONCE = threading.BoundedSemaphore(2)   # checks running at the same time, across all partners
LIVE_WAIT_SECONDS = 60         # between two checks by the same partner
NEW_PARTNERS_PER_HOUR = 100


class Busy(Exception):
    """Too many checks or requests right now. Not the partner's failure."""


def _embedded_v4(ip):
    """IPv6 forms that carry an IPv4 address: mapped (::ffff:a.b.c.d), NAT64 (64:ff9b::a.b.c.d), compatible (::a.b.c.d)."""
    if ip.version != 6:
        return None
    if ip.ipv4_mapped:
        return ip.ipv4_mapped
    if ip in ipaddress.ip_network("64:ff9b::/96") or ip in ipaddress.ip_network("::/96"):
        return ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return None


def pinned(url: str, *, allow_local: bool = False, resolve=None) -> tuple[str, dict, dict | None]:
    """Check an outgoing address now and fix the connection to the address checked: (url to send to, extra
    headers, httpx extensions). The name is kept for the certificate (SNI) and the Host header, so a name that
    points somewhere private a moment later cannot redirect the call (DNS rebinding). Raises ValueError."""
    import httpx
    address = urlparse(url)
    local = address.hostname in ("localhost", "127.0.0.1", "::1")
    if not address.hostname or address.username or address.password:
        raise ValueError("Give an address like https://records.yourbank.et/finline")
    if address.scheme != "https" and not (allow_local and local and address.scheme == "http"):
        raise ValueError("The address must start with https://")
    if allow_local and local:
        return url, {}, None
    reason, ip = _public_address(address.hostname, address.port or 443, resolve or socket.getaddrinfo)
    if reason:
        raise ValueError(reason)
    return (str(httpx.URL(url).copy_with(host=ip)), {"Host": address.netloc.rsplit("@", 1)[-1]},
            {"sni_hostname": address.hostname})


def _public_address(host: str, port: int, resolve) -> tuple[str | None, str | None]:
    """(None, the address to connect to) if every address the name points to is on the public
    internet, else (the reason, None). Stops the check reaching machines inside the service's network."""
    try:
        infos = resolve(host, port, proto=socket.IPPROTO_TCP)
    except OSError:
        return "The address could not be found.", None
    chosen = None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        inner = _embedded_v4(ip)
        for candidate in (ip, inner):
            if candidate is not None and (not candidate.is_global or candidate.is_multicast):
                return "The address points inside a private network. Give a public HTTPS address.", None
        chosen = chosen or str(ip)
    return (None, chosen) if chosen else ("The address could not be found.", None)


def _check_accounts(fin: str, raw: bytes) -> list[str]:
    from .payments import account_from_dict
    try:
        accounts = json.loads(raw)["accounts"]
        if not isinstance(accounts, list):
            raise TypeError("accounts is not a list")
    except (ValueError, KeyError, TypeError) as exc:
        return [f"{fin}: the answer must be JSON like {{\"accounts\": [...]}} ({exc})."]
    out = []
    for n, d in enumerate(accounts, start=1):
        try:
            a = account_from_dict(d, "check")
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            out.append(f"{fin}, account {n}: does not match the format ({exc}).")
            continue
        if any(x.amount <= 0 for x in a.payments):
            out.append(f"{fin}, account {n}: amounts must be more than zero.")
    return out


def check_live(url: str, api_key: str, *, allow_local: bool = False, transport=None,
               resolve=socket.getaddrinfo, endpoint: str = "records") -> dict:
    """Call a lender's live connection for each test person and check every answer against the
    record format. Returns every problem found, like the file check.

    The connection goes to the very address that was checked (the name is still used for the
    certificate check), so a name that points elsewhere a moment later cannot redirect it."""
    import httpx
    from .models import Loan

    address = urlparse(url)
    local = address.hostname in ("localhost", "127.0.0.1", "::1")
    if not address.hostname or address.username or address.password:
        return {"passed": False, "people": 0, "problems": ["Give an address like https://records.yourbank.et/finline"]}
    if address.scheme != "https" and not (allow_local and local and address.scheme == "http"):
        return {"passed": False, "people": 0, "problems": ["The address must start with https://"]}
    base, pin = url.rstrip("/"), {}
    if not (allow_local and local):
        reason, ip = _public_address(address.hostname, address.port or 443, resolve)
        if reason:
            return {"passed": False, "people": 0, "problems": [reason]}
        host_header = address.netloc.rsplit("@", 1)[-1]
        base = str(httpx.URL(base).copy_with(host=ip))
        pin = {"headers": {"Host": host_header}, "extensions": {"sni_hostname": address.hostname}}
    if not LIVE_AT_ONCE.acquire(blocking=False):
        raise Busy("The checker is busy. Try again in a minute.")
    problems: list[str] = []
    slowest = 0.0
    deadline = time.monotonic() + LIVE_TOTAL_SECONDS
    try:
        with httpx.Client(timeout=httpx.Timeout(LIVE_PERSON_SECONDS), follow_redirects=False, transport=transport) as client:
            for fin in TEST_FINS:
                if time.monotonic() > deadline:
                    problems.append(f"The whole check took longer than {LIVE_TOTAL_SECONDS:.0f} seconds. Answer faster.")
                    break
                started = time.monotonic()
                cutoff = min(started + LIVE_PERSON_SECONDS, deadline)
                too_slow = False
                try:
                    with client.stream("POST", f"{base}/{endpoint}", json={"fin": fin},
                                       headers={"Authorization": f"Bearer {api_key}", **pin.get("headers", {})},
                                       extensions=pin.get("extensions")) as resp:
                        raw = b""
                        for chunk in resp.iter_bytes():
                            raw += chunk
                            if len(raw) > LIVE_MAX_BYTES:
                                break
                            if time.monotonic() > cutoff:   # a server sending one byte at a time
                                too_slow = True
                                break
                        status = resp.status_code
                except httpx.HTTPError as exc:
                    problems.append(f"{fin}: no answer ({type(exc).__name__}).")
                    continue
                slowest = max(slowest, time.monotonic() - started)
                if too_slow:
                    problems.append(f"{fin}: the answer took longer than {LIVE_PERSON_SECONDS:.0f} seconds.")
                    continue
                if status != 200:
                    problems.append(f"{fin}: answered {status}, expected 200.")
                    continue
                if len(raw) > LIVE_MAX_BYTES:
                    problems.append(f"{fin}: the answer is larger than 1 MB.")
                    continue
                if endpoint == "payments":   # a payment provider: {"accounts": [...]}
                    problems += _check_accounts(fin, raw)
                    if len(problems) >= 25:
                        problems.append("More problems may follow. Fix these first.")
                        break
                    continue
                try:
                    body = json.loads(raw)
                    loans = body["loans"]
                    if not isinstance(loans, list):
                        raise TypeError("loans is not a list")
                except (ValueError, KeyError, TypeError) as exc:
                    problems.append(f"{fin}: the answer must be JSON like {{\"loans\": [...]}} ({exc}).")
                    continue
                for n, d in enumerate(loans, start=1):
                    try:
                        loan = Loan.from_dict({**d, "lender_id": "check"})
                    except (ValueError, KeyError, TypeError) as exc:
                        problems.append(f"{fin}, loan {n}: does not match the record format ({exc}).")
                        continue
                    if loan.principal <= 0 or any(i.amount <= 0 for i in loan.instalments):
                        problems.append(f"{fin}, loan {n}: amounts must be more than zero.")
                    if any(i.due < loan.opened for i in loan.instalments):
                        problems.append(f"{fin}, loan {n}: a due date is before the loan was opened.")
                    if any(i.paid and i.paid < loan.opened for i in loan.instalments):
                        problems.append(f"{fin}, loan {n}: a payment date is before the loan was opened.")
                if len(problems) >= 25:
                    problems.append("More problems may follow. Fix these first.")
                    break
    finally:
        LIVE_AT_ONCE.release()
    return {"passed": not problems, "people": len(TEST_FINS), "slowest_seconds": round(slowest, 2), "problems": problems}


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def lender_id_for(name: str, taken: set[str]) -> str:
    """A short id from the institution's name: "Example Microfinance S.C." -> "example-microfinance-s-c"."""
    plain = re.sub(r"\(.*?\)", " ", name)       # "Wello Microfinance (made up)" -> "Wello Microfinance"
    base = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:40].strip("-") or "lender"
    out, n = base, 2
    while out in taken or out in RESERVED_IDS:
        out, n = f"{base}-{n}", n + 1
    return out


RESERVED_IDS = {"service", "demo", "admin", "operator"}


class Onboarding:
    def __init__(self, db, secret: str | None = None) -> None:
        self.db = db
        self.db.add_column("partners", "live_url", "TEXT")   # tables made before version 0.9
        self.db.add_column("partners", "live_checked_at", "TEXT")
        for column in ("documents", "connection_key", "lender_id", "switched_on_at", "switched_on_by",
                       "key_waiting", "key_collected_at", "refused_at", "refused_reason"):   # before 0.22
            self.db.add_column("partners", column, "TEXT")
        self.db.executescript(SCHEMA)
        # Keys at rest are sealed (AES-GCM) with a key made from the service's secret: the key FINline sends to a
        # lender's connection, and a new lender key until the lender collects it once.
        self._aead = None
        if secret:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            self._aead = AESGCM(hmac.new(secret.encode(), b"finline partner keys v1", hashlib.sha256).digest())

    def _seal(self, bound_to: str, text: str) -> str:
        if self._aead is None:
            raise ValueError("Keys cannot be kept: this service has no secret.")
        nonce = os.urandom(12)
        return b64encode(nonce + self._aead.encrypt(nonce, text.encode(), bound_to.encode())).decode()

    def _unseal(self, bound_to: str, sealed: str) -> str:
        raw = b64decode(sealed)
        return self._aead.decrypt(raw[:12], raw[12:], bound_to.encode()).decode()

    # ---- the path --------------------------------------------------------------------
    def request(self, name: str, kind: str, at: datetime | None = None) -> dict:
        if not name.strip():
            raise ValueError("Give the institution's name.")
        hour_ago = (_now() - timedelta(hours=1)).isoformat()
        if self.db.execute("SELECT COUNT(*) AS n FROM partners WHERE requested_at >= ?", (hour_ago,)).fetchone()["n"] >= NEW_PARTNERS_PER_HOUR:
            raise Busy("Too many new requests in the last hour. Try again later.")
        # The partner id is the only pass to this partner's status and test key, so it must not be guessable.
        kind = kind_of(kind)
        pid, ts = secrets.token_hex(12), (at or _now()).isoformat()
        self.db.execute("INSERT INTO partners (id, name, kind, requested_at, stage) VALUES (?,?,?,?,?)",
                        (pid, name.strip(), kind, ts, "request"))
        self.db.execute("INSERT INTO partner_stages VALUES (?,?,?,?)", (pid, "request", ts, ts))
        self._enter(pid, "documents", ts)
        return self.status(pid)

    def _enter(self, pid: str, stage: str, ts: str) -> None:
        self.db.execute("UPDATE partners SET stage = ? WHERE id = ?", (stage, pid))
        self.db.execute("INSERT INTO partner_stages VALUES (?,?,?,?)", (pid, stage, ts, None))
        self.db.commit()

    def _complete(self, pid: str, stage: str, next_stage: str, ts: str) -> None:
        self.db.execute("UPDATE partner_stages SET completed_at = ? WHERE partner_id = ? AND stage = ? AND completed_at IS NULL",
                        (ts, pid, stage))
        self._enter(pid, next_stage, ts)

    def _partner(self, pid: str):
        r = self.db.execute("SELECT * FROM partners WHERE id = ?", (pid,)).fetchone()
        if r is None:
            raise KeyError(pid)
        return r

    def _fail(self, pid: str) -> None:
        self.db.execute("UPDATE partners SET failed_attempts = failed_attempts + 1 WHERE id = ?", (pid,))
        self.db.commit()

    def submit_documents(self, pid: str, documents: dict[str, str], at: datetime | None = None) -> dict:
        p = self._partner(pid)
        if p["stage"] != "documents":
            raise ValueError(f"Documents are not needed now. This partner is at: {p['stage']}.")
        missing = [d for d in documents_for(p["kind"]) if not str(documents.get(d, "")).strip()]
        if missing:
            self._fail(pid)
            return dict(self.status(pid), accepted=False, missing=missing)
        ts = (at or _now()).isoformat()
        kept = {d: str(documents.get(d, "")).strip()[:300] for d in documents_for(p["kind"])}   # for staff to check
        self.db.execute("UPDATE partners SET test_key = ?, documents = ? WHERE id = ?",
                        ("test-" + secrets.token_hex(8), json.dumps(kept), pid))
        self._complete(pid, "documents", "test_area", ts)
        self._complete(pid, "test_area", "conformance", ts)   # the test key is issued at once
        return dict(self.status(pid), accepted=True, missing=[])

    def run_conformance(self, pid: str, file_text: str, at: datetime | None = None, profile: dict | None = None) -> dict:
        """Check a sample file, in any layout. A profile the institution saved and corrected can come with it."""
        p = self._partner(pid)
        if p["stage"] != "conformance":
            raise ValueError(f"Conformance checks are not open. This partner is at: {p['stage']}.")
        if _stored_kind(p["kind"]) == "payment_provider":
            raise ValueError("A payment provider connects by its live link: give its address below.")
        report = check_file(file_text, profile)
        if not report["passed"]:
            self._fail(pid)
            return dict(self.status(pid), report=report)
        ts = (at or _now()).isoformat()
        self.db.execute("UPDATE partner_stages SET completed_at = ? WHERE partner_id = ? AND stage = 'conformance' AND completed_at IS NULL",
                        (ts, pid))
        self.db.execute("UPDATE partners SET stage = 'live', live_at = ? WHERE id = ?", (ts, pid))
        self.db.execute("INSERT INTO partner_stages VALUES (?,?,?,?)", (pid, "live", ts, ts))
        self.db.commit()
        return dict(self.status(pid), report=report)

    def run_live_check(self, pid: str, url: str, api_key: str, at: datetime | None = None, **options) -> dict:
        """The other way to pass conformance: a live connection that answers correctly for the test people."""
        p = self._partner(pid)
        adding = p["stage"] == "live" and not p["live_url"]   # the file passed: now the connector's address
        if p["stage"] != "conformance" and not adding:
            raise ValueError(f"Connection checks are not open. This partner is at: {p['stage']}.")
        last = p["live_checked_at"]
        if last and (_now() - datetime.fromisoformat(last)).total_seconds() < LIVE_WAIT_SECONDS:
            raise Busy(f"Wait a minute between live checks.")
        self.db.execute("UPDATE partners SET live_checked_at = ? WHERE id = ?", (_now().isoformat(), pid))
        report = check_live(url, api_key, endpoint="payments" if _stored_kind(p["kind"]) == "payment_provider" else "records",
                            **options)
        if not report["passed"]:
            self._fail(pid)
            return dict(self.status(pid), report=report)
        ts = (at or _now()).isoformat()
        sealed = self._seal(pid, api_key) if self._aead else None   # FINline will send this key once switched on
        with self.db.transaction():
            if p["stage"] == "live":    # the file passed before: this adds the connection that will answer
                self.db.execute("UPDATE partners SET live_url = ?, connection_key = ? WHERE id = ?", (url, sealed, pid))
            else:
                self.db.execute("UPDATE partner_stages SET completed_at = ? WHERE partner_id = ? AND stage = 'conformance' "
                                "AND completed_at IS NULL", (ts, pid))
                self.db.execute("UPDATE partners SET stage = 'live', live_at = ?, live_url = ?, connection_key = ? WHERE id = ?",
                                (ts, url, sealed, pid))
                self.db.execute("INSERT INTO partner_stages VALUES (?,?,?,?)", (pid, "live", ts, ts))
        return dict(self.status(pid), report=report)

    def status(self, pid: str) -> dict:
        p = self._partner(pid)
        stages = [dict(r) for r in self.db.execute(
            "SELECT stage, entered_at, completed_at FROM partner_stages WHERE partner_id = ? ORDER BY entered_at", (pid,))]
        stages.sort(key=lambda r: (r["entered_at"], STAGES.index(r["stage"])))   # stages entered in the same instant stay in order
        kind = _stored_kind(p["kind"])
        doc = KINDS[kind]["document"]
        todo = {"documents": f"Send: your {doc} ({KINDS[kind]['from']}), a data protection contact and a technical contact.",
                "conformance": "Upload a sample file, or give the address of your live connection. "
                               "Either is checked at once.",
                "live": self._live_step(p)}.get(p["stage"], "")
        return {"partner_id": p["id"], "name": p["name"], "kind": kind, "kind_name": KINDS[kind]["name"],
                "documents_needed": [{"document": d, "what": KINDS[kind]["what"] if d == doc else
                                      {"data_protection_contact": "Who answers for data protection",
                                       "technical_contact": "Who runs the connection"}[d]} for d in documents_for(kind)],
                "stage": p["stage"], "next_step": todo,
                "test_key": p["test_key"], "live": p["stage"] == "live", "failed_attempts": p["failed_attempts"],
                "stages": stages,
                "connection": p["live_url"], "switched_on": bool(p["switched_on_at"]), "lender_id": p["lender_id"],
                "key_waiting": bool(p["key_waiting"]), "refused_reason": p["refused_reason"]}

    @staticmethod
    def _live_step(p) -> str:
        if p["switched_on_at"]:
            return ("Switched on. Collect your key once, then make your first console account with it."
                    if p["key_waiting"] else "Switched on.")
        if not p["live_url"]:
            return ("Your file passed. To answer requests, run the FINline connector in your building beside the file, "
                    "then give its address here. FINline never holds your file.")
        if p["refused_reason"]:
            return "FINline could not switch you on yet: " + p["refused_reason"]
        return "Checks passed. FINline staff check your licence with its issuer and switch you on."

    # ---- switching a lender on: the one step people at FINline take ----------------------
    def waiting(self) -> list[dict]:
        """Every institution, newest first, with what staff need to check: documents, checks passed, connection."""
        out = []
        for p in self.db.execute("SELECT * FROM partners ORDER BY requested_at DESC"):
            out.append({"partner_id": p["id"], "name": p["name"], "kind": _stored_kind(p["kind"]),
                        "kind_name": KINDS[_stored_kind(p["kind"])]["name"], "stage": p["stage"],
                        "requested_at": p["requested_at"], "checks_passed_at": p["live_at"],
                        "documents": json.loads(p["documents"]) if p["documents"] else {},
                        "connection": p["live_url"], "failed_attempts": p["failed_attempts"],
                        "ready": p["stage"] == "live" and bool(p["live_url"]) and not p["switched_on_at"],
                        "switched_on": bool(p["switched_on_at"]), "lender_id": p["lender_id"],
                        "refused_reason": p["refused_reason"]})
        return out

    def switch_on(self, pid: str, by: str, taken: set[str], at: datetime | None = None) -> dict:
        """Staff have checked the licence with its issuer. The institution becomes a member: it gets a lender id,
        FINline starts asking its connection, and a manager key waits for it to collect once."""
        p = self._partner(pid)
        if p["switched_on_at"]:
            raise ValueError("Already switched on.")
        if p["stage"] != "live":
            raise ValueError("Its checks have not passed yet.")
        if not p["live_url"] or not p["connection_key"]:
            raise ValueError("No checked connection yet: it must pass the live check (its own link or the FINline connector).")
        ts = (at or _now()).isoformat()
        taken = taken | {r["lender_id"] for r in self.db.execute("SELECT lender_id FROM members")}
        lender_id = lender_id_for(p["name"], taken)
        connection_key = self._unseal(pid, p["connection_key"])
        key = "fl-live-" + secrets.token_urlsafe(24)
        with self.db.transaction():
            self.db.execute("INSERT INTO members (lender_id, name, kind, partner_id, base_url, connection_key, "
                            "switched_on_at, switched_on_by) VALUES (?,?,?,?,?,?,?,?)",
                            (lender_id, p["name"], _stored_kind(p["kind"]), pid, p["live_url"],
                             self._seal(lender_id, connection_key), ts, by))
            self.db.execute("INSERT INTO member_keys VALUES (?,?,?,?,?)", (key_hash(key), lender_id, "manager", ts, None))
            self.db.execute("UPDATE partners SET lender_id = ?, switched_on_at = ?, switched_on_by = ?, key_waiting = ?, "
                            "connection_key = NULL, refused_at = NULL, refused_reason = NULL WHERE id = ?",
                            (lender_id, ts, by, self._seal(pid, key), pid))
        return self.status(pid)

    def refuse(self, pid: str, reason: str, at: datetime | None = None) -> dict:
        p = self._partner(pid)
        if p["switched_on_at"]:
            raise ValueError("Already switched on. Switch the member off instead.")
        if not reason.strip():
            raise ValueError("Say why, so the institution can put it right.")
        self.db.execute("UPDATE partners SET refused_at = ?, refused_reason = ? WHERE id = ?",
                        ((at or _now()).isoformat(), reason.strip()[:300], pid))
        return self.status(pid)

    def collect_key(self, pid: str, at: datetime | None = None) -> dict:
        """The new lender key, shown once. If someone else collected it first, the lender tells FINline,
        which switches that key off and issues a new one."""
        p = self._partner(pid)
        if not p["switched_on_at"]:
            raise ValueError("Not switched on yet.")
        if not p["key_waiting"]:
            raise ValueError("The key was already collected. If it was not you, ask FINline for a new one at once.")
        key = self._unseal(pid, p["key_waiting"])
        cur = self.db.execute("UPDATE partners SET key_waiting = NULL, key_collected_at = ? WHERE id = ? AND key_waiting IS NOT NULL",
                              ((at or _now()).isoformat(), pid))
        if cur.rowcount == 0:
            raise ValueError("The key was already collected.")
        return {"lender_id": p["lender_id"], "api_key": key, "role": "manager",
                "note": "Shown once. Keep it in your system's secret store. Send it as X-Lender-Key. With it, "
                        "add your staff's console accounts (POST /v1/console/team)."}

    def new_key(self, lender_id: str, at: datetime | None = None) -> dict:
        """Switch off every key of this member and leave one new manager key for it to collect."""
        m = self.db.execute("SELECT * FROM members WHERE lender_id = ? AND switched_off_at IS NULL", (lender_id,)).fetchone()
        if m is None:
            raise KeyError(lender_id)
        ts, key = (at or _now()).isoformat(), "fl-live-" + secrets.token_urlsafe(24)
        with self.db.transaction():
            self.db.execute("UPDATE member_keys SET revoked_at = ? WHERE lender_id = ? AND revoked_at IS NULL", (ts, lender_id))
            self.db.execute("INSERT INTO member_keys VALUES (?,?,?,?,?)", (key_hash(key), lender_id, "manager", ts, None))
            self.db.execute("UPDATE partners SET key_waiting = ?, key_collected_at = NULL WHERE id = ?",
                            (self._seal(m["partner_id"], key), m["partner_id"]))
        return {"lender_id": lender_id, "key_waiting": True}

    def switch_off(self, lender_id: str, reason: str, at: datetime | None = None) -> dict:
        if not reason.strip():
            raise ValueError("Say why the member is switched off.")
        ts = (at or _now()).isoformat()
        with self.db.transaction():
            cur = self.db.execute("UPDATE members SET switched_off_at = ?, switched_off_reason = ? "
                                  "WHERE lender_id = ? AND switched_off_at IS NULL", (ts, reason.strip()[:300], lender_id))
            if cur.rowcount == 0:
                raise KeyError(lender_id)
            self.db.execute("UPDATE member_keys SET revoked_at = ? WHERE lender_id = ? AND revoked_at IS NULL", (ts, lender_id))
        return {"lender_id": lender_id, "switched_off": True}

    def members(self, *, with_keys: bool = False) -> list[dict]:
        out = []
        for m in self.db.execute("SELECT * FROM members ORDER BY switched_on_at"):
            row = {k: m[k] for k in ("lender_id", "name", "kind", "base_url", "switched_on_at", "switched_on_by",
                                     "switched_off_at", "switched_off_reason")}
            if with_keys and not m["switched_off_at"]:
                row["connection_key"] = self._unseal(m["lender_id"], m["connection_key"])
            out.append(row)
        return out

    def members_version(self) -> tuple:
        """Changes whenever a member is switched on or off, so every server process can catch up."""
        r = self.db.execute("SELECT COUNT(*) AS n, MAX(switched_on_at) AS a, MAX(switched_off_at) AS b, "
                            "SUM(CASE WHEN switched_off_at IS NULL THEN 1 ELSE 0 END) AS live FROM members").fetchone()
        return (r["n"], r["a"], r["b"], r["live"])

    def key_owner(self, hashed: str) -> str | None:
        """'lender-id:role' for a live member key, else None."""
        r = self.db.execute("SELECT lender_id, role FROM member_keys WHERE key_hash = ? AND revoked_at IS NULL", (hashed,)).fetchone()
        return f"{r['lender_id']}:{r['role']}" if r else None

    # ---- questions -------------------------------------------------------------------
    def ask(self, pid: str, question: str, at: datetime | None = None) -> dict:
        self._partner(pid)
        qid, ts = secrets.token_hex(4), (at or _now()).isoformat()
        low = question.lower()
        topic = next((t for t, words in KEYWORDS.items() if any(w in low for w in words)), None)
        answer = ANSWERS[topic] if topic else None
        self.db.execute("INSERT INTO partner_questions VALUES (?,?,?,?,?,?,?)",
                        (qid, pid, ts, question.strip(), answer, ts if answer else None, "guide" if answer else None))
        self.db.commit()
        return {"question_id": qid, "answer": answer,
                "status": "answered at once" if answer else "sent to staff"}

    def answer(self, qid: str, text: str, at: datetime | None = None) -> None:
        cur = self.db.execute("UPDATE partner_questions SET answer = ?, answered_at = ?, answered_by = 'staff' WHERE id = ? AND answer IS NULL",
                              (text.strip(), (at or _now()).isoformat(), qid))
        if cur.rowcount == 0:
            raise KeyError(qid)
        self.db.commit()

    def open_questions(self) -> list[dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT id, partner_id, asked_at, question FROM partner_questions WHERE answer IS NULL ORDER BY asked_at")]

    # ---- the measures in the challenge 02 brief ----------------------------------------
    def metrics(self) -> dict:
        partners = [dict(r) for r in self.db.execute("SELECT * FROM partners")]
        live = [p for p in partners if p["live_at"]]

        def days(a: str, b: str) -> float:
            return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 86400

        to_live = sorted(days(p["requested_at"], p["live_at"]) for p in live)
        per_stage: dict[str, list[float]] = {}
        for r in self.db.execute("SELECT stage, entered_at, completed_at FROM partner_stages WHERE completed_at IS NOT NULL"):
            per_stage.setdefault(r["stage"], []).append(days(r["entered_at"], r["completed_at"]))
        qs = [dict(r) for r in self.db.execute("SELECT * FROM partner_questions")]
        answered = [q for q in qs if q["answered_at"]]
        hours = sorted(days(q["asked_at"], q["answered_at"]) * 24 for q in answered)
        return {
            "partners": len(partners),
            "live": len(live),
            "median_days_request_to_live": round(to_live[len(to_live) // 2], 2) if to_live else None,
            "median_days_request_to_switched_on": (lambda v: round(v[len(v) // 2], 2) if v else None)(
                sorted(days(p["requested_at"], p["switched_on_at"]) for p in partners if p.get("switched_on_at"))),
            "baseline_days": 14,
            "average_days_in_each_stage": {s: round(sum(v) / len(v), 2) for s, v in per_stage.items() if s in ("documents", "conformance")},
            "completed_right_first_time": round(sum(1 for p in live if p["failed_attempts"] == 0) / len(live), 4) if live else None,
            "questions_per_partner": round(len(qs) / len(partners), 2) if partners else None,
            "questions_answered_at_once": round(sum(1 for q in answered if q["answered_by"] == "guide") / len(qs), 4) if qs else None,
            "median_hours_to_answer": round(hours[len(hours) // 2], 2) if hours else None,
        }
