"""Made-up borrowers for demos, tests and a first check of the scoring pipeline.

Nothing here is real. Each invented person has a hidden "reliability" between 0 and 1 that
drives both their past repayments and whether they repay a new loan. That lets the pipeline
be exercised end to end, but it says nothing about how the score performs on Ethiopian
borrowers. Only real past loans can show that.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta

from .models import Instalment, Loan


@dataclass(frozen=True)
class SynthPerson:
    fin: str
    reliability: float
    loans: tuple[Loan, ...]
    repays_next_loan: bool


def _loan(rng: random.Random, lender_id: str, loan_id: str, opened: date, reliability: float,
          as_of: date) -> Loan:
    n = rng.choice((1, 2, 3, 4))
    principal = float(rng.choice((500, 1000, 2000, 5000, 10000)))
    instalments = []
    for k in range(1, n + 1):
        due = opened + timedelta(days=30 * k)
        if rng.random() < 0.05 + 0.90 * reliability:           # pays on time
            paid: date | None = due - timedelta(days=rng.randint(0, 3))
        elif rng.random() < 0.55 + 0.4 * reliability:           # pays late
            paid = due + timedelta(days=rng.randint(4, 75))
        else:                                                   # does not pay
            paid = None
        if paid is not None and paid > as_of:
            paid = None
        instalments.append(Instalment(due=due, amount=round(principal / n, 2), paid=paid))
    return Loan(loan_id, lender_id, principal, opened, tuple(instalments))


def make_people(n: int, as_of: date, seed: int = 7, lender_id: str = "lender-a",
                first_fin: int = 200_000_000_000) -> list[SynthPerson]:
    rng = random.Random(seed)
    people = []
    for idx in range(n):
        reliability = rng.betavariate(5, 2)
        count = rng.choice((0, 1, 1, 2, 3, 4, 6, 8))
        loans = []
        for j in range(count):
            opened = as_of - timedelta(days=rng.randint(20, 720))
            loans.append(_loan(rng, lender_id, f"L{idx}-{j}", opened, reliability, as_of))
        repays = rng.random() < 0.15 + 0.80 * reliability
        people.append(SynthPerson(str(first_fin + idx), reliability, tuple(loans), repays))
    return people


# Five named cases for the demo screen. FINs are invented and belong to nobody.
# What the stand-in Fayda says about the five demo people when a lender asks to fill in its form (version 0.17).
# All made up: the surname "Demo" marks them, and the phone numbers are not real.
DEMO_DETAILS = {
    "100000000001": {"name": "Hirut Demo", "birthdate": "1991-03-14", "gender": "female",
                     "address": "Kirkos, Addis Ababa", "phone_number": "+251900000001"},
    "100000000002": {"name": "Dawit Demo", "birthdate": "1987-09-02", "gender": "male",
                     "address": "Bahir Dar, Amhara", "phone_number": "+251900000002"},
    "100000000003": {"name": "Meseret Demo", "birthdate": "1995-12-21", "gender": "female",
                     "address": "Adama, Oromia", "phone_number": "+251900000003"},
    "100000000004": {"name": "Abdi Demo", "birthdate": "1983-06-30", "gender": "male",
                     "address": "Dire Dawa", "phone_number": "+251900000004"},
    "100000000005": {"name": "Selam Demo", "birthdate": "2001-01-09", "gender": "female",
                     "address": "Mekelle, Tigray", "phone_number": "+251900000005"},
}


def demo_people(as_of: date) -> dict[str, dict]:
    def paid_loan(lid: str, opened_days_ago: int, principal: float, n: int, late_by: tuple[int, ...] = ()) -> Loan:
        opened = as_of - timedelta(days=opened_days_ago)
        inst = []
        for k in range(1, n + 1):
            due = opened + timedelta(days=30 * k)
            delay = late_by[k - 1] if k - 1 < len(late_by) else 0
            paid = due + timedelta(days=delay)
            inst.append(Instalment(due, round(principal / n, 2), paid if paid <= as_of else None))
        return Loan(lid, "lender-a", principal, opened, tuple(inst))

    def open_loan(lid: str, opened_days_ago: int, principal: float, n: int, unpaid_from: int) -> Loan:
        opened = as_of - timedelta(days=opened_days_ago)
        inst = []
        for k in range(1, n + 1):
            due = opened + timedelta(days=30 * k)
            paid = due if (k < unpaid_from and due <= as_of) else None
            inst.append(Instalment(due, round(principal / n, 2), paid))
        return Loan(lid, "lender-a", principal, opened, tuple(inst))

    return {
        "100000000001": {"label": "Steady repayer, six loans, never late",
                         "loans": [paid_loan(f"A{i}", 60 + 90 * i, 2000 + 1000 * i, 2) for i in range(6)]},
        "100000000002": {"label": "Good history, one loan open now",
                         "loans": [paid_loan("B0", 400, 3000, 3), paid_loan("B1", 250, 5000, 3, (0, 5, 0)),
                                   open_loan("B2", 40, 5000, 3, unpaid_from=2)]},
        "100000000003": {"label": "Repays, but often late",
                         "loans": [paid_loan("C0", 500, 2000, 2, (20, 35)), paid_loan("C1", 300, 2000, 2, (0, 48)),
                                   paid_loan("C2", 150, 3000, 3, (12, 0, 9))]},
        "100000000004": {"label": "Three loans open, one overdue",
                         "loans": [paid_loan("D0", 420, 1000, 1), open_loan("D1", 130, 5000, 4, unpaid_from=2),
                                   open_loan("D2", 70, 3000, 3, unpaid_from=2), open_loan("D3", 35, 2000, 2, unpaid_from=1)]},
        "100000000005": {"label": "No loan history anywhere", "loans": []},
    }


def demo_payments(as_of: date) -> dict[str, dict]:
    """Made-up regular payments for the demo people (version 0.18): a made-up electricity company and a made-up
    Equb. The person with no loans anywhere has a clean record of bills and Equb contributions: the case wider
    data is for."""
    from .payments import Payment, PaymentAccount

    def monthly(provider: str, kind: str, ref: str, months: int, amount: float, late: dict[int, int | None] = None):
        late = late or {}
        out = []
        for k in range(months - 1, -1, -1):                     # k months ago; the latest falls due this month
            y, m = divmod(as_of.year * 12 + as_of.month - 1 - k, 12)   # the same day each month, as bills fall due
            due = date(y, m + 1, min(as_of.day, 28))
            delay = late.get(k, 0)
            out.append(Payment(due, amount, None if delay is None else due + timedelta(days=delay)))
        return PaymentAccount(provider, kind, ref, tuple(out))

    power = {
        "100000000001": [monthly("provider-power", "electricity", "P-001", 18, 210.0)],
        "100000000002": [monthly("provider-power", "electricity", "P-002", 12, 340.0, {4: 9})],
        "100000000003": [monthly("provider-power", "electricity", "P-003", 18, 180.0, {2: 15, 5: 12, 9: 20, 11: None})],
        "100000000005": [monthly("provider-power", "electricity", "P-005", 18, 150.0)],
    }
    equb = {
        "100000000002": [monthly("provider-equb", "equb", "E-002", 12, 1000.0)],
        "100000000005": [monthly("provider-equb", "equb", "E-005", 12, 500.0)],
    }
    return {"provider-power": {"name": "City Power (made up)", "accounts": power},
            "provider-equb": {"name": "Merkato Equb (made up)", "accounts": equb}}

