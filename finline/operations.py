"""Running the pilot, the way the plan submitted to KAMA describes it (docs/kama-application/answers.md, P2.1 to P2.4).

  - One shared list of requirements (Week 1) and one go/no-go list (Week 4): each item confirmed, changed or open,
    with an owner and a sign-off. The pilot charter is printed from them.
  - Incidents, each with the 24-hour clock for the report to the National Bank (sandbox directive FS/01/2026,
    as docs/sandbox states it).
  - The consent funnel (where people stop, and how long each step takes, on the phone menu and in the app) and the
    time from request to decision. Both come from the audit trail; neither adds personal data.
  - A live view for staff, a weekly report for FaydaVerse and lenders, and the final report: the FINline group
    against the control group, with confidence intervals and the guardrail test.
  - Sample sizes from base rates, for the core metric and the guardrail.

Nothing here changes a score or a decision.
"""
from __future__ import annotations

import json
import math
import secrets
from datetime import datetime, timedelta, timezone
from statistics import NormalDist, median

SCHEMA = """
CREATE TABLE IF NOT EXISTS pilot_items (
    id TEXT PRIMARY KEY,
    list TEXT NOT NULL,
    area TEXT NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL,
    owner TEXT,
    note TEXT,
    signed_by TEXT,
    signed_at TEXT,
    updated_at TEXT NOT NULL,
    position INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS incidents (
    id TEXT PRIMARY KEY,
    opened_at TEXT NOT NULL,
    opened_by TEXT NOT NULL,
    kind TEXT NOT NULL,
    severity TEXT NOT NULL,
    summary TEXT NOT NULL,
    people_affected INTEGER,
    lenders_affected TEXT,
    report_due TEXT NOT NULL,
    reported_at TEXT,
    reported_to TEXT,
    closed_at TEXT,
    outcome TEXT
);
CREATE TABLE IF NOT EXISTS incident_notes (
    incident_id TEXT NOT NULL,
    at TEXT NOT NULL,
    by TEXT NOT NULL,
    note TEXT NOT NULL
);
"""

LISTS = ("requirements", "go_no_go")
STATUSES = {"requirements": ("open", "confirmed", "changed"), "go_no_go": ("not_ready", "ready")}
AREAS = ("technical", "workflow", "operations", "legal", "money", "people")

# Week 1's shared list, as submitted (P2.1). FaydaVerse signs each item off at the week's end.
REQUIREMENTS = [
    ("technical", "Walk through Fayda's test area together: the one-time code, Fayda sign-in and the wallet, with response times, errors and limits"),
    ("technical", "Confirm the price per Fayda check, its currency, and whether a cheaper yes/no check exists"),
    ("technical", "Agree hosting in Ethiopia, the security review, and incident reporting within 24 hours"),
    ("workflow", "Sit with loan officers through real applications: what they check, in which systems, how long, when they ask for collateral"),
    ("workflow", "Map how each lender keeps and exports its loan records; run one sample file through FINline's file check"),
    ("workflow", "Watch applicants complete a Fayda check at a branch and on a phone, noting where they stop"),
    ("operations", "Who answers borrower questions, disputes (5 working days) and complaints (10 working days), and in which languages"),
    ("operations", "Who at FaydaVerse and at each lender approves the pilot"),
    ("legal", "Whether a Fayda-verified consent counts as written consent (CRB/02/2019 Art. 7.1), including repeat-borrowing consents and alerts"),
    ("legal", "Data protection registration with the Ethiopian Communications Authority (Proclamation 1321/2024)"),
    ("legal", "The sandbox route: admission, or written confirmation that it is not needed"),
    ("legal", "How \"no record\" is defined for the core metric"),
]
# Week 4's written go/no-go list, as submitted (P2.4).
GO_NO_GO = [
    ("technical", "Real Fayda working: test area by Week 4, production before the pilot's first day"),
    ("operations", "At least three lenders answering, including one telebirr partner bank"),
    ("legal", "Legal answers in hand, and sandbox admission or written confirmation that it is not needed"),
    ("people", "Texts approved by native speakers; Week 3 pass marks met"),
    ("technical", "Hosting in Ethiopia and the security test passed"),
    ("operations", "Reporting agreed: weekly measures to FaydaVerse and lenders, incidents within 24 hours"),
    ("money", "A signed pilot agreement: data rules, intellectual property and the pilot price"),
]
INCIDENT_KINDS = ("data_exposure", "service_down", "lender_down", "wrong_record", "fraud", "security", "other")
SEVERITIES = ("low", "medium", "high")
REPORT_HOURS = 24


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---- the shared lists --------------------------------------------------------------------------------
class PilotWorkspace:
    def __init__(self, db) -> None:
        self.db = db
        self.db.executescript(SCHEMA)
        if self.db.execute("SELECT COUNT(*) AS n FROM pilot_items").fetchone()["n"] == 0:
            for name, seed in (("requirements", REQUIREMENTS), ("go_no_go", GO_NO_GO)):
                for area, text in seed:
                    self.add(name, area, text)

    def add(self, list_name: str, area: str, text: str, owner: str | None = None) -> dict:
        if list_name not in LISTS:
            raise ValueError(f"The list is one of: {', '.join(LISTS)}.")
        if area not in AREAS:
            raise ValueError(f"The area is one of: {', '.join(AREAS)}.")
        if not text.strip():
            raise ValueError("Say what the item is.")
        pos = self.db.execute("SELECT COALESCE(MAX(position), 0) + 1 AS p FROM pilot_items WHERE list = ?", (list_name,)).fetchone()["p"]
        item_id = secrets.token_hex(4)
        self.db.execute("INSERT INTO pilot_items (id, list, area, text, status, owner, updated_at, position) VALUES (?,?,?,?,?,?,?,?)",
                        (item_id, list_name, area, text.strip()[:400], STATUSES[list_name][0], owner, _now().isoformat(), pos))
        return self.get(item_id)

    def get(self, item_id: str) -> dict:
        r = self.db.execute("SELECT * FROM pilot_items WHERE id = ?", (item_id,)).fetchone()
        if r is None:
            raise KeyError(item_id)
        return dict(r)

    def items(self, list_name: str) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM pilot_items WHERE list = ? ORDER BY position", (list_name,))]

    def update(self, item_id: str, *, status: str | None = None, owner: str | None = None, note: str | None = None) -> dict:
        item = self.get(item_id)
        if status is not None and status not in STATUSES[item["list"]]:
            raise ValueError(f"The status is one of: {', '.join(STATUSES[item['list']])}.")
        changes = {k: v for k, v in (("status", status), ("owner", owner), ("note", note)) if v is not None}
        if changes:   # a change after sign-off needs a new sign-off
            sets = ", ".join(f"{k} = ?" for k in changes)
            self.db.execute(f"UPDATE pilot_items SET {sets}, signed_by = NULL, signed_at = NULL, updated_at = ? WHERE id = ?",
                            (*[str(v)[:400] for v in changes.values()], _now().isoformat(), item_id))
        return self.get(item_id)

    def sign(self, item_id: str, by: str) -> dict:
        item = self.get(item_id)
        if item["list"] == "requirements" and item["status"] == "open":
            raise ValueError("Confirm or change the item before signing it off.")
        if item["list"] == "go_no_go" and item["status"] != "ready":
            raise ValueError("Only an item marked ready can be signed off.")
        if not by.strip():
            raise ValueError("Say who signs it off.")
        self.db.execute("UPDATE pilot_items SET signed_by = ?, signed_at = ? WHERE id = ?", (by.strip()[:120], _now().isoformat(), item_id))
        return self.get(item_id)

    def charter(self) -> dict:
        """The one-page pilot charter (Week 1's deliverable) and the go/no-go state (Week 4's)."""
        req, gng = self.items("requirements"), self.items("go_no_go")
        go = bool(gng) and all(i["status"] == "ready" and i["signed_at"] for i in gng)
        lines = ["# FINline pilot charter", "", f"Printed {_now().date().isoformat()}.", "", "## Requirements (Week 1)", ""]
        for area in AREAS:
            rows = [i for i in req if i["area"] == area]
            if rows:
                lines += [f"**{area.capitalize()}**", ""] + [
                    f"- [{i['status']}{', signed ' + i['signed_by'] if i['signed_by'] else ''}] {i['text']}"
                    + (f" (owner: {i['owner']})" if i["owner"] else "") + (f". Note: {i['note']}" if i["note"] else "") for i in rows] + [""]
        lines += ["## Go/no-go (Week 4)", ""] + [
            f"- [{'GO' if i['status'] == 'ready' and i['signed_at'] else 'not yet'}] {i['text']}"
            + (f" (signed by {i['signed_by']})" if i["signed_by"] else "") for i in gng]
        lines += ["", f"**Decision: {'GO' if go else 'NOT YET: agree a new start date rather than start without every item.'}**"]
        return {"requirements": req, "go_no_go": gng, "open": sum(1 for i in req if i["status"] == "open"),
                "unsigned": sum(1 for i in req + gng if not i["signed_at"]), "go": go, "markdown": "\n".join(lines)}


# ---- incidents ---------------------------------------------------------------------------------------------
class Incidents:
    def __init__(self, db) -> None:
        self.db = db
        self.db.executescript(SCHEMA)

    def open(self, kind: str, severity: str, summary: str, by: str, *, people_affected: int | None = None,
             lenders_affected: list[str] | None = None, at: datetime | None = None) -> dict:
        if kind not in INCIDENT_KINDS:
            raise ValueError(f"The kind is one of: {', '.join(INCIDENT_KINDS)}.")
        if severity not in SEVERITIES:
            raise ValueError(f"The severity is one of: {', '.join(SEVERITIES)}.")
        if not summary.strip():
            raise ValueError("Say what happened.")
        at = at or _now()
        incident_id = "INC-" + secrets.token_hex(3).upper()
        self.db.execute("INSERT INTO incidents (id, opened_at, opened_by, kind, severity, summary, people_affected, lenders_affected, "
                        "report_due) VALUES (?,?,?,?,?,?,?,?,?)",
                        (incident_id, at.isoformat(), by, kind, severity, summary.strip()[:1000], people_affected,
                         json.dumps(sorted(lenders_affected or [])), (at + timedelta(hours=REPORT_HOURS)).isoformat()))
        return self.get(incident_id)

    def get(self, incident_id: str) -> dict:
        r = self.db.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if r is None:
            raise KeyError(incident_id)
        d = dict(r)
        d["lenders_affected"] = json.loads(d["lenders_affected"] or "[]")
        d["notes"] = [dict(n) for n in self.db.execute("SELECT at, by, note FROM incident_notes WHERE incident_id = ? ORDER BY at",
                                                       (incident_id,))]
        now = _now()
        due = datetime.fromisoformat(d["report_due"])
        d["report_overdue"] = d["reported_at"] is None and now > due
        d["hours_to_report"] = None if d["reported_at"] else round((due - now).total_seconds() / 3600, 1)
        return d

    def note(self, incident_id: str, note: str, by: str) -> dict:
        self.get(incident_id)
        if not note.strip():
            raise ValueError("Write the note.")
        self.db.execute("INSERT INTO incident_notes VALUES (?,?,?,?)", (incident_id, _now().isoformat(), by, note.strip()[:1000]))
        return self.get(incident_id)

    def reported(self, incident_id: str, to: str, by: str) -> dict:
        if self.get(incident_id)["reported_at"]:
            raise ValueError("Already reported.")
        self.db.execute("UPDATE incidents SET reported_at = ?, reported_to = ? WHERE id = ?", (_now().isoformat(), to.strip()[:200], incident_id))
        return self.note(incident_id, f"Reported to {to.strip()}", by)

    def close(self, incident_id: str, outcome: str, by: str) -> dict:
        d = self.get(incident_id)
        if d["closed_at"]:
            raise ValueError("Already closed.")
        if not d["reported_at"] and d["severity"] != "low":
            raise ValueError("Report it to the National Bank before closing it.")
        self.db.execute("UPDATE incidents SET closed_at = ?, outcome = ? WHERE id = ?", (_now().isoformat(), outcome.strip()[:1000], incident_id))
        return self.note(incident_id, "Closed: " + outcome.strip(), by)

    def all(self) -> list[dict]:
        return [self.get(r["id"]) for r in self.db.execute("SELECT id FROM incidents ORDER BY opened_at DESC")]

    def report_text(self, incident_id: str) -> str:
        """A first draft of the report to the National Bank. Staff check it, add what is known, and send it."""
        d = self.get(incident_id)
        lines = [f"Incident report: {d['id']}", "",
                 f"Service: FINline (pilot). Opened {d['opened_at'][:16].replace('T', ' ')} UTC by {d['opened_by']}.",
                 f"Kind: {d['kind'].replace('_', ' ')}. Severity: {d['severity']}.", "", "What happened:", d["summary"], "",
                 f"People affected: {d['people_affected'] if d['people_affected'] is not None else 'not yet known'}.",
                 f"Lenders affected: {', '.join(d['lenders_affected']) or 'none known'}.", "", "What we have done:"]
        lines += [f"- {n['at'][:16].replace('T', ' ')} UTC: {n['note']}" for n in d["notes"]] or ["- (add the steps taken)"]
        lines += ["", "What we will do next: (add)", "", "Contact: (the FINline person responsible)"]
        return "\n".join(lines)


# ---- measures from the audit trail ---------------------------------------------------------------------------
def _audit(store, since: str, events: tuple[str, ...]) -> list[dict]:
    marks = ", ".join("?" * len(events))
    return [dict(r) | {"detail": json.loads(r["detail"] or "{}")} for r in store.db.execute(
        f"SELECT ts, event, lender_id, consent_id, detail FROM audit WHERE ts >= ? AND event IN ({marks}) ORDER BY seq", (since, *events))]


def funnel(store, days: int = 7, lender_id: str | None = None) -> dict:
    """Of the consent requests made in the period: how many people saw them (and where), agreed, refused or never
    answered, and the median minutes from request to agreement."""
    since = (_now() - timedelta(days=days)).isoformat()
    rows = _audit(store, since, ("consent_requested", "consent_shown", "consent_given", "consent_withdrawn"))
    by: dict[str, dict] = {}
    for r in rows:
        if r["event"] == "consent_requested":
            if lender_id is None or r["lender_id"] == lender_id:
                by[r["consent_id"]] = {"asked": r["ts"], "seen": set(), "given": None, "refused": False}
        elif r["consent_id"] in by:
            c = by[r["consent_id"]]
            if r["event"] == "consent_shown":
                c["seen"].add(r["detail"].get("channel", "?"))
            elif r["event"] == "consent_given":
                c["given"] = r["ts"]
            elif r["event"] == "consent_withdrawn" and c["given"] is None:
                c["refused"] = True
    asked = list(by.values())
    seen = [c for c in asked if c["seen"] or c["given"]]
    agreed = [c for c in asked if c["given"]]
    minutes = sorted((datetime.fromisoformat(c["given"]) - datetime.fromisoformat(c["asked"])).total_seconds() / 60 for c in agreed)
    share = lambda part, whole: round(len(part) / len(whole), 4) if whole else None
    return {"days": days, "asked": len(asked), "seen": len(seen),
            "seen_on_menu": sum(1 for c in asked if "menu" in c["seen"]), "seen_in_app": sum(1 for c in asked if "app" in c["seen"]),
            "agreed": len(agreed), "refused": sum(1 for c in asked if c["refused"]),
            "no_answer": sum(1 for c in asked if not c["given"] and not c["refused"]),
            "completion_rate": share(agreed, asked), "stopped_after_seeing": len([c for c in seen if not c["given"] and not c["refused"]]),
            "median_minutes_to_agree": round(minutes[len(minutes) // 2], 1) if minutes else None}


def decision_times(store, days: int = 30, lender_id: str | None = None) -> dict:
    """Median hours from a lender's request to its recorded decision, per lender."""
    since = (_now() - timedelta(days=days)).isoformat()
    asked: dict[str, tuple[str, str]] = {}
    hours: dict[str, list[float]] = {}
    for r in _audit(store, since, ("consent_requested", "decision")):
        if lender_id is not None and r["lender_id"] != lender_id:
            continue
        if r["event"] == "consent_requested":
            asked[r["consent_id"]] = (r["ts"], r["lender_id"])
        elif r["consent_id"] in asked:
            start, who = asked[r["consent_id"]]
            hours.setdefault(who, []).append((datetime.fromisoformat(r["ts"]) - datetime.fromisoformat(start)).total_seconds() / 3600)
    return {lender: {"decisions": len(v), "median_hours": round(median(v), 2), "slowest_hours": round(max(v), 2)}
            for lender, v in hours.items()}


# ---- statistics for the pilot ----------------------------------------------------------------------------------
_Z = NormalDist()


def sample_size(p_control: float, p_finline: float, *, alpha: float = 0.05, power: float = 0.8) -> int:
    """People per group to see a difference between two proportions (two-sided test)."""
    if not (0 < p_control < 1 and 0 < p_finline < 1) or p_control == p_finline:
        raise ValueError("Give two different rates between 0 and 1.")
    za, zb = _Z.inv_cdf(1 - alpha / 2), _Z.inv_cdf(power)
    pbar = (p_control + p_finline) / 2
    n = (za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p_control * (1 - p_control) + p_finline * (1 - p_finline))) ** 2
    return math.ceil(n / (p_control - p_finline) ** 2)


def noninferiority_size(p: float, margin: float, *, alpha: float = 0.05, power: float = 0.8) -> int:
    """Repaid first instalments needed per group to show FINline is no worse than control by more than `margin`
    (one-sided test), when both groups truly repay at rate p."""
    if not 0 < p < 1 or not 0 < margin < 1:
        raise ValueError("Give a rate between 0 and 1 and a margin between 0 and 1.")
    za, zb = _Z.inv_cdf(1 - alpha), _Z.inv_cdf(power)
    return math.ceil((za + zb) ** 2 * 2 * p * (1 - p) / margin ** 2)


def compare(x1: int, n1: int, x0: int, n0: int, *, alpha: float = 0.05) -> dict | None:
    """FINline (x1 of n1) against control (x0 of n0): the difference, its confidence interval and a two-sided p-value."""
    if not n1 or not n0:
        return None
    p1, p0 = x1 / n1, x0 / n0
    se = math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
    z = _Z.inv_cdf(1 - alpha / 2)
    pooled = (x1 + x0) / (n1 + n0)
    se0 = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n0))
    p_value = 2 * (1 - _Z.cdf(abs(p1 - p0) / se0)) if se0 > 0 else (1.0 if p1 == p0 else 0.0)
    return {"finline": round(p1, 4), "control": round(p0, 4), "difference": round(p1 - p0, 4),
            "ci_low": round(p1 - p0 - z * se, 4), "ci_high": round(p1 - p0 + z * se, 4), "p_value": round(p_value, 4),
            "n_finline": n1, "n_control": n0}


def final_report(pilot, *, margin: float = 0.05, alpha: float = 0.05) -> dict:
    """The pilot's result: the core metric (approval of applicants with no bureau record), the guardrail (their first
    instalments repaid on time, no worse than control by more than `margin`), and the other measures."""
    rows = [dict(r) for r in pilot.db.execute("SELECT * FROM applications")]
    no_record = [r for r in rows if r["has_bureau_record"] == 0]

    def counts(arm: str, field: str, pool: list[dict], condition=lambda r: True) -> tuple[int, int]:
        mine = [r for r in pool if r["arm"] == arm and condition(r) and r[field] is not None]
        return sum(1 for r in mine if r[field] == 1), len(mine)

    approvals = compare(*counts("finline", "approved", no_record), *counts("control", "approved", no_record), alpha=alpha)
    repaid_f = counts("finline", "first_instalment_on_time", no_record, lambda r: r["approved"] == 1)
    repaid_c = counts("control", "first_instalment_on_time", no_record, lambda r: r["approved"] == 1)
    guard = compare(*repaid_f, *repaid_c, alpha=2 * alpha)   # a one-sided bound at alpha
    verdict_core = None if approvals is None else (
        "more approvals" if approvals["ci_low"] > 0 else "fewer approvals" if approvals["ci_high"] < 0 else "no clear difference yet")
    verdict_guard = None if guard is None else (
        "no worse than control" if guard["ci_low"] > -margin else "cannot yet say it is no worse")
    return {"core": approvals, "core_verdict": verdict_core, "guardrail": guard, "guardrail_margin": margin,
            "guardrail_verdict": verdict_guard, "measures": pilot.metrics(),
            "note": "Normal-approximation intervals. With few repayments observed, read the guardrail as not yet known."}


# ---- pilot settings, set by staff for each sprint ------------------------------------------------------------
SETTINGS_SCHEMA = """
CREATE TABLE IF NOT EXISTS pilot_settings (
    id INTEGER PRIMARY KEY,
    sprint INTEGER,
    max_people_per_lender INTEGER,
    max_checks_30_days INTEGER,
    repeat_on INTEGER NOT NULL,
    alerts_on INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT
);
"""
SPRINTS = {1: "One partner lender, a capped number of applicants, every check watched",
           2: "All partner lenders; the phone menu in full use",
           3: "Full volume, with repeat-borrowing consents and alerts in use",
           4: "Full volume continues",
           5: "First instalments of early loans fall due; disputes and complaints reviewed",
           6: "Final measures, report and a scale-up decision"}


class PilotSettings:
    """The sprint the pilot is in, its caps, and which consents are on. Unset values fall back to the server's own
    settings (FINLINE_MAX_PEOPLE_PER_LENDER and the rest). Alerts stay off for real people unless the server allows
    them (FINLINE_ALERT_CONSENTS): a sprint can switch them off, never on past that."""

    def __init__(self, db) -> None:
        self.db = db
        self.db.executescript(SETTINGS_SCHEMA)

    def get(self) -> dict:
        r = self.db.execute("SELECT * FROM pilot_settings WHERE id = 1").fetchone()
        if r is None:
            return {"sprint": None, "sprint_plan": None, "max_people_per_lender": None, "max_checks_30_days": None,
                    "repeat_on": True, "alerts_on": True, "updated_at": None, "updated_by": None}
        d = dict(r)
        d.pop("id")
        d["repeat_on"], d["alerts_on"] = bool(d["repeat_on"]), bool(d["alerts_on"])
        d["sprint_plan"] = SPRINTS.get(d["sprint"])
        return d

    def set(self, *, sprint: int | None, max_people_per_lender: int | None, max_checks_30_days: int | None,
            repeat_on: bool, alerts_on: bool, by: str) -> dict:
        if sprint is not None and sprint not in SPRINTS:
            raise ValueError("The sprint is 1 to 6, or none before the pilot starts.")
        for v in (max_people_per_lender, max_checks_30_days):
            if v is not None and v < 1:
                raise ValueError("A cap is at least 1, or none.")
        self.db.execute("INSERT INTO pilot_settings VALUES (1,?,?,?,?,?,?,?) ON CONFLICT (id) DO UPDATE SET sprint = excluded.sprint, "
                        "max_people_per_lender = excluded.max_people_per_lender, max_checks_30_days = excluded.max_checks_30_days, "
                        "repeat_on = excluded.repeat_on, alerts_on = excluded.alerts_on, updated_at = excluded.updated_at, "
                        "updated_by = excluded.updated_by",
                        (sprint, max_people_per_lender, max_checks_30_days, int(repeat_on), int(alerts_on), _now().isoformat(), by))
        return self.get()


# ---- Week 3: testing with people ----------------------------------------------------------------------------
STUDY_SCHEMA = """
CREATE TABLE IF NOT EXISTS study_sessions (
    id TEXT PRIMARY KEY,
    participant TEXT NOT NULL,
    role TEXT NOT NULL,
    channel TEXT NOT NULL,
    language TEXT NOT NULL,
    tasks TEXT NOT NULL,
    seconds INTEGER,
    answers TEXT NOT NULL,
    can_explain INTEGER,
    notes TEXT,
    at TEXT NOT NULL
);
"""
STUDY_TASKS = {"applicant": ("approve_request", "read_record", "dispute_entry", "lock_record"),
               "officer": ("run_check", "read_reasons", "decide")}
TASK_RESULTS = ("unaided", "helped", "failed", "not_tried")
STUDY_CHANNELS = ("menu", "app", "console", "own_system")
QUESTIONS = ("Which lender asked to see your record?", "What will it see, and for how long?",
             "How do you say no, or stop it later?", "Was anything hard or confusing?", "Would you use it again? Why?")
PASS_SHARE = 0.8   # at least 8 in 10 applicants finish consent unaided and can explain what they agreed to


class Study:
    """Week 3's sessions, as submitted (P2.3). Participants are codes, never names."""

    def __init__(self, db) -> None:
        self.db = db
        self.db.executescript(STUDY_SCHEMA)

    def add(self, *, participant: str, role: str, channel: str, language: str, tasks: dict, seconds: int | None,
            answers: list[str], can_explain: bool | None, notes: str = "") -> dict:
        if role not in STUDY_TASKS:
            raise ValueError("The role is applicant or officer.")
        if channel not in STUDY_CHANNELS:
            raise ValueError(f"The channel is one of: {', '.join(STUDY_CHANNELS)}.")
        if not participant.strip() or len(participant) > 20 or " " in participant.strip():
            raise ValueError("Use a short participant code such as P07, never a name.")
        bad = [t for t, r in tasks.items() if t not in STUDY_TASKS[role] or r not in TASK_RESULTS]
        if bad:
            raise ValueError(f"Unknown task or result: {', '.join(bad)}.")
        sid = secrets.token_hex(4)
        self.db.execute("INSERT INTO study_sessions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (sid, participant.strip(), role, channel, language[:5], json.dumps(tasks), seconds,
                         json.dumps([a[:500] for a in answers[:len(QUESTIONS)]]), None if can_explain is None else int(can_explain),
                         notes[:1000], _now().isoformat()))
        return self.get(sid)

    def get(self, sid: str) -> dict:
        r = self.db.execute("SELECT * FROM study_sessions WHERE id = ?", (sid,)).fetchone()
        if r is None:
            raise KeyError(sid)
        d = dict(r)
        d["tasks"], d["answers"] = json.loads(d["tasks"]), json.loads(d["answers"])
        d["can_explain"] = None if d["can_explain"] is None else bool(d["can_explain"])
        return d

    def all(self) -> list[dict]:
        return [self.get(r["id"]) for r in self.db.execute("SELECT id FROM study_sessions ORDER BY at")]

    def summary(self) -> dict:
        rows = self.all()
        apps = [r for r in rows if r["role"] == "applicant"]
        offs = [r for r in rows if r["role"] == "officer"]
        consent_ok = [r for r in apps if r["tasks"].get("approve_request") == "unaided" and r["can_explain"]]
        share = round(len(consent_ok) / len(apps), 4) if apps else None
        officers_ok = all(r["tasks"].get("run_check") == "unaided" for r in offs) if offs else None
        per_task = {}
        for role, tasks in STUDY_TASKS.items():
            for t in tasks:
                done = [r["tasks"][t] for r in rows if r["role"] == role and t in r["tasks"]]
                per_task[t] = {res: done.count(res) for res in TASK_RESULTS if done.count(res)}
        times = sorted(r["seconds"] for r in apps if r["seconds"])
        return {"applicants": len(apps), "officers": len(offs),
                "basic_phone_share": round(sum(1 for r in apps if r["channel"] == "menu") / len(apps), 4) if apps else None,
                "consent_unaided_and_explained": share, "applicant_pass": None if share is None else share >= PASS_SHARE,
                "officers_unaided": officers_ok, "tasks": per_task,
                "median_seconds": times[len(times) // 2] if times else None,
                "languages": sorted({r["language"] for r in rows}), "questions": list(QUESTIONS),
                "pass_marks": f"At least {PASS_SHARE:.0%} of applicants finish consent unaided and can explain what they agreed to; "
                              "every loan officer completes a check without help."}
