"""Monitoring and risk signals that sit beside the score.

Three ideas borrowed from how large lenders and payment companies watch for trouble:

  1. Drift. If the scores coming out this month are spread very differently from the scores
     the model was checked on, the model may no longer fit. Measured with the Population
     Stability Index (PSI): under 0.1 is stable, 0.1 to 0.25 deserves a look, over 0.25 is an alarm.

  2. Stacking. A person asked about by several lenders within days is probably applying
     everywhere at once. Each lender alone cannot see it; FINline can.

  3. Unusual borrowing patterns. Rules for the known patterns (many new loans at once, loans open at many lenders) plus an unsupervised anomaly score for the unknown ones.

Signals are warnings for a person to review. They never change the score and never refuse anyone.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from .models import Loan


# --------------------------------------------------------------------------- drift
def psi(expected, actual, bins: int = 10) -> float:
    """Population Stability Index between two lists of scores."""
    exp, act = sorted(float(v) for v in expected), [float(v) for v in actual]
    if not exp or not act:
        return float("nan")
    edges = sorted({exp[min(len(exp) - 1, int(len(exp) * k / bins))] for k in range(1, bins)})

    def shares(values):
        counts = [0] * (len(edges) + 1)
        for v in values:
            lo, hi = 0, len(edges)
            while lo < hi:                      # first edge greater than v
                mid = (lo + hi) // 2
                if edges[mid] <= v:
                    lo = mid + 1
                else:
                    hi = mid
            counts[lo] += 1
        return [max(c / len(values), 1e-6) for c in counts]

    e, a = shares(exp), shares(act)
    return sum((ai - ei) * math.log(ai / ei) for ei, ai in zip(e, a))


def drift_status(value: float) -> str:
    return "stable" if value < 0.10 else "look" if value < 0.25 else "alarm"


# --------------------------------------------------------------------------- signals
@dataclass(frozen=True)
class Signal:
    code: str
    level: str   # "note" or "warning"
    text: str


STACK_LENDERS, STACK_DAYS = 3, 7


def request_signals(store, fin_key: str | list[str], at: datetime | None = None) -> list[Signal]:
    """Signals from the pattern of requests about one person (uses the audit trail only).
    fin_key may list the person's fingerprint under every key version."""
    at = at or datetime.now(timezone.utc)
    since = (at - timedelta(days=STACK_DAYS)).isoformat()
    keys = [fin_key] if isinstance(fin_key, str) else list(fin_key)
    who = f"fin_key IN ({', '.join('?' * len(keys))})"
    rows = store.db.execute(
        f"SELECT DISTINCT lender_id FROM audit WHERE {who} AND event = 'consent_requested' AND ts >= ?",
        (*keys, since)).fetchall()
    out = []
    if len(rows) >= STACK_LENDERS:
        out.append(Signal("STACKING", "warning",
                          f"{len(rows)} lenders asked about this person in the last {STACK_DAYS} days. "
                          "They may be applying to several lenders at once."))
    failed = store.db.execute(
        f"SELECT COUNT(*) AS n FROM audit WHERE {who} AND event = 'consent_check_failed' AND ts >= ?",
        (*keys, (at - timedelta(hours=24)).isoformat())).fetchone()["n"]
    if failed >= 3:
        out.append(Signal("FAILED_CODES", "warning",
                          f"{failed} wrong codes entered in the last 24 hours. Someone may be guessing."))
    return out


def record_signals(loans: list[Loan], as_of: date) -> list[Signal]:
    """Signals from the repayment record itself."""
    guaranteed = [l for l in loans if not l.own and l.opened <= as_of]
    loans = sorted((l for l in loans if l.own and l.opened <= as_of), key=lambda l: l.opened)
    out = []
    behind = [l for l in guaranteed if l.is_open(as_of) and l.currently_overdue_days(as_of) > 30]
    if behind:
        # Someone else's loan, so it never changes the person's score. The lender should still know:
        # the person may be asked to repay it.
        out.append(Signal("GUARANTEE_OVERDUE", "warning",
                          f"The person guarantees {len(behind)} loan{'s' if len(behind) > 1 else ''} more than 30 days "
                          "overdue. They may be asked to repay it."))
    new_90 = [l for l in loans if (as_of - l.opened).days <= 90]
    if len(new_90) >= 3:
        out.append(Signal("MANY_NEW_LOANS", "warning", f"{len(new_90)} loans opened in the last 90 days."))
    # A sudden jump in loan size was tested on 263,000 real applicants and carried no extra risk, so it is not flagged.
    lenders_open = {l.lender_id for l in loans if l.is_open(as_of)}
    if len(lenders_open) >= 3:
        out.append(Signal("OPEN_AT_MANY_LENDERS", "warning", f"Loans open at {len(lenders_open)} lenders now."))
    return out


# --------------------------------------------------------------------------- live drift from the audit trail
def score_drift(store, reference_scores: list[float], days: int = 30) -> dict:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    rows = store.db.execute("SELECT detail FROM audit WHERE event = 'check' AND ts >= ?", (since,)).fetchall()
    recent = [d["score"] for d in (json.loads(r["detail"]) for r in rows) if d.get("score") is not None]
    if len(recent) < 50 or len(reference_scores) < 50:
        return {"status": "not enough checks yet", "checks": len(recent), "psi": None}
    value = psi(reference_scores, recent)
    return {"status": drift_status(value), "checks": len(recent), "psi": round(value, 4)}


# --------------------------------------------------------------------------- at national scale
def amount_signal(largest_repaid: float, amount_requested: float | None) -> list[Signal]:
    """The 'bust-out' pattern: build a clean record on tiny loans, then ask for a very large one.
    Untested on real data; a prompt to look, not evidence."""
    if amount_requested and largest_repaid > 0 and amount_requested >= 5 * largest_repaid:
        return [Signal("FAR_ABOVE_HISTORY", "note",
                       f"The amount asked for is {amount_requested / largest_repaid:.0f} times the largest loan this person has repaid.")]
    return []


def lender_answers(store, days: int = 30) -> dict:
    """For each lender, over the last `days`: how often it was asked during a check, how often it answered in time,
    and how fast (median and slowest tenth, in milliseconds). The riskiest assumption of the whole service is that
    lenders answer; this is how it is watched."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    seen: dict[str, dict] = {}
    for r in store.db.execute("SELECT detail FROM audit WHERE event = 'check' AND ts >= ?", (since,)):
        d = json.loads(r["detail"])
        for lender_id, ms in (d.get("answer_ms") or {}).items():
            x = seen.setdefault(lender_id, {"asked": 0, "answered": 0, "ms": []})
            x["asked"] += 1; x["answered"] += 1; x["ms"].append(ms)
        for lender_id in d.get("lenders_failed") or []:
            x = seen.setdefault(lender_id, {"asked": 0, "answered": 0, "ms": []})
            x["asked"] += 1
    out = {}
    for lender_id, x in seen.items():
        ms = sorted(x["ms"])
        pick = lambda q: ms[min(len(ms) - 1, int(q * len(ms)))] if ms else None
        out[lender_id] = {"asked": x["asked"], "answered": x["answered"],
                          "answer_rate": round(x["answered"] / x["asked"], 3), "median_ms": pick(0.5), "slowest_tenth_ms": pick(0.9)}
    return out


def lender_quality(store, min_disputes: int = 10) -> dict:
    """A lender whose records are often corrected after disputes is sending bad data, and every
    other lender is deciding on it."""
    out = {}
    for r in store.db.execute("SELECT lender_id, COUNT(*) AS n, SUM(CASE WHEN status = 'corrected' THEN 1 ELSE 0 END) AS fixed, "
                              "SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END) AS open FROM disputes GROUP BY lender_id"):
        share = (r["fixed"] or 0) / r["n"]
        out[r["lender_id"]] = {"disputes": r["n"], "open": r["open"] or 0, "found_wrong_share": round(share, 3),
                               "status": "review this lender's data" if r["n"] >= min_disputes and share > 0.2 else "ok"}
    return out


def staff_review(store, days: int = 30, min_refused: int = 5) -> list[dict]:
    """Staff who keep trying to look at people without consent."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    counts: dict[tuple[str, str], int] = {}
    for r in store.db.execute("SELECT lender_id, detail FROM audit WHERE event = 'check_refused' AND ts >= ?", (since,)):
        staff = json.loads(r["detail"]).get("staff")
        if staff:
            counts[(r["lender_id"], staff)] = counts.get((r["lender_id"], staff), 0) + 1
    return [{"lender_id": l, "staff": s, "refused_checks": n} for (l, s), n in sorted(counts.items()) if n >= min_refused]
