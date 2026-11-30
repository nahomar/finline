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


# ---- each lender's own numbers ----------------------------------------------------------------------
LIMITS_SCHEMA = """
CREATE TABLE IF NOT EXISTS lender_limits (
    lender_id TEXT PRIMARY KEY,
    starter REAL NOT NULL,
    weak REAL NOT NULL,
    fair REAL NOT NULL,
    strong REAL NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT,
    approve_from REAL,
    review_from REAL
);
"""


class LenderLimits:
    """A lender's own starter amount and step-ups, and its own cut-offs. Until it sets them, the defaults above apply
    and no cut-off is shown. A cut-off is the lender's policy, shown beside the score as "your policy suggests";
    FINline never refuses anyone."""

    def __init__(self, db) -> None:
        self.db = db
        self.db.executescript(LIMITS_SCHEMA)
        self.db.add_column("lender_limits", "approve_from", "REAL")
        self.db.add_column("lender_limits", "review_from", "REAL")

    def cutoffs(self, lender_id: str) -> dict | None:
        r = self.db.execute("SELECT approve_from, review_from FROM lender_limits WHERE lender_id = ?", (lender_id,)).fetchone()
        return {"approve_from": r["approve_from"], "review_from": r["review_from"]} if r and r["approve_from"] is not None else None

    def set_cutoffs(self, lender_id: str, approve_from: float | None, review_from: float | None) -> dict | None:
        if approve_from is None:
            review_from = None
        elif not (0 <= (review_from if review_from is not None else approve_from) <= approve_from <= 100):
            raise ValueError("Cut-offs are scores from 0 to 100, and review starts at or below approve.")
        if self.db.execute("SELECT 1 FROM lender_limits WHERE lender_id = ?", (lender_id,)).fetchone() is None:
            mine = self.get(lender_id)
            self.set(lender_id, mine["starter"], mine["weak"], mine["fair"], mine["strong"])
        self.db.execute("UPDATE lender_limits SET approve_from = ?, review_from = ? WHERE lender_id = ?", (approve_from, review_from, lender_id))
        return self.cutoffs(lender_id)

    def policy(self, lender_id: str, usable: bool, score: float | None) -> dict | None:
        c = self.cutoffs(lender_id)
        if not c or not usable or score is None:
            return None
        review = c["review_from"] if c["review_from"] is not None else c["approve_from"]
        says = "approve" if score >= c["approve_from"] else "review" if score >= review else "decline"
        return {**c, "suggests": says, "note": "Your own policy's cut-offs, shown as advice. Your staff decide."}

    def get(self, lender_id: str) -> dict:
        r = self.db.execute("SELECT * FROM lender_limits WHERE lender_id = ?", (lender_id,)).fetchone()
        if r is None:
            return {"starter": STARTER_AMOUNT, **STEP_UP, "set_by_lender": False, "updated_at": None,
                    "approve_from": None, "review_from": None}
        return {"starter": r["starter"], "weak": r["weak"], "fair": r["fair"], "strong": r["strong"],
                "set_by_lender": True, "updated_at": r["updated_at"], "updated_by": r["updated_by"],
                "approve_from": r["approve_from"], "review_from": r["review_from"]}

    def set(self, lender_id: str, starter: float, weak: float, fair: float, strong: float, by: str | None = None) -> dict:
        from datetime import datetime, timezone
        if not 100 <= starter <= 1_000_000:
            raise ValueError("The starter amount is between 100 and 1,000,000 birr.")
        if not all(0.5 <= x <= 5 for x in (weak, fair, strong)):
            raise ValueError("Each step-up is between 0.5 and 5 times the largest loan repaid in full.")
        if not weak <= fair <= strong:
            raise ValueError("A stronger band never gets a smaller step-up: weak, then fair, then strong.")
        self.db.execute("INSERT INTO lender_limits (lender_id, starter, weak, fair, strong, updated_at, updated_by) "
                        "VALUES (?,?,?,?,?,?,?) ON CONFLICT (lender_id) DO UPDATE SET "
                        "starter = excluded.starter, weak = excluded.weak, fair = excluded.fair, strong = excluded.strong, "
                        "updated_at = excluded.updated_at, updated_by = excluded.updated_by",
                        (lender_id, starter, weak, fair, strong, datetime.now(timezone.utc).isoformat(), by))
        return self.get(lender_id)

    def suggest_for(self, lender_id: str, usable: bool, band: str | None, largest_repaid: float, **kw) -> dict:
        mine = self.get(lender_id)
        out = suggest(usable, band, largest_repaid, starter=mine["starter"],
                      step_up={"weak": mine["weak"], "fair": mine["fair"], "strong": mine["strong"]}, **kw)
        out["lender_numbers"] = mine["set_by_lender"]
        return out
