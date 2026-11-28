"""Adapter for the public SuperLender dataset (a Nigerian digital lender, 2016-2017).

Real loans, real repayment dates. Published for the Data Science Nigeria / Zindi loan
default challenge. Used here to check the score on real behaviour while no Ethiopian
lender data is available. The files are NOT shipped with this project; download them
yourself and respect the dataset's terms.

  prevloans: one row per earlier loan (approved, first due, first repaid, closed, term)
  perf:      the loan being decided, with the outcome good_bad_flag
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from ..models import Instalment, Loan


def _d(s: str) -> date:
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


@dataclass(frozen=True)
class Case:
    customer: str
    as_of: date            # the day the new loan was approved
    loans: tuple[Loan, ...]
    repaid: bool           # outcome of the new loan


def load(folder: str | Path, perf_name: str = "trainperf.csv", prev_name: str = "trainprevloans.csv") -> list[Case]:
    folder = Path(folder)
    history: dict[str, list[Loan]] = {}
    with (folder / prev_name).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            opened, term = _d(r["approveddate"]), int(r["termdays"])
            first_due, first_paid, closed = _d(r["firstduedate"]), _d(r["firstrepaiddate"]), _d(r["closeddate"])
            amount = float(r["totaldue"])
            if term <= 30:   # one payment
                inst = (Instalment(first_due, amount, closed),)
            else:            # first payment, then the final one at the end of the term
                final_due = max(opened + timedelta(days=term), first_due)
                inst = (Instalment(first_due, amount / 2, min(first_paid, closed)),
                        Instalment(final_due, amount / 2, closed))
            history.setdefault(r["customerid"], []).append(
                Loan(r["systemloanid"], "superlender", float(r["loanamount"]), opened, inst))
    cases = []
    with (folder / perf_name).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            as_of = _d(r["approveddate"])
            loans = tuple(l for l in history.get(r["customerid"], []) if l.opened < as_of)
            cases.append(Case(r["customerid"], as_of, loans, r["good_bad_flag"] == "Good"))
    return cases
