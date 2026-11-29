"""The common record format.

Every lender, whatever its own system looks like, answers a request in this one shape:
a list of loans, each with its instalments (when each fell due, when it was paid).
Nothing else about the person is carried: no name, address, gender, contacts or location.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

GRACE_DAYS = 3  # paid within this many days of the due date still counts as on time

# What the lender says happened to the loan, beyond its payments. Without this, a loan that was
# restructured and then paid on its new schedule, or settled for less, would look spotless.
#   normal         paid, or being paid, as first agreed
#   restructured   the schedule was changed because the borrower could not keep to it
#   settled        the lender accepted less than was owed and closed the loan
#   written_off    the lender gave up collecting
#   in_collection  passed to collections
STATUSES = ("normal", "restructured", "settled", "written_off", "in_collection")
SERIOUS = ("written_off", "in_collection", "settled")
# Each status counts as at least this many days late, so the existing score points apply to it.
# A judgement, not yet checked on data: review it in the pilot.
STATUS_DELAY_DAYS = {"normal": 0, "restructured": 31, "settled": 91, "written_off": 91, "in_collection": 91}

# The person's part in the loan. Microfinance institutions lend to groups whose members guarantee
# each other, and banks often ask for a guarantor.
#   borrower   the person's own loan (alone, or as a member of a group: see group_id)
#   guarantor  someone else's loan that the person has promised to repay if that borrower does not.
#              It is not the person's own repayment, so it never counts in their score; the lender
#              is told about it instead (see monitor.record_signals).
ROLES = ("borrower", "guarantor")


@dataclass(frozen=True)
class Instalment:
    due: date
    amount: float
    paid: date | None = None  # None = not paid yet

    def is_due(self, as_of: date) -> bool:
        return self.due <= as_of

    def days_late(self, as_of: date) -> int:
        """Days past the due date: up to the payment date, or up to today if still unpaid."""
        end = self.paid if (self.paid is not None and self.paid <= as_of) else as_of
        return max(0, (end - self.due).days)

    def on_time(self, as_of: date) -> bool:
        return self.days_late(as_of) <= GRACE_DAYS


@dataclass(frozen=True)
class Loan:
    loan_id: str
    lender_id: str
    principal: float
    opened: date
    instalments: tuple[Instalment, ...]
    balance: float | None = None   # amount still owed today, if the lender reports it
    limit: float | None = None     # credit limit, for overdrafts and revolving credit
    status: str = "normal"         # see STATUSES
    role: str = "borrower"         # see ROLES
    group_id: str | None = None    # the lender's id for the borrowing group, for group loans

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"Unknown loan status {self.status!r}. Use one of: {', '.join(STATUSES)}")
        if self.role not in ROLES:
            raise ValueError(f"Unknown role {self.role!r}. Use one of: {', '.join(ROLES)}")

    @property
    def own(self) -> bool:
        """The person's own loan, as opposed to one they guarantee."""
        return self.role == "borrower"

    def is_closed(self, as_of: date) -> bool:
        """Nothing more is owed. A written-off loan or one in collections is still owed."""
        if self.status in ("written_off", "in_collection"):
            return False
        if self.status == "settled":
            return True
        return all(i.paid is not None and i.paid <= as_of for i in self.instalments)

    def repaid_in_full(self, as_of: date) -> bool:
        """Paid off on its own terms. A restructured loan is never repaid in full, even when the new schedule is
        paid (README rule), and neither is one settled, written off or in collection."""
        return self.is_closed(as_of) and self.status == "normal"

    def has_ended(self, as_of: date) -> bool:
        """Closed, or finished badly (written off, settled, in collections). Used for forgetting."""
        return self.is_closed(as_of) or self.status in SERIOUS

    def is_open(self, as_of: date) -> bool:
        return self.opened <= as_of and not self.is_closed(as_of)

    def worst_delay(self, as_of: date) -> int:
        due = [i for i in self.instalments if i.is_due(as_of)]
        return max(max((i.days_late(as_of) for i in due), default=0), STATUS_DELAY_DAYS[self.status])

    def currently_overdue_days(self, as_of: date) -> int:
        unpaid = [i for i in self.instalments if i.is_due(as_of) and (i.paid is None or i.paid > as_of)]
        return max(((as_of - i.due).days for i in unpaid), default=0)

    def last_activity(self, as_of: date) -> date:
        dates = [self.opened] + [i.paid for i in self.instalments if i.paid is not None and i.paid <= as_of]
        return max(dates)

    # ---- wire format ---------------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "loan_id": self.loan_id,
            "lender_id": self.lender_id,
            "principal": self.principal,
            "opened": self.opened.isoformat(),
            "balance": self.balance,
            "limit": self.limit,
            "status": self.status,
            "role": self.role,
            "group_id": self.group_id,
            "instalments": [
                {"due": i.due.isoformat(), "amount": i.amount, "paid": i.paid.isoformat() if i.paid else None}
                for i in self.instalments
            ],
        }

    @staticmethod
    def from_dict(d: dict) -> "Loan":
        return Loan(
            loan_id=str(d["loan_id"]),
            lender_id=str(d["lender_id"]),
            principal=float(d["principal"]),
            opened=date.fromisoformat(d["opened"]),
            balance=float(d["balance"]) if d.get("balance") is not None else None,
            limit=float(d["limit"]) if d.get("limit") is not None else None,
            status=str(d.get("status") or "normal"),
            role=str(d.get("role") or "borrower"),
            group_id=str(d["group_id"]) if d.get("group_id") not in (None, "") else None,
            instalments=tuple(
                Instalment(
                    due=date.fromisoformat(i["due"]),
                    amount=float(i["amount"]),
                    paid=date.fromisoformat(i["paid"]) if i.get("paid") else None,
                )
                for i in d["instalments"]
            ),
        )
