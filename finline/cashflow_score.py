"""A cash-flow score: 0 to 100 from a wallet or bank statement, for people with no loan history.

It is a separate score. It never changes the repayment score and is never mixed into it (README
rules). It reads only the facts in cashflow.py: dates, amounts, balances and a few neutral kinds.

Two models, the same way the repayment score has two:

  CashflowPoints   v1. A points table anyone can read. It needs no data, so it works on day one.
                   It has not been checked on any real outcomes yet, and every answer says so.
  FittedCashflow   v2. A logistic scorecard fitted on real outcomes: statements of people whose next
                   loan is known to have been repaid or not. A wallet provider or lender with such
                   data runs, inside its own building:
                       python -m finline.cashflow_score train statements.jsonl cashflow_model.json
                   (one JSON object per line: {"transactions": [...], "as_of": "2026-11-01", "repaid": 1})
                   and FINline loads the result with FINLINE_CASHFLOW_MODEL.

Both score in microseconds from the running ledger, so 100 million people a day needs well under
one processor core for the scoring itself (python -m finline.bench --scale).
"""
from __future__ import annotations

import json
import math
import random
import sys
from datetime import date, timedelta

from . import cashflow, logit

FEATURES = ("steady_share", "salary_months", "months_short", "loan_burden", "loans_received",
            "low_balance_share", "bills_paid", "log_income", "airtime_share")


def usable(f: dict) -> bool:
    return f["months_used"] >= 3 and f["transactions"] >= 10


def vector(f: dict) -> list[float]:
    income = f["typical_monthly_income"]
    return [f["income_steady_months"] / max(1, f["months_used"]),
            min(f["income_months_with_salary"], 6),
            f["months_spending_more_than_income"],
            min(f["monthly_loan_repayments_now"] / income, 2.0) if income > 0 else 2.0,
            f["loans_received_in_window"],
            f["share_of_days_with_low_balance"] if f["share_of_days_with_low_balance"] is not None else 0.5,
            min(f["bills_paid"], 12),
            math.log1p(max(0.0, income)),
            f["months_with_airtime"] / max(1, f["months_seen"])]


def _band(score: int) -> str:
    return "strong" if score >= 70 else "fair" if score >= 50 else "weak"


def _not_usable(f: dict, model: str) -> dict:
    return {"usable": False, "score": None, "band": None, "model": model, "reasons": [],
            "note": f"Only {f['months_seen']} months and {f['transactions']} transactions: not enough to judge."}


class CashflowPoints:
    name = "cashflow-points-v1"
    checked_on_real_data = False

    def score(self, f: dict) -> dict:
        if not usable(f):
            return _not_usable(f, self.name)
        steady = f["income_steady_months"] / max(1, f["months_used"])
        income = f["typical_monthly_income"]
        burden = f["monthly_loan_repayments_now"] / income if income > 0 else 1.0
        low = f["share_of_days_with_low_balance"]
        parts = [
            ("STEADY_INCOME", 15 if steady >= 0.8 else 5 if steady >= 0.5 else -10,
             "Money came in steadily." if steady >= 0.5 else "Money coming in was uneven."),
            ("SALARY", 5 if f["income_months_with_salary"] >= 3 else 0, "A salary arrived in most months."),
            ("LEFT_OVER", 10 if f["months_spending_more_than_income"] == 0 else 0 if f["months_spending_more_than_income"] == 1 else -10,
             "Money was left over every month." if f["months_spending_more_than_income"] == 0 else
             f"Spending was more than income in {f['months_spending_more_than_income']} months."),
            ("LOAN_BURDEN", 5 if burden <= 0.2 else 0 if burden <= 0.4 else -10,
             "Loan repayments take a small share of income." if burden <= 0.2 else
             "Loan repayments take a large share of income."),
            ("NEW_LOANS_IN", -10 if f["loans_received_in_window"] >= 3 else 0,
             f"{f['loans_received_in_window']} loans were paid in during the last six months."),
            ("LOW_BALANCE", (-10 if low > 0.5 else 5 if low < 0.2 else 0) if low is not None else 0,
             "The balance was under 100 birr on most days." if (low or 0) > 0.5 else "Usually keeps a balance."),
            ("BILLS", 5 if f["bills_paid"] >= 3 else 0, "Pays bills from the account."),
            ("AIRTIME", 5 if f["months_with_airtime"] >= max(3, f["months_seen"] - 1) else 0,
             "Bought airtime almost every month."),
        ]
        total = max(0, min(100, 50 + sum(p for _, p, _ in parts)))
        top = sorted((x for x in parts if x[1]), key=lambda x: -abs(x[1]))[:3]
        return {"usable": True, "score": total, "band": _band(total), "model": self.name,
                "reasons": [{"code": c, "points": p, "text": t} for c, p, t in top],
                "note": "Not yet checked on real outcomes. A separate view: it never changes the repayment score."}


NAMES = {"steady_share": "How steady money coming in was", "salary_months": "Months with a salary",
         "months_short": "Months spending more than income", "loan_burden": "Share of income going to loans",
         "loans_received": "Loans paid in", "low_balance_share": "Days with a low balance",
         "bills_paid": "Bills paid", "log_income": "Size of income", "airtime_share": "Months with airtime bought"}


class FittedCashflow:
    def __init__(self, model: dict) -> None:
        if model.get("features") != list(FEATURES):
            raise ValueError("This cash-flow model was fitted on different facts.")
        self.model = model
        self.name = model.get("name", "cashflow-scorecard-v2")
        self.checked_on_real_data = bool(model.get("checked_on_real_data", False))

    def score(self, f: dict) -> dict:
        if not usable(f):
            return _not_usable(f, self.name)
        x = vector(f)
        p = logit.predict(self.model, x)
        total = max(0, min(100, round(100 * p)))
        contrib = sorted(zip(FEATURES, logit.parts(self.model, x)), key=lambda c: -abs(c[1]))[:3]
        return {"usable": True, "score": total, "band": _band(total), "model": self.name,
                "reasons": [{"code": n.upper(), "points": round(10 * c, 1),
                             "text": f"{NAMES[n]} {'raised' if c > 0 else 'lowered'} the score."} for n, c in contrib],
                "note": ("Fitted on real outcomes." if self.checked_on_real_data else "Fitted on made-up data.")
                        + " A separate view: it never changes the repayment score."}


def make_statements(n: int, as_of: date, seed: int = 3) -> list[tuple[list[dict], int]]:
    """MADE-UP statements and outcomes, for tests and speed checks only. Each invented person has a
    hidden reliability that shapes their income, spending and balance, and whether they repay."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        r = rng.random()
        rows, bal = [], rng.uniform(50, 3000)
        start = as_of - timedelta(days=200)
        salary = rng.uniform(2000, 20000)
        for m in range(6):
            day = start + timedelta(days=30 * m + rng.randint(0, 3))
            pay = salary * (1 if rng.random() < 0.4 + 0.6 * r else rng.uniform(0.1, 0.6))
            bal += pay
            rows.append({"date": day.isoformat(), "amount": round(pay, 2), "balance": round(bal, 2),
                         "kind": "salary" if r > 0.3 else "transfer"})
            if rng.random() < 0.3 + 0.7 * r:
                rows.append({"date": (day + timedelta(days=1)).isoformat(), "amount": -round(rng.uniform(25, 100), 2),
                             "balance": round(bal, 2), "kind": "airtime"})
            for k in range(rng.randint(3, 8)):
                spend = salary * rng.uniform(0.05, 0.18) * (1.6 - r)
                bal -= spend
                rows.append({"date": (day + timedelta(days=2 + 3 * k)).isoformat(), "amount": -round(spend, 2),
                             "balance": round(bal, 2), "kind": "bill" if k == 0 and r > 0.5 else "merchant"})
            if rng.random() > r:
                rows.append({"date": (day + timedelta(days=25)).isoformat(), "amount": round(salary * 0.3, 2),
                             "balance": round(bal + salary * 0.3, 2), "kind": "loan_in"})
                bal += salary * 0.3
        out.append((rows, int(rng.random() < 0.25 + 0.7 * r)))
    return out


def train(rows: list[tuple[list[dict], date, int]], name: str = "cashflow-scorecard-v2",
          checked_on_real_data: bool = True) -> dict:
    X, y = [], []
    for transactions, as_of, repaid in rows:
        f = cashflow.facts(cashflow.parse(transactions), as_of)
        if usable(f):
            X.append(vector(f))
            y.append(int(repaid))
    model = logit.fit(X, y, list(FEATURES))
    model.update({"name": name, "checked_on_real_data": checked_on_real_data})
    return model


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "train":
        print("python -m finline.cashflow_score train statements.jsonl cashflow_model.json")
        sys.exit(2)
    with open(sys.argv[2], encoding="utf-8") as fh:
        data = [json.loads(line) for line in fh if line.strip()]
    fitted = train([(d["transactions"], date.fromisoformat(d["as_of"]), d["repaid"]) for d in data])
    logit.save(fitted, sys.argv[3])
    print(json.dumps({k: fitted[k] for k in ("name", "people", "positive_share")}, indent=1))
