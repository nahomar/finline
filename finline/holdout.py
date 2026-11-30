"""Test the score on a lender's own past loans: Week 3's "lender managers review the score's results on their own
held-back past loans, and set their cut-offs", and the check that Week 2's fitted score needs.

Each past loan is treated as an application on the day it was opened. The score is worked out from the person's
other loans at that lender as they stood that day (later payments are not seen), and set against what happened to
the loan: repaid, or "went bad" (an instalment more than `bad_days` late or still unpaid past that, or a loan
written off, settled for less or sent to collections).

The file is read in memory and nothing is kept. Only the lender's own loans are used, so a person's history here
is shorter than FINline's real check, which sees every lender: the results understate the score.
"""
from __future__ import annotations

import math
from dataclasses import replace
from datetime import date

from .backtest import auc
from .fairness import report as fairness_report
from .models import SERIOUS, Loan
from .score import score

BANDS = (("strong", 75, 101), ("fair", 55, 75), ("weak", 0, 55))


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if not n:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)


def went_bad(loan: Loan, as_of: date, bad_days: int) -> bool | None:
    """True if the loan went bad, False if it was repaid or is on track, None if nothing was due yet."""
    if loan.status in SERIOUS:
        return True
    due = [i for i in loan.instalments if i.is_due(as_of)]
    if not due:
        return None
    return any(i.days_late(as_of) > bad_days for i in due)


def cases(loans_by_person: dict[str, list[Loan]], as_of: date, bad_days: int = 30) -> list[dict]:
    out = []
    for fin, loans in loans_by_person.items():
        for loan in loans:
            if not loan.own:
                continue
            bad = went_bad(loan, as_of, bad_days)
            if bad is None:
                continue
            # No look-ahead: only loans opened before this one, seen as they stood that day. A loan's status (written
            # off, restructured) carries no date, so it may have happened later: it is left out of the history.
            history = [replace(l, status="normal") for l in loans if l is not loan and l.opened < loan.opened]
            result = score(history, loan.opened)
            out.append({"fin": fin, "opened": loan.opened, "usable": result.usable, "score": result.score,
                        "band": result.band, "repaid": not bad, "principal": loan.principal})
    return out


def run(loans_by_person: dict[str, list[Loan]], *, as_of: date | None = None, bad_days: int = 30,
        groups: dict[str, str] | None = None, cutoff: float = 55) -> dict:
    as_of = as_of or date.today()
    all_cases = cases(loans_by_person, as_of, bad_days)
    scored = [c for c in all_cases if c["usable"]]
    if not all_cases:
        raise ValueError("No loan in the file has an instalment due yet, so nothing can be tested.")
    a = auc([c["score"] for c in scored], [c["repaid"] for c in scored]) if scored else float("nan")
    by_band = []
    for name, lo, hi in BANDS:
        rows = [c for c in scored if lo <= c["score"] < hi]
        bad = sum(1 for c in rows if not c["repaid"])
        by_band.append({"band": name, "loans": len(rows), "went_bad": bad,
                        "bad_rate": round(bad / len(rows), 4) if rows else None, "range": _wilson(bad, len(rows))})
    cutoffs = []
    for c_off in range(30, 90, 5):
        approved = [c for c in scored if c["score"] >= c_off]
        bad = sum(1 for c in approved if not c["repaid"])
        cutoffs.append({"approve_from": c_off, "approved_share": round(len(approved) / len(scored), 4) if scored else None,
                        "bad_rate_of_approved": round(bad / len(approved), 4) if approved else None})
    out = {
        "as_of": as_of.isoformat(), "bad_days": bad_days, "loans_tested": len(all_cases), "scored": len(scored),
        "not_enough_history": len(all_cases) - len(scored),
        "first_loans": sum(1 for c in all_cases if not c["usable"]),
        "bad_rate_overall": round(sum(1 for c in all_cases if not c["repaid"]) / len(all_cases), 4),
        "auc": None if math.isnan(a) else round(a, 4), "by_band": by_band, "cutoffs": cutoffs,
        "outcomes": [(c["score"], 0 if c["repaid"] else 1) for c in scored],   # for calibration; scores and outcomes only
        "note": ("Each loan is scored from the person's earlier loans at this lender only, as they stood the day it was "
                 "opened. FINline's real check also sees other lenders, so these results understate it. AUC: 0.5 is no "
                 "better than chance, 1.0 is perfect."),
    }
    if groups:
        rows = [{"score": c["score"], "repaid": c["repaid"], "group": groups[c["fin"]]} for c in scored if c["fin"] in groups]
        out["fairness"] = fairness_report(rows, cutoff) if rows else None
    return out
