"""Back-test: would the score have separated people who repaid from people who did not?

Run on made-up data it only proves that the pipeline works. Pointed at a lender's real past
loans (names removed), the same code answers the question the pilot depends on.

    python -m faydascore.backtest
"""
from __future__ import annotations

from datetime import date

from .score import score
from .synth import make_people


def auc(scores: list[float], outcomes: list[bool]) -> float:
    """Chance that a randomly chosen repayer scores higher than a randomly chosen non-repayer."""
    pos = [s for s, o in zip(scores, outcomes) if o]
    neg = [s for s, o in zip(scores, outcomes) if not o]
    if not pos or not neg:
        return float("nan")
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def run(n: int = 3000, as_of: date = date(2026, 11, 1), seed: int = 7) -> dict:
    people = make_people(n, as_of, seed)
    scored = [(score(list(p.loans), as_of), p.repays_next_loan) for p in people]
    usable = [(r.score, ok) for r, ok in scored if r.usable]
    table = []
    for lo, hi, name in ((75, 101, "strong (75+)"), (55, 75, "fair (55-74)"), (0, 55, "weak (<55)")):
        group = [ok for s, ok in usable if lo <= s < hi]
        table.append({"band": name, "people": len(group),
                      "repaid_share": round(sum(group) / len(group), 3) if group else None})
    return {
        "people": n,
        "scored": len(usable),
        "not_enough_history": n - len(usable),
        "repaid_share_overall": round(sum(ok for _, ok in usable) / len(usable), 3),
        "auc": round(auc([s for s, _ in usable], [ok for _, ok in usable]), 3),
        "by_band": table,
    }


if __name__ == "__main__":
    out = run()
    print("MADE-UP DATA: this checks the pipeline, not real-world accuracy.\n")
    print(f"People: {out['people']}   scored: {out['scored']}   not enough history: {out['not_enough_history']}")
    print(f"Repaid the next loan (all scored): {out['repaid_share_overall']:.1%}")
    print(f"Separation (AUC, 0.5 = no better than chance, 1.0 = perfect): {out['auc']}\n")
    for row in out["by_band"]:
        share = f"{row['repaid_share']:.1%}" if row["repaid_share"] is not None else "n/a"
        print(f"  {row['band']:<14} {row['people']:>5} people   repaid: {share}")
