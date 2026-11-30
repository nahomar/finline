"""Invoices and payouts, issued once a month from the billing statement (billing.py).

A lender whose fees (and Fayda's fee, passed through) are more than what it earned by answering gets an invoice;
one that earned more gets a payout. Each has a number, is issued once per lender and month, and is marked paid by
FINline staff with the payment's reference. FINline never holds anyone's money for them: these are bills between
FINline and the institutions it serves.

These are pro-forma documents until FINline is a registered company with a tax number; tax is not added here.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

from .billing import CURRENCY, statement

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    number TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    lender_id TEXT NOT NULL,
    month TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    lines TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT NOT NULL,
    paid_at TEXT,
    payment_ref TEXT,
    UNIQUE (lender_id, month)
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Invoices:
    def __init__(self, db) -> None:
        self.db = db
        self.db.executescript(SCHEMA)

    def issue(self, store, month: str, *, fayda_fee: float | None = None, allow_open_month: bool = False) -> list[dict]:
        """Issue every lender's invoice or payout for a month. A month is issued once it has ended."""
        if not (len(month) == 7 and month[4] == "-" and month[:4].isdigit() and month[5:].isdigit() and 1 <= int(month[5:]) <= 12):
            raise ValueError("Give the month as YYYY-MM.")
        if month >= date.today().strftime("%Y-%m") and not allow_open_month:
            raise ValueError("A month is invoiced after it ends.")
        if self.db.execute("SELECT 1 FROM invoices WHERE month = ? LIMIT 1", (month,)).fetchone():
            raise ValueError(f"{month} is already invoiced.")
        st = statement(store, month, fayda_fee)
        out = []
        with self.db.transaction():
            for n, (lender_id, v) in enumerate(sorted(st["lenders"].items()), start=1):
                if not v["net_to_pay"]:
                    continue
                kind = "invoice" if v["net_to_pay"] > 0 else "payout"
                number = f"FL-{month.replace('-', '')}-{n:03d}{'' if kind == 'invoice' else 'P'}"
                lines = [{"what": f"{v['checks_made']} checks", "amount": v["fees_owed"]}]
                if v["fayda_fees"]:
                    lines.append({"what": f"{v['fayda_checks']} Fayda checks, passed through at cost", "amount": v["fayda_fees"]})
                if v["earned"]:
                    lines.append({"what": f"Earned: your records answered {v['checks_answered']} checks", "amount": -v["earned"]})
                self.db.execute("INSERT INTO invoices (number, kind, lender_id, month, issued_at, lines, amount, currency) "
                                "VALUES (?,?,?,?,?,?,?,?)", (number, kind, lender_id, month, _now(), json.dumps(lines),
                                                             abs(v["net_to_pay"]), CURRENCY))
                out.append(self.get(number))
        return out

    def get(self, number: str) -> dict:
        r = self.db.execute("SELECT * FROM invoices WHERE number = ?", (number,)).fetchone()
        if r is None:
            raise KeyError(number)
        d = dict(r)
        d["lines"] = json.loads(d["lines"])
        d["note"] = "Pro-forma until FINline is registered with a tax number. Tax not added."
        return d

    def paid(self, number: str, ref: str) -> dict:
        if not ref.strip():
            raise ValueError("Give the payment's reference.")
        cur = self.db.execute("UPDATE invoices SET paid_at = ?, payment_ref = ? WHERE number = ? AND paid_at IS NULL",
                              (_now(), ref.strip()[:120], number))
        if cur.rowcount == 0:
            self.get(number)
            raise ValueError("Already marked paid.")
        return self.get(number)

    def list(self, *, month: str | None = None, lender_id: str | None = None) -> list[dict]:
        q, args = "SELECT number FROM invoices WHERE 1 = 1", []
        if month:
            q, args = q + " AND month = ?", args + [month]
        if lender_id:
            q, args = q + " AND lender_id = ?", args + [lender_id]
        return [self.get(r["number"]) for r in self.db.execute(q + " ORDER BY month DESC, number", args)]
