"""Lender connectors.

A connector answers one question: "what is this person's repayment record with you?"
The record stays with the lender; the service asks only when a person has consented.

Three kinds are provided:
  InMemoryLender  for tests and the demo
  CsvLender       for a lender that cannot offer a live connection and uploads a daily file
  HttpLender      for a lender that exposes the common record format over HTTPS
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from . import importer
from .models import Loan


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

    A file in another layout (a core banking export, an Excel sheet with Amharic headers and Ethiopian
    dates) is read through a profile that says how (finline/importer.py). The profile is a JSON file or
    a dict; without one, only FINline's own format is accepted, so a layout is never guessed afresh
    each night. A row the importer cannot read stops the file; rows it reads but finds wrong (a Fayda
    number that is not 12 digits, a due date before the loan was opened) are kept and counted in
    `problem_rows`, as before.
    """

    REQUIRED = ("fin", "loan_id", "principal", "opened", "due", "amount", "paid")

    def __init__(self, lender_id: str, name: str, path: str | Path, file_date: date | None = None,
                 profile: str | Path | dict | None = None) -> None:
        self.lender_id, self.name = lender_id, name
        self._file_date = file_date
        self._loans: dict[str, list[Loan]] = defaultdict(list)
        self.problem_rows = 0
        self._load(Path(path), importer.load_profile(profile))

    def _load(self, path: Path, profile: dict | None) -> None:
        text = path.read_text(encoding="utf-8")
        if profile is None:
            missing = importer.missing_columns(text)
            if missing:
                raise ValueError(f"{path.name}: missing columns {missing}. A file in another layout needs a profile: "
                                 "make one with `python -m finline.importer suggest`.")
            profile = {"layout": "finline"}
        reading = importer.read(text, profile)
        for line, kind, problem in reading.problems:
            if kind == "read":
                where = f", line {line}: {problem.split(': ', 1)[1]}" if line else f": {problem}"
                raise ValueError(f"{path.name}{where}")
        self.problem_rows = len({line for line, kind, _ in reading.problems if line})
        self._loans.update(reading.loans(self.lender_id))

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

    MAX_BYTES = 2_000_000   # a record is small; a larger answer is refused, not read

    def __init__(self, lender_id: str, name: str, base_url: str, api_key: str, timeout: float = 5.0,
                 transport=None, resolve=None) -> None:
        url = urlparse(base_url)
        if url.scheme != "https" and not (url.scheme == "http" and url.hostname in self.LOCAL):
            raise ValueError(f"{lender_id}: a lender's address must start with https://")
        self.lender_id, self.name = lender_id, name
        self._base_url, self._api_key, self._timeout = base_url.rstrip("/"), api_key, timeout
        self._transport, self._resolve = transport, resolve

    def fetch(self, fin: str) -> list[Loan]:
        import json
        import httpx  # imported here so the core has no network dependency
        from .onboarding import pinned
        # checked on every call and fixed to the checked address: the Fayda number never goes to a private machine
        target, pin_headers, ext = pinned(f"{self._base_url}/records", allow_local=True, resolve=self._resolve)
        with httpx.Client(timeout=self._timeout, follow_redirects=False, transport=self._transport) as client:
            with client.stream("POST", target, json={"fin": fin}, extensions=ext or {},
                               headers={"Authorization": f"Bearer {self._api_key}", **pin_headers}) as resp:
                resp.raise_for_status()
                raw = b""
                for chunk in resp.iter_bytes():
                    raw += chunk
                    if len(raw) > self.MAX_BYTES:
                        raise ValueError(f"{self.lender_id}: the answer is too large")
        return [Loan.from_dict({**d, "lender_id": self.lender_id}) for d in json.loads(raw or b"{}").get("loans", [])]
