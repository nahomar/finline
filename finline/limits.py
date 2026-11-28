"""A suggested loan limit: a starting point for the lender, never a decision.

The rule is the one digital lenders use in Kenya and elsewhere: start small, and let the limit
grow as the person repays. It is written out in full so a credit officer can explain it:

  No usable record    the lender's starter amount (the "starter path")
  weak band           up to the largest loan already repaid in full: no step up yet
  fair band           up to 1.5 times the largest loan repaid in full
  strong band         up to 2 times the largest loan repaid in full

If the lender also sent a cash-flow view (cashflow.py), the limit is cut so that the monthly
instalment stays within what the person's money coming in can carry over the loan's term.
Interest is not included; the lender adds its own.

The lender can change every number here. The suggestion never refuses anyone and never changes the score.
"""
from __future__ import annotations

STEP_UP = {"weak": 1.0, "fair": 1.5, "strong": 2.0}
STARTER_AMOUNT = 1000.0   # birr; a placeholder the lender sets


def suggest(usable: bool, band: str | None, largest_repaid: float, *, affordable_instalment: float | None = None,
            months: int | None = None, starter: float = STARTER_AMOUNT, step_up: dict | None = None) -> dict:
    steps = step_up or STEP_UP
    basis: list[str] = []
    if not usable or not band:
        amount = starter
        basis.append(f"No usable record yet: the starter amount of {starter:,.0f} birr.")
    elif largest_repaid <= 0:
        amount = starter
        basis.append(f"No loan repaid in full yet: the starter amount of {starter:,.0f} birr.")
    else:
        amount = largest_repaid * steps.get(band, 1.0)
        basis.append(f"{steps.get(band, 1.0):g} times the largest loan repaid in full "
                     f"({largest_repaid:,.0f} birr), for the {band} band.")
    if affordable_instalment is not None and months:
        carry = max(0.0, affordable_instalment) * months
        if carry < amount:
            amount = carry
            basis.append(f"Cut to what the money coming in can carry: {affordable_instalment:,.0f} birr "
                         f"a month for {months} months.")
        else:
            basis.append(f"Within what the money coming in can carry over {months} months.")
    amount = round(max(0.0, amount) / 100) * 100   # round to the nearest 100 birr
    return {"amount": amount, "currency": "ETB", "basis": basis,
            "note": "A starting point that the lender's own policy can change. Interest is not included. "
                    "It never refuses anyone."}
