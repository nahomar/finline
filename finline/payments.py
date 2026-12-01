"""Wider data (version 0.18): regular payments that are not loans.

Most Ethiopians who have never borrowed from a bank still pay something every month: an electricity or water
bill, rent, an Equb contribution, savings into a SACCO, school fees, a phone bill, an insurance premium. India's
Account Aggregator network and its Unified Lending Interface widened credit data in the same way: more kinds of
institution answer, under the same consent.

A payment provider (a utility, an Equb platform, a SACCO, a school) only answers; it never asks. It is asked only
when the consent says "regular_payments", which the lender must request and the person sees before agreeing.
The answer is a separate view, beside the repayment score: months covered, payments due, paid on time, late,
unpaid. It never changes the score until a model using it has been tested on real repayment outcomes (the same
rule as the cash-flow view). Only payments inside the consent's history window are used.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta

from .models import GRACE_DAYS

KINDS = {"electricity": "Electricity", "water": "Water", "rent": "Rent", "equb": "Equb", "sacco_savings": "SACCO savings",
         "school_fees": "School fees", "telecom": "Phone bill", "insurance": "Insurance"}
UNPAID_AFTER_DAYS = 30        # a payment still open this long after its due date counts as unpaid


@dataclass(frozen=True)
class Payment:
    due: date
    amount: float
    paid: date | None = None


@dataclass(frozen=True)
class PaymentAccount:
    provider_id: str
    kind: str
    account_ref: str
    payments: tuple[Payment, ...]

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind of payment {self.kind!r}. Use one of: {', '.join(KINDS)}")


class PaymentProvider(ABC):
    provider_id: str
    name: str

    @abstractmethod
    def fetch(self, fin: str) -> list[PaymentAccount]:
        """Every account this provider holds for the person."""


class InMemoryProvider(PaymentProvider):
    def __init__(self, provider_id: str, name: str, accounts_by_fin: dict[str, list[PaymentAccount]] | None = None) -> None:
        self.provider_id, self.name = provider_id, name
        self._accounts = {k: list(v) for k, v in (accounts_by_fin or {}).items()}

    def add(self, fin: str, account: PaymentAccount) -> None:
        self._accounts.setdefault(fin, []).append(account)

    def fetch(self, fin: str) -> list[PaymentAccount]:
        return list(self._accounts.get(fin, []))


def account_from_dict(d: dict, provider_id: str) -> PaymentAccount:
    """One account as a provider's link sends it: {"kind", "account_ref", "payments": [{"due", "amount", "paid"}]}."""
    payments = tuple(Payment(date.fromisoformat(x["due"]), float(x["amount"]),
                             date.fromisoformat(x["paid"]) if x.get("paid") else None) for x in d.get("payments", []))
    return PaymentAccount(provider_id, str(d["kind"]), str(d.get("account_ref", "")), payments)


class HttpProvider(PaymentProvider):
    """A payment provider's own link: POST {base_url}/payments {"fin": "..."} -> {"accounts": [...]}. HTTPS only
    (plain HTTP only to this machine, for tests). Every account is labelled with this provider's id."""

    LOCAL = ("localhost", "127.0.0.1", "::1")

    def __init__(self, provider_id: str, name: str, base_url: str, api_key: str, timeout: float = 5.0) -> None:
        from urllib.parse import urlparse
        url = urlparse(base_url)
        if url.scheme != "https" and not (url.scheme == "http" and url.hostname in self.LOCAL):
            raise ValueError(f"{provider_id}: a provider's address must start with https://")
        self.provider_id, self.name = provider_id, name
        self._base_url, self._api_key, self._timeout = base_url.rstrip("/"), api_key, timeout

    def fetch(self, fin: str) -> list[PaymentAccount]:
        import httpx
        resp = httpx.post(f"{self._base_url}/payments", json={"fin": fin},
                          headers={"Authorization": f"Bearer {self._api_key}"}, timeout=self._timeout)
        resp.raise_for_status()
        return [account_from_dict(d, self.provider_id) for d in resp.json().get("accounts", [])]


def summarise(accounts: list[PaymentAccount], day: date, since: date, names: dict[str, str] | None = None) -> dict:
    """The regular-payments view: per kind and in all, for payments due after `since`, up to and including `day`."""
    rows, all_due, all_on_time = [], 0, 0
    by_kind: dict[str, list[tuple[str, Payment]]] = {}
    for a in accounts:
        for p in a.payments:
            if since < p.due <= day:   # 12 months back means after that day, so a bill due on the 1st counts once
                by_kind.setdefault(a.kind, []).append((a.provider_id, p))
    for kind, items in sorted(by_kind.items()):
        due = len(items)
        on_time = sum(1 for _, p in items if p.paid is not None and p.paid <= p.due + timedelta(days=GRACE_DAYS))
        unpaid = sum(1 for _, p in items if p.paid is None and (day - p.due).days > UNPAID_AFTER_DAYS)
        late = due - on_time - unpaid - sum(1 for _, p in items if p.paid is None and (day - p.due).days <= UNPAID_AFTER_DAYS)
        months = len({(p.due.year, p.due.month) for _, p in items})
        providers = sorted({(names or {}).get(pid, pid) for pid, _ in items})
        rows.append({"kind": kind, "label": KINDS[kind], "providers": providers, "months": months, "due": due,
                     "on_time": on_time, "late": late, "unpaid": unpaid,
                     "text": f"{KINDS[kind]}: {on_time} of {due} payments on time over {months} months"
                             + (f", {unpaid} unpaid" if unpaid else "")})
        all_due += due
        all_on_time += on_time
    return {"kinds": rows, "due": all_due, "on_time": all_on_time,
            "on_time_share": round(all_on_time / all_due, 3) if all_due else None, "from": since.isoformat(),
            "note": "Regular payments that are not loans, shown beside the score. They do not change it."}
