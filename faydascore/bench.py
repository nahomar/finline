"""Speed test: how many people can one processor core score per second?

    python -m faydascore.bench [people]

Uses made-up people, so it measures speed only.
"""
from __future__ import annotations

import sys
import time
from datetime import date

from .score import PointsTable, load_model
from .synth import make_people


def run(n: int = 20000) -> dict:
    as_of = date(2026, 11, 1)
    people = make_people(n, as_of, seed=11)
    loans = sum(len(p.loans) for p in people)
    out = {"people": n, "loans": loans}
    for label, model in (("points_table_v1", PointsTable()), ("fitted_scorecard_v2", load_model("v2"))):
        t0 = time.perf_counter()
        for p in people:
            model.score(list(p.loans), as_of)
        secs = time.perf_counter() - t0
        out[label] = {"seconds": round(secs, 2), "people_per_second_per_core": round(n / secs)}
    return out


if __name__ == "__main__":
    r = run(int(sys.argv[1]) if len(sys.argv) > 1 else 20000)
    print(f"{r['people']:,} made-up people, {r['loans']:,} loans")
    for k in ("points_table_v1", "fitted_scorecard_v2"):
        rate = r[k]["people_per_second_per_core"]
        print(f"  {k}: {rate:,} people a second on one core"
              f"  ->  130 million people in {130_000_000 / rate / 3600:.1f} hours on one core,"
              f" or {130_000_000 / rate / 3600 / 32 * 60:.0f} minutes on 32 cores")
