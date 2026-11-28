"""Billing: who owes what for checks, and what each answering lender earns.

The asking lender pays per check. The price depends on the size of loan being considered,
because a 500 birr loan cannot carry the same fee as a 500,000 birr one. A share of each fee
is split between the lenders whose records answered, which is what gives a lender a reason
to answer at all. Prices here are placeholders until lenders have been asked what they will pay.
"""
from __future__ import annotations

import json

# (loan amount up to, price in birr). Placeholder prices.
TIERS = ((2_000, 1.0), (20_000, 5.0), (200_000, 15.0), (float("inf"), 40.0))
DEFAULT_PRICE = 5.0
ANSWERER_SHARE = 0.40


def price_for(amount: float | None) -> float:
    if amount is None:
        return DEFAULT_PRICE
    return next(p for limit, p in TIERS if amount <= limit)


def statement(store, month: str) -> dict:
    """month = 'YYYY-MM'. One line per lender: checks made, fee owed, share earned, net."""
    lines: dict[str, dict] = {}

    def line(lender: str) -> dict:
        return lines.setdefault(lender, {"checks_made": 0, "fees_owed": 0.0, "checks_answered": 0, "earned": 0.0})

    for r in store.db.execute("SELECT lender_id, detail FROM audit WHERE event = 'check' AND substr(ts, 1, 7) = ?", (month,)):
        d = json.loads(r["detail"])
        price = float(d.get("price", DEFAULT_PRICE))
        asker = line(r["lender_id"])
        asker["checks_made"] += 1
        asker["fees_owed"] += price
        answerers = d.get("answered_by") or []
        for lender in answerers:
            a = line(lender)
            a["checks_answered"] += 1
            a["earned"] += price * ANSWERER_SHARE / len(answerers)
    for v in lines.values():
        v["fees_owed"], v["earned"] = round(v["fees_owed"], 2), round(v["earned"], 2)
        v["net_to_pay"] = round(v["fees_owed"] - v["earned"], 2)
    total = round(sum(v["fees_owed"] for v in lines.values()), 2)
    paid_out = round(sum(v["earned"] for v in lines.values()), 2)
    return {"month": month, "lenders": lines, "total_fees": total, "paid_to_answering_lenders": paid_out,
            "kept_by_the_service": round(total - paid_out, 2)}
