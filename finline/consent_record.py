"""A consent as a standard, signed, machine-readable record (version 0.17).

Every consent can be fetched as one JSON object that says, in fixed fields, who may see what, for what
purpose, how far back, how many times, until when, and how to withdraw. FINline signs it with the same
Ed25519 key it uses for wallet records (published at /.well-known/jwt-vc-issuer), so a lender, an auditor or
the National Bank can check it offline. The format is modelled on India's Account Aggregator consent and on
ISO/IEC TS 27560 (consent records); docs/CONSENT.md maps the fields.

What the record says is also what the service enforces:
  history_months   loans with no activity in that window, and nothing still owed, are left out of a check
  max_checks       an application consent allows that many checks in all (never more than the service's limit)
  valid_until      after it, every check is refused
  status           pending, active, withdrawn or expired: given by the status call, not signed into the record,
                   because it changes; a signed record is never proof that a consent is still active

The person's Fayda number is never in it: the person is named only by the keyed fingerprint the service
already uses, which cannot be turned back into the number.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import jose

TYPE = "finline-consent/1"
TYP = "finline-consent+jwt"
DEFAULT_HISTORY_MONTHS = 36
HISTORY_MONTHS = (6, 60)          # what a lender may ask for
DATA = {
    # what each kind of consent lets the lender receive; nothing else ever leaves the service under it
    "application": ["repayment_record", "score_with_reasons", "loans_open_elsewhere", "warnings_to_check"],
    "repeat": ["repayment_record", "score_with_reasons", "loans_open_elsewhere", "warnings_to_check"],
    "alerts": ["yes_no_alerts"],
}
PURPOSE = {
    "application": {"code": "credit_application", "dpv": "dpv:CreditChecking"},
    "repeat": {"code": "repeat_credit_applications", "dpv": "dpv:CreditChecking"},
    "alerts": {"code": "loan_monitoring_alerts", "dpv": "dpv:CreditChecking"},
}
USE = {
    "application": "Checks on request, up to max_checks in all, until valid_until.",
    "repeat": "One check before each new loan, at most 4 in any 30 days and max_checks in all, until valid_until. "
              "Stops at once if the person withdraws it or locks their record.",
    "alerts": "Yes/no alerts at most once a day, until valid_until. Never a score and never a loan.",
}


def window_start(day: date, months: int) -> date:
    return day - timedelta(days=round(months * 30.44))


def in_window(loan, day: date, months: int) -> bool:
    """Inside the history the person agreed to share: still owed, or opened or paid within the window. A debt
    that is still owed (written off, in collection, or unpaid) is never hidden by the window."""
    return not loan.is_closed(day) or loan.last_activity(day) >= window_start(day, months)


def build(consent, *, lender_name: str, issuer_url: str, given: dict | None) -> dict:
    """The consent as a record. `given` is {"method", "at"} once the person has agreed, else None."""
    kind = consent.kind
    return {
        "type": TYPE,
        "id": consent.id,
        "consent_manager": {"name": "FINline", "uri": issuer_url},
        "data_principal": {"id_type": "fayda_number_keyed_fingerprint", "id": consent.fin_key},
        "recipient": {"id": consent.lender_id, "name": lender_name},
        "kind": kind,
        "purpose": {**PURPOSE[kind], "text": consent.purpose},
        "data": {"categories": list(DATA[kind]) + list(consent.extra_data), "history_months": consent.history_months,
                 "identity_fields": list(consent.identity_fields)},
        "use": {"max_checks": consent.max_checks if kind in ("application", "repeat") else None, "rule": USE[kind]},
        "requested_at": consent.created_at.isoformat(),
        "valid_until": consent.expires_at.isoformat(),
        "consent_given": given,
        "storage": {
            "consent_manager": "Keeps no loan details: they are fetched for each check and discarded. "
                               "The audit trail keeps who looked, when and why.",
            "recipient": "Keeps only what it needs for its decision, under its own legal duties.",
        },
        "legal_basis": "consent",
        "rules": ["Personal Data Protection Proclamation No. 1321/2024",
                  "National Bank of Ethiopia directive CRB/02/2019"],
        "withdraw": {"how": ["the person's own page", "the phone menu"],
                     "effect": "No further checks. Checks already made stay in the audit trail."},
    }


def sign(record: dict, key, kid: str) -> str:
    return jose.sign(record, key, {"typ": TYP, "kid": kid})


def verify(token: str, jwk: dict) -> dict:
    """The record, if FINline's key signed it and it is a consent record; raises otherwise."""
    _, record = jose.verify(token, jwk, algs=("EdDSA",), typ=TYP)
    if record.get("type") != TYPE:
        raise ValueError("Not a FINline consent record.")
    return record


def status(consent, at: datetime | None = None) -> str:
    at = at or datetime.now(timezone.utc)
    if consent.status == "revoked":
        return "withdrawn"
    if consent.expires_at <= at:
        return "expired"
    return consent.status          # pending or active
