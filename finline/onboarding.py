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

import csv
import io
import ipaddress
import json
import secrets
import socket
import threading
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

from .identity import valid_fin
from .models import ROLES, STATUSES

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
    live_checked_at TEXT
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
REQUIRED_DOCUMENTS = ("licence", "data_protection_contact", "technical_contact")

# Answers in one place. A question that matches is answered at once; the rest go to staff.
ANSWERS = {
    "format": "Send one row per payment: fin, loan_id, principal, opened, due, amount, paid. Dates are YYYY-MM-DD. Leave 'paid' empty if not yet paid.",
    "test": "Your test key works only in the test area and only with the made-up Fayda numbers 100000000001 to 100000000005.",
    "consent": "No record is requested without the person's approval through a Fayda check. A consent names you, the purpose and an end date of at most 30 days.",
    "fee": "The asking lender pays per check. Part of each fee goes to the lender that answers.",
    "live": "You go live as soon as the conformance checks pass. No meeting is needed.",
    "data": "Records stay in your systems. The service keeps no copy of loan details, and everything is hosted in Ethiopia.",
    "bureau": "Answer only from your own loan records. Never pass on data you obtained from the National Bank's Credit "
              "Reference System: the directive forbids it (CRB/02/2019 Art. 7.12). You must still check that system "
              "before every loan (Art. 8.1); FINline adds to it, it does not replace it.",
}
KEYWORDS = {"bureau": ("bureau", "credit reference", "national bank", "crb"),
            "format": ("format", "column", "csv", "file", "field"), "test": ("test", "sandbox", "key"),
            "consent": ("consent", "approval", "permission"), "fee": ("fee", "price", "cost", "pay"),
            "live": ("go live", "go-live", "production", "how long"), "data": ("data", "store", "copy", "host")}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def check_file(text: str) -> dict:
    """Conformance check for a lender's file. Returns every problem found, with its line."""
    problems: list[str] = []
    reader = csv.DictReader(io.StringIO(text))
    need = ("fin", "loan_id", "principal", "opened", "due", "amount", "paid")
    missing = [c for c in need if c not in (reader.fieldnames or [])]
    if missing:
        return {"passed": False, "rows": 0, "problems": [f"Missing columns: {', '.join(missing)}"]}
    rows = 0
    for n, row in enumerate(reader, start=2):
        rows += 1
        if not valid_fin(row["fin"].strip()):
            problems.append(f"Line {n}: the Fayda number must be 12 digits.")
        for col in ("principal", "amount"):
            try:
                if float(row[col]) <= 0:
                    problems.append(f"Line {n}: {col} must be more than zero.")
            except ValueError:
                problems.append(f"Line {n}: {col} is not a number.")
        dates = {}
        for col in ("opened", "due", "paid"):
            value = row[col].strip()
            if col == "paid" and not value:
                continue
            try:
                dates[col] = date.fromisoformat(value)
            except ValueError:
                problems.append(f"Line {n}: {col} must be a date like 2026-05-31.")
        status = (row.get("status") or "").strip()
        if status and status not in STATUSES:
            problems.append(f"Line {n}: status must be one of {', '.join(STATUSES)}.")
        role = (row.get("role") or "").strip()
        if role and role not in ROLES:
            problems.append(f"Line {n}: role must be one of {', '.join(ROLES)}.")
        if "opened" in dates and "due" in dates and dates["due"] < dates["opened"]:
            problems.append(f"Line {n}: the due date is before the loan was opened.")
        if "opened" in dates and "paid" in dates and dates["paid"] < dates["opened"]:
            problems.append(f"Line {n}: the payment date is before the loan was opened.")
        if len(problems) >= 25:
            problems.append("More problems may follow. Fix these first.")
            break
    if rows == 0:
        problems.append("The file has no rows.")
    return {"passed": not problems, "rows": rows, "problems": problems}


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


def check_live(url: str, api_key: str, *, allow_local: bool = False, transport=None,
               resolve=socket.getaddrinfo) -> dict:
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
                    with client.stream("POST", f"{base}/records", json={"fin": fin},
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


class Onboarding:
    def __init__(self, db) -> None:
        self.db = db
        self.db.add_column("partners", "live_url", "TEXT")   # tables made before version 0.9
        self.db.add_column("partners", "live_checked_at", "TEXT")
        self.db.executescript(SCHEMA)

    # ---- the path --------------------------------------------------------------------
    def request(self, name: str, kind: str, at: datetime | None = None) -> dict:
        if not name.strip():
            raise ValueError("Give the institution's name.")
        hour_ago = (_now() - timedelta(hours=1)).isoformat()
        if self.db.execute("SELECT COUNT(*) AS n FROM partners WHERE requested_at >= ?", (hour_ago,)).fetchone()["n"] >= NEW_PARTNERS_PER_HOUR:
            raise Busy("Too many new requests in the last hour. Try again later.")
        # The partner id is the only pass to this partner's status and test key, so it must not be guessable.
        pid, ts = secrets.token_hex(12), (at or _now()).isoformat()
        self.db.execute("INSERT INTO partners (id, name, kind, requested_at, stage) VALUES (?,?,?,?,?)",
                        (pid, name.strip(), kind.strip() or "lender", ts, "request"))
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
        missing = [d for d in REQUIRED_DOCUMENTS if not str(documents.get(d, "")).strip()]
        if missing:
            self._fail(pid)
            return dict(self.status(pid), accepted=False, missing=missing)
        ts = (at or _now()).isoformat()
        self.db.execute("UPDATE partners SET test_key = ? WHERE id = ?", ("test-" + secrets.token_hex(8), pid))
        self._complete(pid, "documents", "test_area", ts)
        self._complete(pid, "test_area", "conformance", ts)   # the test key is issued at once
        return dict(self.status(pid), accepted=True, missing=[])

    def run_conformance(self, pid: str, file_text: str, at: datetime | None = None) -> dict:
        p = self._partner(pid)
        if p["stage"] != "conformance":
            raise ValueError(f"Conformance checks are not open. This partner is at: {p['stage']}.")
        report = check_file(file_text)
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
        if p["stage"] != "conformance":
            raise ValueError(f"Conformance checks are not open. This partner is at: {p['stage']}.")
        last = p["live_checked_at"]
        if last and (_now() - datetime.fromisoformat(last)).total_seconds() < LIVE_WAIT_SECONDS:
            raise Busy(f"Wait a minute between live checks.")
        self.db.execute("UPDATE partners SET live_checked_at = ? WHERE id = ?", (_now().isoformat(), pid))
        report = check_live(url, api_key, **options)
        if not report["passed"]:
            self._fail(pid)
            return dict(self.status(pid), report=report)
        ts = (at or _now()).isoformat()
        with self.db.transaction():
            self.db.execute("UPDATE partner_stages SET completed_at = ? WHERE partner_id = ? AND stage = 'conformance' "
                            "AND completed_at IS NULL", (ts, pid))
            self.db.execute("UPDATE partners SET stage = 'live', live_at = ?, live_url = ? WHERE id = ?", (ts, url, pid))
            self.db.execute("INSERT INTO partner_stages VALUES (?,?,?,?)", (pid, "live", ts, ts))
        return dict(self.status(pid), report=report)

    def status(self, pid: str) -> dict:
        p = self._partner(pid)
        stages = [dict(r) for r in self.db.execute(
            "SELECT stage, entered_at, completed_at FROM partner_stages WHERE partner_id = ? ORDER BY entered_at", (pid,))]
        stages.sort(key=lambda r: (r["entered_at"], STAGES.index(r["stage"])))   # stages entered in the same instant stay in order
        todo = {"documents": f"Send: {', '.join(REQUIRED_DOCUMENTS)}.",
                "conformance": "Upload a sample file, or give the address of your live connection. "
                               "Either is checked at once, and you go live when it passes.",
                "live": "Connected."}.get(p["stage"], "")
        return {"partner_id": p["id"], "name": p["name"], "stage": p["stage"], "next_step": todo,
                "test_key": p["test_key"], "live": p["stage"] == "live", "failed_attempts": p["failed_attempts"],
                "stages": stages}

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
            "baseline_days": 14,
            "average_days_in_each_stage": {s: round(sum(v) / len(v), 2) for s, v in per_stage.items() if s in ("documents", "conformance")},
            "completed_right_first_time": round(sum(1 for p in live if p["failed_attempts"] == 0) / len(live), 4) if live else None,
            "questions_per_partner": round(len(qs) / len(partners), 2) if partners else None,
            "questions_answered_at_once": round(sum(1 for q in answered if q["answered_by"] == "guide") / len(qs), 4) if qs else None,
            "median_hours_to_answer": round(hours[len(hours) // 2], 2) if hours else None,
        }
