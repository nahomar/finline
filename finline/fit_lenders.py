"""Fit the score on partner lenders' past loans (Week 2, item 9 of the plan submitted to KAMA).

    python -m finline.fit_lenders lender-a.csv lender-b.csv --out model.json [--profile p.json] [--test-from 2026-01-01]

Each file is a lender's own loan file, in any layout `importer.read` understands (one row per instalment), with
names removed. Every past loan becomes one case: the person's other loans at that lender, as they stood the day this
loan was opened (no look-ahead: later payments are not seen, and a status is dropped because it carries no date),
and whether this loan then went bad (`holdout.went_bad`). The scorecard is fitted with `train.fit`, which reports
accuracy on loans it did not see (five-fold cross-validation).

With --test-from, the fit uses only loans opened before that date, and the report adds how the fitted model ranks
loans opened on or after it: the honest test, since a pilot scores loans that come later.

To use the result: set FINLINE_MODEL to the file's path (`score.load_model` reads it as a FittedScorecard), or
FINLINE_CHALLENGER to run it silently beside the points table first. Needs numpy and scikit-learn
(requirements-train.txt). Running it for real needs Ethiopian loans from partner lenders.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from . import importer
from .holdout import went_bad


@dataclass(frozen=True)
class Case:
    loans: tuple
    as_of: date
    repaid: bool


def cases_from(loans_by_person: dict, as_of: date, bad_days: int = 30) -> list[Case]:
    out = []
    for loans in loans_by_person.values():
        for loan in loans:
            if not loan.own:
                continue
            bad = went_bad(loan, as_of, bad_days)
            if bad is None:
                continue
            history = tuple(replace(l, status="normal") for l in loans if l is not loan and l.opened < loan.opened)
            out.append(Case(history, loan.opened, not bad))
    return out


def load_files(paths: list[str], profile: dict | None = None) -> dict:
    """All files' loans by Fayda number. Each file is one lender, named after the file."""
    people: dict = {}
    for path in paths:
        reading = importer.read(Path(path).read_text(encoding="utf-8-sig"), profile)
        if not reading.rows:
            raise ValueError(f"{path}: no rows could be read. {'; '.join(reading.problem_texts()[:3])}")
        for fin, loans in reading.loans(Path(path).stem).items():
            people.setdefault(fin, []).extend(loans)
    return people


def out_of_time(spec: dict, cases: list[Case]) -> dict:
    """How the fitted scorecard ranks later loans it never saw."""
    from .backtest import auc
    from .score import FittedScorecard
    model = FittedScorecard(spec)
    scored = [(r.score, c.repaid) for r, c in ((model.score(list(c.loans), c.as_of), c) for c in cases) if r.usable]
    if not scored:
        return {"loans": len(cases), "scored": 0}
    bands = {}
    for name, lo in (("strong", spec["bands"]["strong"]), ("fair", spec["bands"]["fair"]), ("weak", 0)):
        hi = {"strong": 101, "fair": spec["bands"]["strong"], "weak": spec["bands"]["fair"]}[name]
        rows = [ok for s, ok in scored if lo <= s < hi]
        bands[name] = {"loans": len(rows), "bad_rate": round(1 - sum(rows) / len(rows), 4) if rows else None}
    return {"loans": len(cases), "scored": len(scored), "auc": round(auc([s for s, _ in scored], [ok for _, ok in scored]), 4),
            "by_band": bands}


def run(paths: list[str], *, name: str = "scorecard-lenders", profile: dict | None = None, test_from: date | None = None,
        as_of: date | None = None, bad_days: int = 30) -> dict:
    from .train import fit
    as_of = as_of or date.today()
    cases = cases_from(load_files(paths, profile), as_of, bad_days)
    train = [c for c in cases if test_from is None or c.as_of < test_from]
    later = [c for c in cases if test_from is not None and c.as_of >= test_from]
    if len(train) < 50:
        raise ValueError(f"Only {len(train)} loans to fit on: at least 50 are needed, and many more for a trustworthy model.")
    spec = fit(train, name, f"Partner lenders' past loans: {', '.join(Path(p).stem for p in paths)}")
    spec["report"]["bad_days"] = bad_days
    if later:
        spec["report"]["out_of_time"] = {"from": test_from.isoformat(), **out_of_time(spec, later)}
    return spec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fit the score on partner lenders' past loans.")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="scorecard-lenders")
    ap.add_argument("--profile", help="a saved profile (importer) for files not in FINline's own format")
    ap.add_argument("--test-from", help="fit on loans opened before this date (YYYY-MM-DD); test on the rest")
    ap.add_argument("--bad-days", type=int, default=30)
    a = ap.parse_args(argv)
    spec = run(a.files, name=a.name, profile=importer.load_profile(a.profile) if a.profile else None,
               test_from=date.fromisoformat(a.test_from) if a.test_from else None, bad_days=a.bad_days)
    Path(a.out).write_text(json.dumps(spec, indent=1), encoding="utf-8")
    r = spec["report"]
    print(f"Fitted on {r['people_scored']} loans; on loans it did not see: AUC {r['auc_held_out']}.")
    if "out_of_time" in r:
        o = r["out_of_time"]
        print(f"Loans opened from {o['from']}: {o['scored']} scored, AUC {o.get('auc')}.")
    print(f"Written to {a.out}. Use it with FINLINE_CHALLENGER={a.out} first, then FINLINE_MODEL.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
