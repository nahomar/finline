"""Speed tests, on made-up people, so they measure speed only.

    python -m faydascore.bench [people]
        How many people one processor core can score per second (the score alone).

    python -m faydascore.bench --service [--db PATH_OR_POSTGRESQL_URL] [--checks 2000] [--workers 8]
        The whole path a lender's check takes: consent request, the person's approval, the check
        (lenders asked, rules, score, warnings, audit entries), with several checks at once. This is
        what a lender would see, and it includes the database. Default database: a SQLite file.
"""
from __future__ import annotations

import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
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


def service_run(db: str | None = None, checks: int = 2000, workers: int = 8) -> dict:
    """End-to-end checks against the service, `workers` at a time."""
    from .connectors import InMemoryLender
    from .consent import ConsentStore
    from .identity import KeyRing, MockFayda
    from .service import FaydaScoreService
    as_of = date(2026, 11, 1)
    db = db or tempfile.mktemp(suffix=".db", prefix="faydascore-bench-")
    keyring = KeyRing("bench-secret")
    store = ConsentStore(db, chain_key=keyring.audit_key())
    identity = MockFayda()
    service = FaydaScoreService(store, identity, keyring)
    service.MAX_CHECKS_PER_LENDER_PER_HOUR = 10 ** 9
    people = make_people(checks, as_of, seed=5)
    fins = [f"3{i:011d}" for i in range(checks)]
    service.register_lender(InMemoryLender("lender-a", "A", {f: list(p.loans) for f, p in zip(fins, people)}))
    service.register_lender(InMemoryLender("lender-b", "B"))

    def one(fin: str) -> float:
        c = service.request_consent(fin, "lender-b", "Loan application", 7)
        service.confirm_consent(c.id, fin, identity.peek_code(c.txn_id))
        t0 = time.perf_counter()
        service.check(fin, "lender-b", c.id, as_of=as_of)
        return time.perf_counter() - t0

    t0 = time.perf_counter()
    with ThreadPoolExecutor(workers) as pool:
        latencies = sorted(pool.map(one, fins))
    secs = time.perf_counter() - t0
    q = lambda p: round(1000 * latencies[min(len(latencies) - 1, int(p * len(latencies)))], 1)
    return {"database": store.db.kind, "checks": checks, "workers": workers, "seconds": round(secs, 2),
            "full_checks_per_second": round(checks / secs, 1),
            "check_ms": {"median": round(1000 * statistics.median(latencies), 1), "p95": q(0.95), "p99": q(0.99)},
            "audit_intact": store.verify_audit_chain()}


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--service" in args:
        opt = lambda name, default: args[args.index(name) + 1] if name in args else default
        r = service_run(opt("--db", None), int(opt("--checks", 2000)), int(opt("--workers", 8)))
        print(f"{r['checks']:,} full checks on {r['database']}, {r['workers']} at a time: {r['full_checks_per_second']:,} a second; "
              f"one check {r['check_ms']['median']} ms (median), {r['check_ms']['p95']} ms (95th percentile); "
              f"audit trail intact: {r['audit_intact']}")
        sys.exit(0)
    r = run(int(sys.argv[1]) if len(sys.argv) > 1 else 20000)
    print(f"{r['people']:,} made-up people, {r['loans']:,} loans")
    for k in ("points_table_v1", "fitted_scorecard_v2"):
        rate = r[k]["people_per_second_per_core"]
        print(f"  {k}: {rate:,} people a second on one core"
              f"  ->  130 million people in {130_000_000 / rate / 3600:.1f} hours on one core,"
              f" or {130_000_000 / rate / 3600 / 32 * 60:.0f} minutes on 32 cores")
