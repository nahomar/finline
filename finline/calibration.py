"""What a score means in money terms: the share of people with that score who did not repay.

A bank's credit team does not decide on "72, fair". It decides on "about 1 in 4 people like this
default". This module turns a score into a default rate, always with a range and always saying
where it was measured.

Two sources, best first:

  The lender's own past loans. A lender sends the scores it saw and whether each borrower then
  defaulted (no names, no Fayda numbers: just two numbers per loan). The scores are cut into
  equal-sized groups, the default rate is measured in each, and the rates are smoothed so a
  higher score never shows a higher default rate (the "pool adjacent violators" method). At least
  MIN_PEOPLE loans are needed.

  The model's own test, by band. Until a lender has calibrated, the band's measured rate is used
  (today: Nigerian data). It is labelled as such.

Every range is a 95% Wilson interval: with few people, the range is wide, and it says so.

    python -m finline.calibration outcomes.csv --lender lender-b [--db finline.db]

outcomes.csv has two columns: score (0-100) and defaulted (1 or 0).
"""
from __future__ import annotations

import csv
import json
import math
import sys
from datetime import datetime, timezone

from .db import Database, connect

MIN_PEOPLE = 200
GROUPS = 10

SCHEMA = """
CREATE TABLE IF NOT EXISTS calibrations (
    lender_id TEXT NOT NULL,
    model TEXT NOT NULL,
    fitted_at TEXT NOT NULL,
    people INTEGER NOT NULL,
    table_json TEXT NOT NULL,
    PRIMARY KEY (lender_id, model)
);
"""


def wilson(defaults: float, people: float, z: float = 1.96) -> tuple[float, float]:
    """95% range for a rate measured on `people`."""
    if people <= 0:
        return 0.0, 1.0
    p = defaults / people
    centre = (p + z * z / (2 * people)) / (1 + z * z / people)
    half = z * math.sqrt(p * (1 - p) / people + z * z / (4 * people * people)) / (1 + z * z / people)
    return max(0.0, centre - half), min(1.0, centre + half)


def _pool(groups: list[dict]) -> list[dict]:
    """Pool adjacent groups until the default rate never rises as the score rises."""
    blocks = [dict(g) for g in groups]
    i = 0
    while i < len(blocks) - 1:
        a, b = blocks[i], blocks[i + 1]
        if b["defaults"] / b["people"] > a["defaults"] / a["people"]:
            blocks[i] = {"from": a["from"], "to": b["to"], "people": a["people"] + b["people"],
                         "defaults": a["defaults"] + b["defaults"]}
            del blocks[i + 1]
            i = max(i - 1, 0)
        else:
            i += 1
    return blocks


def fit(rows: list[tuple[float, bool]], groups: int = GROUPS) -> list[dict]:
    """rows: (score, defaulted). Returns score ranges with their default rate and 95% range."""
    rows = [(float(s), bool(d)) for s, d in rows if s is not None]
    if len(rows) < MIN_PEOPLE:
        raise ValueError(f"At least {MIN_PEOPLE} past loans are needed to calibrate; got {len(rows)}.")
    rows.sort(key=lambda r: r[0])
    size = len(rows) / groups
    raw, start = [], 0
    for g in range(groups):
        end = round((g + 1) * size)
        while end < len(rows) and end > 0 and rows[end][0] == rows[end - 1][0]:
            end += 1          # never split people with the same score
        chunk = rows[start:end]
        if chunk:
            raw.append({"from": chunk[0][0], "to": chunk[-1][0], "people": len(chunk),
                        "defaults": sum(1 for _, d in chunk if d)})
        start = end
        if start >= len(rows):
            break
    out = []
    for b in _pool(raw):
        low, high = wilson(b["defaults"], b["people"])
        out.append({"from": b["from"], "to": b["to"], "people": b["people"],
                    "default_rate": round(b["defaults"] / b["people"], 4), "low": round(low, 4), "high": round(high, 4)})
    return out


def _find(table: list[dict], score: float) -> dict:
    for row in table:
        if score <= row["to"]:
            return row
    return table[-1]


class Calibrations:
    def __init__(self, db: "str | Database") -> None:
        self.db = connect(db)
        self.db.executescript(SCHEMA)

    def save(self, lender_id: str, model: str, rows: list[tuple[float, bool]]) -> dict:
        table = fit(rows)
        at = datetime.now(timezone.utc).isoformat()
        self.db.execute("INSERT INTO calibrations VALUES (?,?,?,?,?) ON CONFLICT (lender_id, model) DO UPDATE SET "
                        "fitted_at = excluded.fitted_at, people = excluded.people, table_json = excluded.table_json",
                        (lender_id, model, at, len(rows), json.dumps(table)))
        return {"lender_id": lender_id, "model": model, "people": len(rows), "fitted_at": at, "groups": table}

    def get(self, lender_id: str, model: str) -> dict | None:
        r = self.db.execute("SELECT fitted_at, people, table_json FROM calibrations WHERE lender_id = ? AND model = ?",
                            (lender_id, model)).fetchone()
        return {"fitted_at": r["fitted_at"], "people": r["people"], "groups": json.loads(r["table_json"])} if r else None

    def default_rate(self, lender_id: str, model_obj, score: float | None, band: str | None) -> dict | None:
        """The best default rate for this score: the lender's own calibration, else the band's test."""
        if score is None:
            return None
        own = self.get(lender_id, getattr(model_obj, "name", ""))
        if own:
            row = _find(own["groups"], score)
            return {"default_rate": row["default_rate"], "low": row["low"], "high": row["high"],
                    "people_measured": row["people"], "scores": [row["from"], row["to"]],
                    "measured_on": f"this lender's own {own['people']} past loans, fitted {own['fitted_at'][:10]}",
                    "checked_in_ethiopia": True}
        ev = getattr(model_obj, "evidence", None)
        if not ev or band not in ev.get("bands", {}):
            return None
        people, repaid = ev["bands"][band]
        defaults = people * (1 - repaid)
        low, high = wilson(defaults, people)
        return {"default_rate": round(1 - repaid, 4), "low": round(low, 4), "high": round(high, 4),
                "people_measured": people, "scores": None, "measured_on": f"{ev['measured_on']} Measured on the {people:,} people in the {band} band.",
                "checked_in_ethiopia": False}


def read(path: str) -> list[tuple[float, bool]]:
    with open(path, newline="", encoding="utf-8") as f:
        return [(float(r["score"]), r["defaulted"].strip().lower() in ("1", "true", "yes")) for r in csv.DictReader(f)]


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or "--lender" not in args:
        print("python -m finline.calibration outcomes.csv --lender <id> [--model points-table-v1] [--db finline.db]")
        sys.exit(2)
    model = args[args.index("--model") + 1] if "--model" in args else "points-table-v1"
    db = args[args.index("--db") + 1] if "--db" in args else "finline.db"
    out = Calibrations(db).save(args[args.index("--lender") + 1], model, read(args[0]))
    print(json.dumps(out, indent=1))
