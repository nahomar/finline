"""The 28-fact model as a second silent challenger.

On 263,491 real applicants (docs/large_study.json), a gradient-boosted model with 28 facts put an
18.3% default rate in its riskiest tenth against 3.1% in its safest, clearly better than 7 facts.
This module lets that kind of model run beside the others, silently: it is scored and logged on
every check and compared in GET /v1/models/comparison, but never shown to lenders. Switching a
lender-facing model is a decision for after the pilot, on Ethiopian loans.

It is OFF by default and needs scikit-learn (requirements-train.txt). To run it:

    python -m faydascore.boosted train <folder with the Home Credit files> boosted.pkl
    FAYDASCORE_CHALLENGER2=boosted.pkl FAYDASCORE_CHALLENGER2_SHA256=<the printed checksum> uvicorn faydascore.api:app

A model file is a Python pickle, and loading a pickle runs code. The service loads only a file
whose SHA-256 matches FAYDASCORE_CHALLENGER2_SHA256, so use only files you trained yourself.

The 28 facts are the study's (adapters/homecredit.py), computed here from FaydaScore's own loan
records. Four are approximations, because lenders do not send what the bureau file had:
  months_of_history       months from each loan's opening to its last due date, added up
  max_overdue_amount_ever the largest amount a loan ever had overdue: its late or unpaid instalments
  times_extended          loans marked "restructured"
  kinds_of_credit         1, or 2 when the person has both instalment loans and credit lines
unknown_status_share is always 0: FaydaScore has no unknown months.
"""
from __future__ import annotations

import hashlib
import pickle
import sys
from datetime import date, timedelta
from pathlib import Path

from .models import Loan
from .score import FEATURES as BASE, ScoreResult, facts

EXTRA = ("loans_open_now", "loans_total", "payments_due", "months_of_history", "late_share_last_6m",
         "late_share_last_12m", "late_share_before_12m", "opened_last_90d", "opened_last_180d",
         "opened_last_365d", "days_since_newest_loan", "debt_now", "debt_to_credit", "overdue_amount_now",
         "current_overdue_days", "max_overdue_amount_ever", "times_extended", "kinds_of_credit",
         "avg_loan_size", "newest_to_avg_size", "unknown_status_share")
ALL_FACTS = tuple(BASE) + EXTRA


def _share(late: int, due: int) -> float:
    return late / due if due else 0.0


def extra_facts(loans: list[Loan], as_of: date) -> dict:
    """The 21 extra facts of the large study, from FaydaScore's record format."""
    loans = [l for l in loans if l.own and l.opened <= as_of]   # loans the person guarantees are not theirs
    due = [(l, i) for l in loans for i in l.instalments if i.is_due(as_of)]
    late = lambda i: not i.on_time(as_of)
    in_window = lambda i, lo, hi: (as_of - timedelta(days=hi)) < i.due <= (as_of - timedelta(days=lo))
    open_loans = [l for l in loans if l.is_open(as_of)]
    sizes = [l.principal for l in loans]
    newest = max(loans, key=lambda l: l.opened) if loans else None
    debt = sum(l.balance or 0.0 for l in open_loans)
    credit = sum((l.limit if l.limit is not None else l.principal) for l in open_loans)
    avg = sum(sizes) / len(sizes) if sizes else 0.0
    # past its due date and still unpaid (an instalment due today is not overdue yet)
    unpaid_due = lambda l: [i for i in l.instalments if i.due < as_of and (i.paid is None or i.paid > as_of)]
    return {
        "loans_open_now": len(open_loans),
        "loans_total": len(loans),
        "payments_due": len(due),
        "months_of_history": sum(max(0, ((min(as_of, max((i.due for i in l.instalments), default=l.opened)) - l.opened).days) // 30)
                                 for l in loans),
        "late_share_last_6m": _share(sum(late(i) for _, i in due if in_window(i, 0, 183)), sum(1 for _, i in due if in_window(i, 0, 183))),
        "late_share_last_12m": _share(sum(late(i) for _, i in due if in_window(i, 0, 365)), sum(1 for _, i in due if in_window(i, 0, 365))),
        "late_share_before_12m": _share(sum(late(i) for _, i in due if not in_window(i, 0, 365)),
                                        sum(1 for _, i in due if not in_window(i, 0, 365))),
        "opened_last_90d": sum(1 for l in loans if (as_of - l.opened).days <= 90),
        "opened_last_180d": sum(1 for l in loans if (as_of - l.opened).days <= 180),
        "opened_last_365d": sum(1 for l in loans if (as_of - l.opened).days <= 365),
        "days_since_newest_loan": (as_of - newest.opened).days if newest else 0,
        "debt_now": debt,
        "debt_to_credit": min(debt / credit, 5.0) if credit else 0.0,
        "overdue_amount_now": sum(i.amount for l in open_loans for i in unpaid_due(l)),
        "current_overdue_days": max((l.currently_overdue_days(as_of) for l in open_loans), default=0),
        "max_overdue_amount_ever": max((sum(i.amount for i in l.instalments if i.is_due(as_of) and late(i)) for l in loans), default=0.0),
        "times_extended": sum(1 for l in loans if l.status == "restructured"),
        "kinds_of_credit": 1 + (any(l.limit is not None for l in loans) and any(l.limit is None for l in loans)),
        "avg_loan_size": avg,
        "newest_to_avg_size": (newest.principal / avg) if (newest and avg) else 0.0,
        "unknown_status_share": 0.0,
    }


def all_facts(loans: list[Loan], as_of: date) -> dict:
    f = facts(loans, as_of)
    return {**{k: f[k] for k in BASE}, **extra_facts(loans, as_of)}


def vector(loans: list[Loan], as_of: date) -> list[float]:
    """The 28 facts in model order. A fact that cannot be known yet is NaN, which the model handles."""
    row = all_facts(loans, as_of)
    return [float("nan") if row[k] is None else float(row[k]) for k in ALL_FACTS]


def checksum(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class BoostedChallenger:
    """A gradient-boosted model over the 28 facts. Scores silently; gives no reasons."""

    min_due_instalments = 1

    def __init__(self, bundle: dict) -> None:
        if tuple(bundle["features"]) != ALL_FACTS:
            raise ValueError("Model file does not match this version's 28 facts.")
        self.name, self._model, self.bands = bundle["name"], bundle["model"], bundle["bands"]
        self.evidence = bundle.get("evidence")

    @classmethod
    def from_file(cls, path: str | Path, sha256: str) -> "BoostedChallenger":
        """Loads only a file with the expected checksum: a pickle runs code when it is loaded."""
        try:
            import sklearn  # noqa: F401
        except ImportError as exc:
            raise RuntimeError("The 28-fact challenger needs scikit-learn: pip install -r requirements-train.txt") from exc
        raw = Path(path).read_bytes()
        if not sha256 or hashlib.sha256(raw).hexdigest() != sha256.lower():
            raise ValueError("The model file's SHA-256 does not match FAYDASCORE_CHALLENGER2_SHA256. Not loaded.")
        return cls(pickle.loads(raw))   # noqa: S301 - checked against the expected checksum above

    def score(self, loans: list[Loan], as_of: date) -> ScoreResult:
        f = facts(loans, as_of)
        if f["instalments_due"] < self.min_due_instalments:
            return ScoreResult(False, None, None, facts=f, note="", model=self.name)
        p = float(self._model.predict_proba([vector(loans, as_of)])[0][1])
        total = max(0, min(100, round(100 * p)))
        band = "strong" if total >= self.bands["strong"] else "fair" if total >= self.bands["fair"] else "weak"
        return ScoreResult(True, total, band, facts=f, model=self.name)


def train(folder: str, out: str) -> dict:
    """Fit the 28-fact model on the Home Credit files and save it. Needs pandas, pyarrow, scikit-learn."""
    import numpy as np
    from sklearn.ensemble import HistGradientBoostingClassifier

    from .adapters.homecredit import BASE as HC_BASE, EXTRA as HC_EXTRA, build

    if tuple(HC_BASE) + tuple(HC_EXTRA) != ALL_FACTS:
        raise ValueError("The study's facts and this module's facts no longer match.")
    t = build(folder)
    x, y = t[list(ALL_FACTS)].to_numpy(dtype=float), t["repaid"].to_numpy().astype(int)
    model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, max_leaf_nodes=31,
                                           l2_regularization=1.0, random_state=0).fit(x, y)
    p = model.predict_proba(x)[:, 1]
    q33, q66 = np.quantile(p, [1 / 3, 2 / 3])
    bundle = {"name": "boosted-28-reference", "features": list(ALL_FACTS), "model": model,
              "bands": {"strong": int(round(100 * q66)), "fair": int(round(100 * q33))},
              "report": {"source": "Home Credit Default Risk (public competition data, 2018)", "people": int(len(y))}}
    Path(out).write_bytes(pickle.dumps(bundle))
    return {"file": out, "sha256": checksum(out), "people": int(len(y))}


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "train":
        print(train(sys.argv[2], sys.argv[3]))
    else:
        print("python -m faydascore.boosted train <folder with the Home Credit files> <out.pkl>")
