"""Scoring.

Two models share one interface, the way lenders in mature markets run a "champion" and a
"challenger" side by side:

  PointsTable      v1. A hand-written points table anyone can read. Needs no data to start.
  FittedScorecard  v2. Weights learned from real past loans (see train.py). The weights are
                   stored in a small JSON file, so no data ships with the service.

Both use repayment facts only, and both return the reasons that moved the score most, so a
credit officer can explain it and a borrower can see what to change.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Protocol

from .models import Loan

STATUS_ORDER = ("normal", "restructured", "settled", "in_collection", "written_off")   # least to most serious

BASE = 50


@dataclass(frozen=True)
class Reason:
    code: str
    points: int
    text: str                 # in English, as lenders see it
    key: str = ""             # the text's key in i18n.TEXT, so it can be shown in any language
    values: tuple = ()        # the numbers in it, as (name, value) pairs

    def text_in(self, lang: str = "en") -> str:
        from .i18n import t
        return t(self.key, lang, **dict(self.values)) if self.key else self.text


def _why(code: str, points: int, key: str, **values) -> Reason:
    from .i18n import t
    return Reason(code, points, t(key, "en", **values), key, tuple(values.items()))


@dataclass(frozen=True)
class ScoreResult:
    usable: bool
    score: int | None
    band: str | None                 # "strong", "fair", "weak"
    reasons: tuple[Reason, ...] = ()
    facts: dict = field(default_factory=dict)
    note: str = ""
    model: str = ""


class ScoreModel(Protocol):
    name: str

    def score(self, loans: list[Loan], as_of: date) -> ScoreResult: ...


def band_evidence(model, band: str | None) -> dict | None:
    """How people in this band repaid their next loan when the model was tested, so a lender can
    set its own cut-off. Always says where it was measured. None when nothing was measured."""
    ev = getattr(model, "evidence", None)
    if not ev or band not in ev["bands"]:
        return None
    people, repaid = ev["bands"][band]
    return {"band": band, "people_measured": people, "repaid_next_loan": repaid,
            "did_not_repay_per_100": round(100 * (1 - repaid)),
            "measured_on": ev["measured_on"], "checked_in_ethiopia": False}


NO_HISTORY = ("Not enough repayment history to score. Offer the starter path: "
              "a small first loan whose repayment creates the record.")


def facts(loans: list[Loan], as_of: date) -> dict:
    # Only the person's own loans describe how they repay. Loans they guarantee are counted
    # separately and never move the score.
    guaranteed = [l for l in loans if not l.own and l.opened <= as_of]
    loans = sorted((l for l in loans if l.own and l.opened <= as_of), key=lambda l: l.opened)
    due = [i for l in loans for i in l.instalments if i.is_due(as_of)]
    repaid = [l for l in loans if l.repaid_in_full(as_of)]
    open_loans = [l for l in loans if l.is_open(as_of)]
    delays = [l.worst_delay(as_of) for l in loans if any(i.is_due(as_of) for i in l.instalments)]
    recent = delays[-3:]
    return {
        "loans_total": len(loans),
        "loans_repaid": len(repaid),
        "instalments_due": len(due),
        "on_time_share": (sum(1 for i in due if i.on_time(as_of)) / len(due)) if due else None,
        "longest_delay_days": max(delays, default=0),
        "last_loan_delay_days": delays[-1] if delays else 0,
        "recent_avg_delay_days": (sum(recent) / len(recent)) if recent else 0.0,
        "days_since_last_activity": (as_of - max(l.last_activity(as_of) for l in loans)).days if loans else None,
        "largest_loan_repaid": max((l.principal for l in repaid), default=0.0),
        "loans_open_now": len(open_loans),
        "worst_current_overdue_days": max((l.currently_overdue_days(as_of) for l in open_loans), default=0),
        "lenders": sorted({l.lender_id for l in loans}),
        "worst_status": max((l.status for l in loans), key=STATUS_ORDER.index, default="normal"),
        "group_loans": sum(1 for l in loans if l.group_id),
        "group_loans_repaid": sum(1 for l in repaid if l.group_id),
        "guarantees_open": sum(1 for l in guaranteed if l.is_open(as_of)),
        "guarantees_overdue_30": sum(1 for l in guaranteed if l.is_open(as_of) and l.currently_overdue_days(as_of) > 30),
        # reported only when lenders send them; the large study showed these matter most
        "debt_now": sum(l.balance for l in open_loans if l.balance is not None) if any(l.balance is not None for l in open_loans) else None,
        "debt_to_limit": (sum(l.balance or 0 for l in open_loans if l.limit) / sum(l.limit for l in open_loans if l.limit))
                         if any(l.limit for l in open_loans) else None,
    }


_facts = facts  # kept for older imports


def _delay_why(d: float, status: str = "normal") -> tuple[str, dict]:
    """The text key (and its numbers) for the longest delay, or for a loan that ended badly."""
    if status != "normal":
        return f"why.status_{status}", {}
    return ("why.no_long_delay", {}) if d <= 7 else ("why.longest_delay", {"days": int(d)})


# ------------------------------------------------------------------------------- v1
class PointsTable:
    """Starts at 50 and adds or removes points for six things."""

    name = "points-table-v1"
    min_due_instalments = 3
    # From docs/MODEL_CARD.md. Replace with the pilot lender's back-test when it exists.
    evidence = {"measured_on": "2,166 customers of one Nigerian digital lender, 2016 to 2017 (public SuperLender data). "
                               "Not yet checked on Ethiopian loans.",
                "bands": {"strong": (1590, 0.871), "fair": (318, 0.745), "weak": (258, 0.566)}}

    def score(self, loans: list[Loan], as_of: date) -> ScoreResult:
        f = facts(loans, as_of)
        if f["instalments_due"] < self.min_due_instalments:
            return ScoreResult(False, None, None, facts=f, note=NO_HISTORY, model=self.name)
        parts: list[Reason] = []

        n = f["loans_repaid"]
        parts.append(_why("REPAID_LOANS", min(n, 10) * 2, "why.repaid_one" if n == 1 else "why.repaid_many", n=n))

        share = f["on_time_share"]
        pts = round(max(-25.0, min(25.0, (share - 0.70) / 0.30 * 25)))
        parts.append(_why("ON_TIME_SHARE", pts, "why.on_time", pct=f"{share * 100:.0f}"))

        d = f["longest_delay_days"]
        key, values = _delay_why(d, f["worst_status"])
        parts.append(_why("LONGEST_DELAY", 0 if d <= 7 else -8 if d <= 30 else -18 if d <= 90 else -30, key, **values))

        r = f["days_since_last_activity"]
        parts.append(_why("RECENCY", 5 if r <= 180 else 0 if r <= 365 else -5,
                          "why.recent" if r <= 180 else "why.old" if r > 365 else "why.mid"))

        o = f["loans_open_now"]
        parts.append(_why("OPEN_LOANS", 0 if o <= 1 else -5 if o == 2 else -12,
                          "why.one_open" if o <= 1 else "why.many_open", **({} if o <= 1 else {"n": o})))

        od = f["worst_current_overdue_days"]
        parts.append(_why("CURRENTLY_OVERDUE", -20 if od > 30 else -8 if od > 7 else 0,
                          "why.nothing_overdue" if od <= 7 else "why.overdue", **({} if od <= 7 else {"days": od})))

        total = max(0, min(100, BASE + sum(p.points for p in parts)))
        band = "strong" if total >= 75 else "fair" if total >= 55 else "weak"
        top = sorted((p for p in parts if p.points != 0), key=lambda p: -abs(p.points))[:3]
        return ScoreResult(True, total, band, reasons=tuple(top), facts=f, model=self.name)


# ------------------------------------------------------------------------------- v2
FEATURES = ("loans_repaid", "on_time_share", "longest_delay_days", "last_loan_delay_days",
            "recent_avg_delay_days", "days_since_last_activity", "largest_loan_repaid")
LOGGED = {"loans_repaid", "longest_delay_days", "last_loan_delay_days", "recent_avg_delay_days",
          "days_since_last_activity", "largest_loan_repaid"}


def feature_vector(f: dict) -> list[float]:
    return [math.log1p(float(f[k])) if k in LOGGED else float(f[k]) for k in FEATURES]


def _reason_why(key: str, f: dict) -> tuple[str, dict]:
    """The text key and numbers for one of the fitted model's reasons."""
    if key == "loans_repaid":
        n = f["loans_repaid"]
        return ("why.repaid_one" if n == 1 else "why.repaid_many"), {"n": n}
    if key == "on_time_share":
        return "why.on_time", {"pct": f"{f['on_time_share'] * 100:.0f}"}
    if key == "longest_delay_days":
        return _delay_why(f["longest_delay_days"], f.get("worst_status", "normal"))
    if key == "last_loan_delay_days":
        d = f["last_loan_delay_days"]
        return ("why.last_on_time", {}) if d <= 3 else ("why.last_late", {"days": int(d)})
    if key == "recent_avg_delay_days":
        d = f["recent_avg_delay_days"]
        return ("why.recent_on_time", {}) if d <= 3 else ("why.recent_late", {"days": f"{d:.0f}"})
    if key == "days_since_last_activity":
        return "why.last_activity", {"days": f["days_since_last_activity"]}
    return "why.largest_repaid", {"amount": f"{f['largest_loan_repaid']:,.0f}"}


class FittedScorecard:
    """A logistic scorecard. The score is the estimated chance of repaying, times 100."""

    min_due_instalments = 1

    def __init__(self, spec: dict) -> None:
        self.spec = spec
        self.name = spec["name"]
        if tuple(spec["features"]) != FEATURES:
            raise ValueError("Model file does not match this version's features.")
        # train.py cuts the bands at the thirds of the scores, so each band is one third.
        report = spec.get("report", {})
        thirds = report.get("repaid_share_by_third")
        self.evidence = None
        if thirds and report.get("people_scored"):
            each = round(report["people_scored"] / 3)
            self.evidence = {"measured_on": f"{report['people_scored']:,} people in: {report.get('source', 'the training file')}. "
                                            "Not yet checked on Ethiopian loans.",
                             "bands": {"strong": (each, thirds["top"]), "fair": (each, thirds["middle"]),
                                       "weak": (each, thirds["bottom"])}}

    @classmethod
    def from_file(cls, path: str | Path) -> "FittedScorecard":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def probability(self, f: dict) -> tuple[float, list[float]]:
        s = self.spec
        x = feature_vector(f)
        parts = [c * (v - m) / sd for c, v, m, sd in zip(s["coef"], x, s["mean"], s["std"])]
        z = s["intercept"] + sum(parts)
        return 1.0 / (1.0 + math.exp(-z)), parts

    def score(self, loans: list[Loan], as_of: date) -> ScoreResult:
        f = facts(loans, as_of)
        if f["instalments_due"] < self.min_due_instalments:
            return ScoreResult(False, None, None, facts=f, note=NO_HISTORY, model=self.name)
        p, parts = self.probability(f)
        total = max(0, min(100, round(100 * p)))
        cut = self.spec["bands"]
        band = "strong" if total >= cut["strong"] else "fair" if total >= cut["fair"] else "weak"
        ranked = sorted(zip(FEATURES, parts), key=lambda kv: -abs(kv[1]))[:3]
        reasons = []
        for k, v in ranked:
            if abs(v) >= 0.02:
                key, values = _reason_why(k, f)
                reasons.append(_why(k.upper(), round(v * 10), key, **values))
        reasons = tuple(reasons)
        return ScoreResult(True, total, band, reasons=reasons, facts=f, model=self.name)


REFERENCE_MODEL = Path(__file__).resolve().parent / "model_files" / "scorecard_v2_reference.json"


def load_model(name: str) -> ScoreModel:
    """'v1' = the points table. 'v2' = the fitted scorecard shipped as a reference. A path = your own model file."""
    if name in ("v1", PointsTable.name):
        return PointsTable()
    if name == "v2":
        return FittedScorecard.from_file(REFERENCE_MODEL)
    return FittedScorecard.from_file(name)


def score(loans: list[Loan], as_of: date) -> ScoreResult:
    """Shortcut: score with the v1 points table."""
    return PointsTable().score(loans, as_of)
