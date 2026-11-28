"""Lender connectors.

A connector answers one question: "what is this person's repayment record with you?"
The record stays with the lender; the service asks only when a person has consented.

Three kinds are provided:
  InMemoryLender  for tests and the demo
  CsvLender       for a lender that cannot offer a live connection and uploads a daily file
  HttpLender      for a lender that exposes the common record format over HTTPS
"""
from __future__ import annotations

import csv
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from .models import ROLES, STATUSES, Instalment, Loan


class LenderConnector(ABC):
    lender_id: str
    name: str

    @abstractmethod
    def fetch(self, fin: str) -> list[Loan]:
        """Every loan this lender holds for the person. Empty list if none."""

    def fresh_as_of(self) -> date | None:
        """The date the lender's data was last updated, if known. None = live."""
        return None


class InMemoryLender(LenderConnector):
    def __init__(self, lender_id: str, name: str, loans_by_fin: dict[str, list[Loan]] | None = None) -> None:
        self.lender_id, self.name = lender_id, name
        self._loans: dict[str, list[Loan]] = dict(loans_by_fin or {})

    def add(self, fin: str, loan: Loan) -> None:
        self._loans.setdefault(fin, []).append(loan)

    def fetch(self, fin: str) -> list[Loan]:
        return list(self._loans.get(fin, []))


class CsvLender(LenderConnector):
    """One row per instalment.

    Columns: fin, loan_id, principal, opened, due, amount, paid
    Optional columns: balance (amount still owed today), limit (credit limit),
                      status (normal, restructured, settled, written_off, in_collection),
                      role (borrower, or guarantor for a loan the person guarantees),
                      group_id (the lender's id for the borrowing group, for group loans)
    Dates are YYYY-MM-DD. `paid` is empty when the instalment has not been paid.
    """

    REQUIRED = ("fin", "loan_id", "principal", "opened", "due", "amount", "paid")

    def __init__(self, lender_id: str, name: str, path: str | Path, file_date: date | None = None) -> None:
        self.lender_id, self.name = lender_id, name
        self._file_date = file_date
        self._loans: dict[str, list[Loan]] = defaultdict(list)
        self._load(Path(path))

    def _load(self, path: Path) -> None:
        grouped: dict[tuple[str, str], dict] = {}
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            missing = [c for c in self.REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                raise ValueError(f"{path.name}: missing columns {missing}")
            for n, row in enumerate(reader, start=2):
                try:
                    key = (row["fin"].strip(), row["loan_id"].strip())
                    entry = grouped.setdefault(key, {"principal": float(row["principal"]),
                                                     "opened": date.fromisoformat(row["opened"].strip()),
                                                     "balance": float(row["balance"]) if (row.get("balance") or "").strip() else None,
                                                     "limit": float(row["limit"]) if (row.get("limit") or "").strip() else None,
                                                     "status": (row.get("status") or "").strip() or "normal",
                                                     "role": (row.get("role") or "").strip() or "borrower",
                                                     "group_id": (row.get("group_id") or "").strip() or None,
                                                     "instalments": []})
                    if entry["status"] not in STATUSES:
                        raise ValueError(f"unknown status {entry['status']!r}")
                    if entry["role"] not in ROLES:
                        raise ValueError(f"unknown role {entry['role']!r}")
                    paid = row["paid"].strip()
                    entry["instalments"].append(Instalment(
                        due=date.fromisoformat(row["due"].strip()),
                        amount=float(row["amount"]),
                        paid=date.fromisoformat(paid) if paid else None,
                    ))
                except (ValueError, KeyError, AttributeError) as exc:
                    raise ValueError(f"{path.name}, line {n}: {exc}") from exc
        for (fin, loan_id), e in grouped.items():
            self._loans[fin].append(Loan(loan_id, self.lender_id, e["principal"], e["opened"],
                                         tuple(sorted(e["instalments"], key=lambda i: i.due)),
                                         balance=e["balance"], limit=e["limit"], status=e["status"],
                                         role=e["role"], group_id=e["group_id"]))

    def fetch(self, fin: str) -> list[Loan]:
        return list(self._loans.get(fin, []))

    def fresh_as_of(self) -> date | None:
        return self._file_date


class HttpLender(LenderConnector):
    """Asks a lender's own endpoint: POST {base_url}/records {"fin": "..."} -> {"loans": [...]}.

    The address must use HTTPS (plain HTTP is allowed only to this machine, for tests). Every
    loan in the answer is labelled with this lender's id, whatever the answer says, so one
    lender cannot report loans in another lender's name.
    """

    LOCAL = ("localhost", "127.0.0.1", "::1")

    def __init__(self, lender_id: str, name: str, base_url: str, api_key: str, timeout: float = 5.0) -> None:
        url = urlparse(base_url)
        if url.scheme != "https" and not (url.scheme == "http" and url.hostname in self.LOCAL):
            raise ValueError(f"{lender_id}: a lender's address must start with https://")
        self.lender_id, self.name = lender_id, name
        self._base_url, self._api_key, self._timeout = base_url.rstrip("/"), api_key, timeout

    def fetch(self, fin: str) -> list[Loan]:
        import httpx  # imported here so the core has no network dependency

        resp = httpx.post(f"{self._base_url}/records", json={"fin": fin},
                          headers={"Authorization": f"Bearer {self._api_key}"}, timeout=self._timeout)
        resp.raise_for_status()
        return [Loan.from_dict({**d, "lender_id": self.lender_id}) for d in resp.json().get("loans", [])]
