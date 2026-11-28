"""Fairness check for the score.

The score never sees gender, ethnicity, religion or region. That is not enough on its own: other
facts can stand in for them. Singapore's financial regulator (MAS) asks lenders to test credit
scores for this with its Veritas method, and the EU AI Act counts credit scoring as high-risk AI
that must be checked for bias. This is a small version of that check.

It needs a research sample of people who agreed to give a group label (for example region or
gender) for this test only. The labels are kept apart from the service and never used in the
score. Each row has the person's score, whether they repaid, and their group:

    python -m faydascore.fairness sample.csv --group region --cutoff 55

What it compares across groups:
  approval share       share at or above the cut-off. Flagged when the lowest group's share is under
                       0.8 of the highest (the "four-fifths" rule of thumb in US fair-lending reviews)
  equal opportunity    of the people who did repay, the share the cut-off would have approved.
                       Flagged when groups differ by more than 10 points
  calibration          in each band, the share who repaid. Flagged when groups differ by more than
                       10 points: the same score should mean the same risk for everyone
  separation           how well the score ranks repayers above non-repayers in each group (AUC).
                       Flagged when groups differ by more than 0.05

A flag is a reason to look closer, not proof of bias. Groups under 100 people are marked as too
small to judge.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

BANDS = ((75, "strong"), (55, "fair"), (0, "weak"))   # the points table's bands
MIN_GROUP = 100


def auc(scores: list[float], outcomes: list[bool]) -> float | None:
    """Chance a random repayer scores above a random non-repayer (ties count half), by ranks."""
    pos = sum(1 for o in outcomes if o)
    neg = len(outcomes) - pos
    if not pos or not neg:
        return None
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    rank_sum = sum(r for r, o in zip(ranks, outcomes) if o)
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg)


def _band(score: float) -> str:
    return next(name for floor, name in BANDS if score >= floor)


def _share(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def report(rows: list[dict], cutoff: float = 55) -> dict:
    """rows: dicts with 'score' (0-100), 'repaid' (bool) and 'group'."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(str(r["group"]), []).append(r)
    per: dict[str, dict] = {}
    for name, rs in sorted(groups.items()):
        approved = [r for r in rs if r["score"] >= cutoff]
        repayers = [r for r in rs if r["repaid"]]
        a = auc([r["score"] for r in rs], [bool(r["repaid"]) for r in rs])
        per[name] = {
            "people": len(rs),
            "too_small": len(rs) < MIN_GROUP,
            "approval_share": _share(len(approved), len(rs)),
            "repayers_approved": _share(sum(1 for r in repayers if r["score"] >= cutoff), len(repayers)),
            "repaid_by_band": {band: _share(sum(1 for r in rs if _band(r["score"]) == band and r["repaid"]),
                                            sum(1 for r in rs if _band(r["score"]) == band))
                               for _, band in BANDS},
            "auc": round(a, 4) if a is not None else None,
        }
    judged = {k: v for k, v in per.items() if not v["too_small"]}
    flags: list[str] = []

    def spread(values):
        values = [v for v in values if v is not None]
        return (min(values), max(values)) if len(values) >= 2 else None

    s = spread([v["approval_share"] for v in judged.values()])
    if s and s[1] > 0 and s[0] / s[1] < 0.8:
        flags.append(f"Approval shares differ: the lowest group is approved {s[0] / s[1]:.2f} times as often as the highest (under 0.8).")
    s = spread([v["repayers_approved"] for v in judged.values()])
    if s and s[1] - s[0] > 0.10:
        flags.append(f"Of people who repaid, approval differs by {100 * (s[1] - s[0]):.0f} points between groups.")
    for _, band in BANDS:
        s = spread([v["repaid_by_band"][band] for v in judged.values()])
        if s and s[1] - s[0] > 0.10:
            flags.append(f"In the {band} band, repayment differs by {100 * (s[1] - s[0]):.0f} points: the same score means different risk.")
    s = spread([v["auc"] for v in judged.values()])
    if s and s[1] - s[0] > 0.05:
        flags.append(f"The score ranks people less well in some groups (AUC {s[0]:.2f} against {s[1]:.2f}).")
    return {"cutoff": cutoff, "groups": per, "flags": flags,
            "verdict": "look closer" if flags else "no gap above the thresholds",
            "note": "A flag is a reason to investigate, not proof of bias. Groups under 100 people are not judged."}


def read(path: str | Path, group: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return [{"score": float(r["score"]), "repaid": r["repaid"].strip().lower() in ("1", "true", "yes"),
                 "group": r[group]} for r in csv.DictReader(f)]


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or "--group" not in args:
        print("python -m faydascore.fairness sample.csv --group <column> [--cutoff 55]")
        sys.exit(2)
    cutoff = float(args[args.index("--cutoff") + 1]) if "--cutoff" in args else 55
    print(json.dumps(report(read(args[0], args[args.index("--group") + 1]), cutoff), indent=1))
