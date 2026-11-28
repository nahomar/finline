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
WINDOW_MONTHS = 7               # the current month and the six before it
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


def _months_back(as_of: date, n: int = 7) -> list[str]:
    """The month of as_of and the n-1 months before it (six whole months plus the current one)."""
    y, m, out = as_of.year, as_of.month, []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out


@dataclass
class Month:
    """Running totals for one calendar month. Updated in one step per transaction."""
    income: float = 0.0          # money in, not counting loans paid in
    spend: float = 0.0           # money out, not counting loan repayments
    loan_repay: float = 0.0
    loans_in: int = 0
    bills: int = 0
    salary: int = 0              # 1 if a salary arrived this month
    airtime: int = 0             # 1 if airtime was bought this month (steady phone use predicts repayment:
                                 # Björkegren & Grissen 2020, the World Bank study the FaydaVerse brief cites)
    txns: int = 0
    low_days: int = 0            # days that ended with the balance under LOW_BALANCE
    known_days: int = 0          # days whose end-of-day balance is known
    min_balance: float | None = None


class Ledger:
    """One person's cash flow as running monthly totals: about 80 numbers, whatever the number of
    transactions. A wallet provider can keep one per customer and update it as each transaction
    happens, so the summary is ready the moment the person consents. Transactions must arrive in
    date order (a statement is sorted first)."""

    __slots__ = ("months", "last_day", "last_balance")

    def __init__(self) -> None:
        self.months: dict[str, Month] = {}
        self.last_day: date | None = None
        self.last_balance: float | None = None

    def _close_days(self, upto: date) -> None:
        """Count the end-of-day balance for every day from last_day up to the day before `upto`."""
        if self.last_day is None or self.last_balance is None:
            return
        day = self.last_day
        while day < upto:
            m = self.months.setdefault(_month(day), Month())
            m.known_days += 1
            m.low_days += self.last_balance < LOW_BALANCE
            day += timedelta(days=1)

    def add(self, t: Txn) -> None:
        if self.last_day is not None and t.day < self.last_day:
            raise ValueError("Transactions must arrive in date order.")
        if self.last_day is not None and t.day > self.last_day:
            self._close_days(t.day)
        m = self.months.setdefault(_month(t.day), Month())
        m.txns += 1
        if t.amount > 0:
            if t.kind == "loan_in":
                m.loans_in += 1
            else:
                m.income += t.amount
                m.salary |= t.kind == "salary"
        elif t.amount < 0:
            if t.kind == "loan_repayment":
                m.loan_repay -= t.amount
            else:
                m.spend -= t.amount
                m.bills += t.kind == "bill"
                m.airtime |= t.kind == "airtime"
        if t.balance is not None:
            m.min_balance = t.balance if m.min_balance is None else min(m.min_balance, t.balance)
            self.last_balance = t.balance
        self.last_day = t.day

    def prune(self, as_of: date) -> None:
        """Forget months older than the window, so memory stays fixed per person."""
        keep = set(_months_back(as_of))
        for k in [k for k in self.months if k not in keep]:
            del self.months[k]


def ledger(txns: list[Txn]) -> Ledger:
    book = Ledger()
    for t in sorted(txns, key=lambda t: t.day):
        book.add(t)
    return book


def facts(txns: "list[Txn] | Ledger", as_of: date) -> dict:
    """The cash-flow facts over the current month and the six before it."""
    book = txns if isinstance(txns, Ledger) else ledger(txns)
    window = _months_back(as_of)
    months = {k: book.months[k] for k in window if k in book.months}
    seen = sorted(k for k, m in months.items() if m.txns)
    current = _month(as_of)
    whole = [k for k in seen if k != current]
    if len(seen) >= 4 and len(whole) > 1:
        whole = whole[1:]                     # the first month seen is usually partial
    whole = whole or seen
    inflows = [months[k].income for k in whole]
    typical_in = statistics.median(inflows) if inflows else 0.0
    mean_in = statistics.mean(inflows) if inflows else 0.0
    steady = sum(1 for v in inflows if mean_in > 0 and v >= 0.5 * mean_in)
    net = [months[k].income - months[k].spend - months[k].loan_repay for k in whole]
    loans_now = statistics.mean(months[k].loan_repay for k in whole) if whole else 0.0
    # days after the last transaction still count, at the last balance, up to as_of
    low, known = sum(m.low_days for m in months.values()), sum(m.known_days for m in months.values())
    if book.last_day is not None and book.last_balance is not None and book.last_day <= as_of:
        gap = (as_of - book.last_day).days + 1
        known += gap
        low += gap if book.last_balance < LOW_BALANCE else 0
    balances = [m.min_balance for m in months.values() if m.min_balance is not None]
    affordable = max(0.0, AFFORDABLE_SHARE * typical_in - loans_now)
    return {
        "transactions": sum(m.txns for m in months.values()),
        "months_seen": len(seen),
        "months_used": len(whole),
        "typical_monthly_income": round(typical_in, 2),
        "income_steady_months": steady,
        "income_months_with_salary": sum(months[k].salary for k in seen),
        "months_with_airtime": sum(months[k].airtime for k in seen),
        "typical_monthly_spending": round(statistics.median(months[k].spend for k in whole), 2) if whole else 0.0,
        "typical_monthly_left_over": round(statistics.median(net), 2) if net else 0.0,
        "months_spending_more_than_income": sum(1 for v in net if v < 0),
        "monthly_loan_repayments_now": round(loans_now, 2),
        "loans_received_in_window": sum(m.loans_in for m in months.values()),
        "bills_paid": sum(m.bills for m in months.values()),
        "lowest_balance": round(min(balances), 2) if balances else None,
        "share_of_days_with_low_balance": round(low / known, 3) if known else None,
        "affordable_monthly_instalment": round(affordable, 2),
    }


class Stream:
    """The running ledgers for many people, as a wallet provider would keep them next to its own data.
    One step per transaction; the facts for one person are ready at once."""

    def __init__(self) -> None:
        self.books: dict[str, Ledger] = {}

    def add(self, person: str, t: Txn) -> None:
        book = self.books.get(person)
        if book is None:
            book = self.books[person] = Ledger()
        book.add(t)

    def facts(self, person: str, as_of: date) -> dict | None:
        book = self.books.get(person)
        return facts(book, as_of) if book else None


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
