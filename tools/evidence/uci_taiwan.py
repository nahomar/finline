"""FINline's own score, run unchanged on real repayment histories: the UCI "Default of Credit Card Clients" data
(Yeh and Lien 2009; https://archive.ics.uci.edu/dataset/350, CC BY 4.0). 30,000 card holders in Taiwan, April to
September 2005: each month's repayment status, then whether they defaulted the next month.

Each client's six months become one loan with six monthly instalments (status -1 or 0: paid on its due date; k >= 1:
paid k months late, or still unpaid at the end of September if that is later; -2, no spending that month: left out).
The score sees only those six months, as of 30 September 2005, and never the outcome, sex, age, education or marriage.

    python tools/evidence/uci_taiwan.py ~/ethioshare/datasets/uci-taiwan/clients.csv

The data is not in this repository. Card holders in Taiwan in 2005 are not Ethiopian borrowers: this shows the score
ranks real repayment behaviour, not how it will do in Ethiopia.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from finline.models import Instalment, Loan  # noqa: E402
from finline.score import score  # noqa: E402

AS_OF = date(2005, 9, 30)
MONTHS = (("PAY_6", 4, "PAY_AMT6"), ("PAY_5", 5, "PAY_AMT5"), ("PAY_4", 6, "PAY_AMT4"),
          ("PAY_3", 7, "PAY_AMT3"), ("PAY_2", 8, "PAY_AMT2"), ("PAY_0", 9, "PAY_AMT1"))


def to_loan(row: dict) -> Loan:
    inst = []
    for status_col, month, amt_col in MONTHS:
        s = int(row[status_col])
        if s == -2:
            continue
        due = date(2005, month, 1)
        paid = due if s <= 0 else due + timedelta(days=30 * s)
        inst.append(Instalment(due, max(1.0, float(row[amt_col])), paid if paid <= AS_OF else None))
    limit = float(row["LIMIT_BAL"])
    return Loan(f"uci-{row['ID']}", "uci", limit, date(2005, 3, 1), tuple(inst), balance=max(0.0, float(row["BILL_AMT1"])), limit=limit)


def auc(pos: list[float], neg: list[float]) -> float:
    """Chance a defaulter is ranked riskier than a non-defaulter (ties count half)."""
    ranked = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank, i, total = 0.0, 0, 0.0
    while i < len(ranked):
        j = i
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        mid = (i + j + 1) / 2
        total += mid * sum(1 for k in range(i, j) if ranked[k][1])
        i = j
    return (total - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def main(path: str) -> dict:
    rows = list(csv.DictReader(open(path)))
    results, unscored = [], []
    for r in rows:
        res = score([to_loan(r)], AS_OF)
        if res.score is None:   # FINline gives no score on too little history, by design
            unscored.append(int(r["default payment next month"]))
            continue
        results.append({"risk": 100 - res.score, "band": res.band, "bad": int(r["default payment next month"]),
                         "sex": {"1": "male", "2": "female"}.get(r["SEX"], "other"),
                         "age": "under 30" if int(r["AGE"]) < 30 else "30 to 49" if int(r["AGE"]) < 50 else "50 and over",
                         "late_now": int(r["PAY_0"]) >= 1})
    def a(sub):
        pos = [x["risk"] for x in sub if x["bad"]]
        neg = [x["risk"] for x in sub if not x["bad"]]
        return round(auc(pos, neg), 3) if pos and neg else None
    bands = {}
    for x in results:
        b = bands.setdefault(x["band"], [0, 0])
        b[0] += 1
        b[1] += x["bad"]
    baseline = round(auc([1.0 if x["late_now"] else 0.0 for x in results if x["bad"]],
                         [1.0 if x["late_now"] else 0.0 for x in results if not x["bad"]]), 3)
    out = {"clients": len(rows), "scored": len(results), "not_scored": len(unscored),
           "not_scored_default_rate": round(sum(unscored) / len(unscored), 3) if unscored else None,
           "defaulted": sum(x["bad"] for x in results),
           "auc_finline_score": a(results), "auc_late_this_month_only": baseline,
           "by_band": {k: {"clients": v[0], "default_rate": round(v[1] / v[0], 3)} for k, v in sorted(bands.items())},
           "by_sex": {g: a([x for x in results if x["sex"] == g]) for g in ("male", "female")},
           "by_age": {g: a([x for x in results if x["age"] == g]) for g in ("under 30", "30 to 49", "50 and over")}}
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else str(Path.home() / "ethioshare/datasets/uci-taiwan/clients.csv")), indent=1))
