"""Rules that decide which parts of a record count. These exist because of what happens when
a score follows a whole country around, not one lender's customers.

  Forgetting    An old mistake must not follow a person for life: a loan that ended badly, or was
                more than 30 days late, stops counting five years after its last activity (the
                National Bank's bureau keeps such records up to seven). A loan repaid cleanly is to the
                person's credit, so it counts for ten years, as the bureau keeps positive records
                (CRB/02/2019 Art. 6.1.7).
  Forbearance   Drought, conflict, a network shutdown or a bank outage can make a whole region
                pay late through no fault of its own. For a declared period, due dates are
                moved to 30 days after the period ends, so that lateness is not held against people.
  Disputes      An entry the person is disputing is left out until the lender answers, so one
                lender's error is not copied to every other lender in the meantime.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta

from .models import Loan

FORGET_AFTER_DAYS = 5 * 365          # a loan that ended badly or ran more than 30 days late
KEEP_CLEAN_DAYS = 10 * 365           # a loan repaid in full, never more than 30 days late
FORBEARANCE_GRACE_DAYS = 30


@dataclass(frozen=True)
class Forbearance:
    start: date
    end: date
    label: str
    lenders: tuple[str, ...] = ()   # empty = applies to every lender (a national event)

    def covers(self, loan: Loan, due: date) -> bool:
        return self.start <= due <= self.end and (not self.lenders or loan.lender_id in self.lenders)


def apply(loans: list[Loan], as_of: date, forbearance: tuple[Forbearance, ...] = (),
          disputed: set[tuple[str, str]] = frozenset()) -> tuple[list[Loan], dict]:
    """Returns the loans that count, adjusted, plus a note of what was left out and why."""
    kept: list[Loan] = []
    note = {"forgotten": 0, "under_dispute": 0, "payments_given_forbearance": 0}
    for loan in loans:
        if (loan.lender_id, loan.loan_id) in disputed:
            note["under_dispute"] += 1
            continue
        clean = loan.repaid_in_full(as_of) and loan.worst_delay(as_of) <= 30
        if loan.has_ended(as_of) and (as_of - loan.last_activity(as_of)).days > (KEEP_CLEAN_DAYS if clean else FORGET_AFTER_DAYS):
            note["forgotten"] += 1
            continue
        if forbearance:
            moved = []
            for inst in loan.instalments:
                window = next((f for f in forbearance if f.covers(loan, inst.due)), None)
                if window is not None:
                    note["payments_given_forbearance"] += 1
                    inst = replace(inst, due=window.end + timedelta(days=FORBEARANCE_GRACE_DAYS))
                moved.append(inst)
            loan = replace(loan, instalments=tuple(moved))
        kept.append(loan)
    return kept, note
