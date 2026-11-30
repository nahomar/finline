"""Billing: who owes what for checks, and what each answering lender earns.

The asking lender pays per check: 0.5% of the loan being considered, at least 10 birr and at most 1,000 birr.
A 2,000-birr telebirr-size loan pays 10 birr; a 200,000-birr bank loan pays 1,000 birr. A check that does not say
the loan size is priced as the largest, so leaving it out never pays less.

40% of each fee is split between the lenders whose records answered: that is what gives a lender a reason to
answer at all. As India's account aggregator network does from 1 December 2026, a lender earns its share for a
month only if at least 80% of the questions FINline sent it that month were answered in time. A share a lender
does not earn is not paid to anyone else; it is shown on every statement.

These are the prices proposed in the KAMA application (November 2026). They are not agreed with any lender yet.
"""
from __future__ import annotations

import json

RATE = 0.005                 # of the loan being considered
MIN_PRICE, MAX_PRICE = 10.0, 1_000.0
NO_AMOUNT_PRICE = MAX_PRICE  # a check that does not say the loan size
ANSWERER_SHARE = 0.40
MIN_ANSWER_RATE = 0.80       # India's bar for paying the lenders that answer
CURRENCY = "ETB"


def price_for(amount: float | None) -> float:
    if amount is None:
        return NO_AMOUNT_PRICE
    return round(min(MAX_PRICE, max(MIN_PRICE, float(amount) * RATE)), 2)


def terms() -> dict:
    """The price rules, for the console and the developer pages."""
    return {"currency": CURRENCY, "rate_of_loan": RATE, "minimum": MIN_PRICE, "maximum": MAX_PRICE,
            "no_amount_given": NO_AMOUNT_PRICE, "share_to_answering_lenders": ANSWERER_SHARE,
            "answer_rate_to_earn": MIN_ANSWER_RATE,
            "text": [f"Each check costs 0.5% of the loan being considered, at least {MIN_PRICE:,.0f} and at most "
                     f"{MAX_PRICE:,.0f} birr. A check that does not say the loan size costs {NO_AMOUNT_PRICE:,.0f} birr.",
                     f"{ANSWERER_SHARE:.0%} of each fee is shared by the lenders whose records answered.",
                     f"A lender earns its share for a month only if at least {MIN_ANSWER_RATE:.0%} of the questions "
                     "sent to it that month were answered in time."]}


def statement(store, month: str, fayda_fee: float | None = None) -> dict:
    """month = 'YYYY-MM'. One line per lender: checks made and fees owed; questions answered, its answer rate and
    what it earned (or did not, below the 80% bar); Fayda's fee for each consent the person approved, passed through
    at cost when FaydaVerse's price is known (FINLINE_FAYDA_FEE); and what it pays net."""
    lines: dict[str, dict] = {}

    def line(lender: str) -> dict:
        return lines.setdefault(lender, {"checks_made": 0, "fees_owed": 0.0, "checks_answered": 0, "share": 0.0,
                                         "asked": 0, "answered_in_time": 0, "fayda_checks": 0})

    for r in store.db.execute("SELECT lender_id FROM audit WHERE event = 'consent_given' AND substr(ts, 1, 7) = ?", (month,)):
        line(r["lender_id"])["fayda_checks"] += 1   # one Fayda check approved each consent

    for r in store.db.execute("SELECT lender_id, detail FROM audit WHERE event = 'check' AND substr(ts, 1, 7) = ?", (month,)):
        d = json.loads(r["detail"])
        price = float(d.get("price", NO_AMOUNT_PRICE))
        asker = line(r["lender_id"])
        asker["checks_made"] += 1
        asker["fees_owed"] += price
        for lender in d.get("answer_ms") or {}:        # asked and answered in time (with loans or without)
            x = line(lender)
            x["asked"] += 1
            x["answered_in_time"] += 1
        for lender in d.get("lenders_failed") or []:   # asked, no answer in time
            line(lender)["asked"] += 1
        answerers = d.get("answered_by") or []         # their records were part of the answer
        for lender in answerers:
            a = line(lender)
            a["checks_answered"] += 1
            a["share"] += price * ANSWERER_SHARE / len(answerers)
    withheld_total = 0.0
    for v in lines.values():
        rate = v["answered_in_time"] / v["asked"] if v["asked"] else None
        v["answer_rate"] = round(rate, 4) if rate is not None else None
        v["earns_share"] = rate is None or rate >= MIN_ANSWER_RATE
        v["earned"] = round(v["share"] if v["earns_share"] else 0.0, 2)
        v["withheld"] = round(0.0 if v["earns_share"] else v["share"], 2)
        withheld_total += v["withheld"]
        v["fees_owed"] = round(v["fees_owed"], 2)
        v["fayda_fees"] = round(v["fayda_checks"] * fayda_fee, 2) if fayda_fee is not None else None
        v["net_to_pay"] = round(v["fees_owed"] + (v["fayda_fees"] or 0) - v["earned"], 2)
        del v["share"]
    total = round(sum(v["fees_owed"] for v in lines.values()), 2)
    paid_out = round(sum(v["earned"] for v in lines.values()), 2)
    return {"month": month, "currency": CURRENCY, "lenders": lines, "total_fees": total,
            "fayda_fee_per_check": fayda_fee,
            "fayda_fee_note": None if fayda_fee is not None else "FaydaVerse's price per check is not known yet: not billed.",
            "paid_to_answering_lenders": paid_out, "withheld_below_answer_bar": round(withheld_total, 2),
            "kept_by_the_service": round(total - paid_out, 2)}
