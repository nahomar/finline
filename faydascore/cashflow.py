"""A cash-flow view: what a person's mobile wallet or bank statement says about money coming in and going out.

Why: most Ethiopians who have never borrowed still have a telebirr, M-Pesa or bank account. Their
statement shows whether money comes in steadily and how much is left each month. Lenders in the
United States now use this ("cash-flow underwriting") for people with no credit file.

Rules this module keeps:
  - It is a separate view. It never changes the repayment score, and the score never uses it.
  - Only dates, amounts, balances and a short list of neutral kinds are read. Descriptions,
    counterparties and merchant names are dropped on arrival, so nothing can reveal religion,
    health, politics or who the person sends money to.
  - Nothing is stored. The statement is read, summarised and dropped.
  - Money borrowed (loan_in) is not counted as income.

Statement format (JSON list, or CSV with these columns):
  date      YYYY-MM-DD
  amount    birr; positive = in, negative = out
  balance   optional, the balance after the transaction
  kind      optional, one of KINDS; anything else counts as "other"
"""
from __future__ import annotations

import csv
import io
import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

KINDS = ("salary", "transfer", "merchant", "airtime", "bill", "cash", "loan_in", "loan_repayment", "other")
MAX_ROWS = 10_000
WINDOW_DAYS = 180
AFFORDABLE_SHARE = 0.30      # an instalment up to 30% of typical monthly income, less loans already being repaid
LOW_BALANCE = 100.0          # birr


@dataclass(frozen=True)
class Txn:
    day: date
    amount: float
    balance: float | None = None
    kind: str = "other"


class WalletConnector(Protocol):
    """How a wallet or bank would send a statement directly, with the person's consent. None is
    connected yet: telebirr, M-Pesa and the banks have no public statement interface for this."""
    wallet_id: str

    def statement(self, fin: str, since: date) -> list[Txn]: ...


def parse(rows: list[dict]) -> list[Txn]:
    """Read only the fields this module uses; everything else in a row is ignored and dropped."""
    if len(rows) > MAX_ROWS:
        raise ValueError(f"At most {MAX_ROWS} transactions per statement.")
    out = []
    for n, r in enumerate(rows, start=1):
        try:
            day = date.fromisoformat(str(r["date"]).strip())
            amount = float(r["amount"])
            bal = r.get("balance")
            balance = float(bal) if bal not in (None, "") else None
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError(f"Transaction {n}: needs a date like 2026-05-31 and an amount ({exc}).") from exc
        kind = str(r.get("kind") or "other").strip().lower()
        out.append(Txn(day, amount, balance, kind if kind in KINDS else "other"))
    return out


def parse_csv(text: str) -> list[Txn]:
    return parse(list(csv.DictReader(io.StringIO(text))))


def _month(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def facts(txns: list[Txn], as_of: date) -> dict:
    start = as_of - timedelta(days=WINDOW_DAYS)
    window = [t for t in txns if start < t.day <= as_of]
    months = sorted({_month(t.day) for t in window})
    # the first and last months are usually partial; use whole months when there are enough
    whole = months[1:-1] if len(months) >= 4 else months
    income = lambda t: t.amount > 0 and t.kind != "loan_in"
    spend = lambda t: t.amount < 0 and t.kind != "loan_repayment"
    by_month_in = {m: sum(t.amount for t in window if income(t) and _month(t.day) == m) for m in whole}
    by_month_out = {m: -sum(t.amount for t in window if spend(t) and _month(t.day) == m) for m in whole}
    by_month_loans = {m: -sum(t.amount for t in window if t.kind == "loan_repayment" and _month(t.day) == m) for m in whole}
    inflows = list(by_month_in.values())
    typical_in = statistics.median(inflows) if inflows else 0.0
    steady = sum(1 for v in inflows if typical_in > 0 and v >= 0.5 * typical_in)
    net = [by_month_in[m] - by_month_out[m] - by_month_loans[m] for m in whole]
    balances = [t.balance for t in window if t.balance is not None]
    loans_now = statistics.mean(by_month_loans.values()) if by_month_loans else 0.0
    affordable = max(0.0, AFFORDABLE_SHARE * typical_in - loans_now)
    salary_months = len({_month(t.day) for t in window if t.kind == "salary" and t.amount > 0})
    return {
        "transactions": len(window),
        "months_seen": len(months),
        "months_used": len(whole),
        "typical_monthly_income": round(typical_in, 2),
        "income_steady_months": steady,
        "income_months_with_salary": salary_months,
        "typical_monthly_spending": round(statistics.median(by_month_out.values()), 2) if by_month_out else 0.0,
        "typical_monthly_left_over": round(statistics.median(net), 2) if net else 0.0,
        "months_spending_more_than_income": sum(1 for v in net if v < 0),
        "monthly_loan_repayments_now": round(loans_now, 2),
        "loans_received_in_window": sum(1 for t in window if t.kind == "loan_in" and t.amount > 0),
        "bills_paid": sum(1 for t in window if t.kind == "bill" and t.amount < 0),
        "lowest_balance": round(min(balances), 2) if balances else None,
        "share_of_days_with_low_balance": _low_balance_share(window, start, as_of) if balances else None,
        "affordable_monthly_instalment": round(affordable, 2),
    }


def _low_balance_share(window: list[Txn], start: date, as_of: date) -> float | None:
    """Share of days ending below LOW_BALANCE birr, carrying the last known balance forward."""
    known = sorted((t for t in window if t.balance is not None), key=lambda t: t.day)
    if not known:
        return None
    end_of_day: dict[date, float] = {}
    for t in known:
        end_of_day[t.day] = t.balance          # the day's last transaction wins
    day, last, low, days = known[0].day, None, 0, 0
    while day <= as_of:
        last = end_of_day.get(day, last)
        if last is not None:
            days += 1
            low += last < LOW_BALANCE
        day += timedelta(days=1)
    return round(low / days, 3) if days else None


def view(f: dict) -> dict:
    """A plain summary for the lender: a label, the reasons behind it, and what can be afforded."""
    if f["months_used"] < 3 or f["transactions"] < 10:
        return {"label": "too little data", "reasons": [f"Only {f['months_seen']} months and {f['transactions']} "
                                                        "transactions in the last six months: not enough to judge."],
                "affordable_monthly_instalment": None}
    reasons = []
    steady_share = f["income_steady_months"] / f["months_used"]
    if steady_share >= 0.8:
        reasons.append(f"Money came in steadily: {f['income_steady_months']} of {f['months_used']} whole months "
                       "at least half the usual amount.")
    else:
        reasons.append(f"Money coming in was uneven: only {f['income_steady_months']} of {f['months_used']} whole months "
                       "reached half the usual amount.")
    if f["income_months_with_salary"]:
        reasons.append(f"A salary arrived in {f['income_months_with_salary']} months.")
    if f["months_spending_more_than_income"]:
        reasons.append(f"Spending was more than money in during {f['months_spending_more_than_income']} months.")
    else:
        reasons.append("Money was left over every month.")
    if f["loans_received_in_window"]:
        reasons.append(f"{f['loans_received_in_window']} loans were paid into the account in the last six months.")
    if f["share_of_days_with_low_balance"] is not None and f["share_of_days_with_low_balance"] > 0.5:
        reasons.append(f"The balance was under {LOW_BALANCE:.0f} birr on most days.")
    label = "steady" if steady_share >= 0.8 and f["months_spending_more_than_income"] <= 1 else "uneven"
    return {"label": label, "reasons": reasons, "affordable_monthly_instalment": f["affordable_monthly_instalment"]}
