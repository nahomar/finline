"""Speed tests, on made-up people, so they measure speed only.

    python -m finline.bench [people]
        How many people one processor core can score per second (the score alone).

    python -m finline.bench --scale [--people 50000]
        Every model at national size: wallet transactions folded into each person's running ledger,
        cash-flow scores, repayment scores, and the ring index of shared phones. Prints how many
        processor cores a billion transactions and 100 million people a day would need.

    python -m finline.bench --service [--db PATH_OR_POSTGRESQL_URL] [--checks 2000] [--workers 8]
    python -m finline.bench --servers 4 [--db embedded|PATH|URL] [--checks 500]   several server processes, one database
        The whole path a lender's check takes: consent request, the person's approval, the check
        (lenders asked, rules, score, warnings, audit entries), with several checks at once. This is
        what a lender would see, and it includes the database. Default database: a SQLite file.
"""
from __future__ import annotations

import json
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


TARGET = {"transactions_per_day": 1_000_000_000, "people_per_day": 100_000_000, "peak_over_average": 5}


def scale_run(people: int = 50_000, seed: int = 5) -> dict:
    import random
    from . import cashflow
    from .cashflow_score import CashflowPoints, make_statements
    from .network import RingIndex
    as_of = date(2026, 11, 1)
    # 1. wallet transactions, in time order, into each person's running ledger
    rows = [(f"p{i}", t) for i, (statement, _) in enumerate(make_statements(people, as_of, seed))
            for t in cashflow.parse(statement)]
    rows.sort(key=lambda r: r[1].day)
    stream = cashflow.Stream()
    t0 = time.perf_counter()
    for person, txn in rows:
        stream.add(person, txn)
    ingest = len(rows) / (time.perf_counter() - t0)
    # 2. cash-flow facts and score, per person
    model = CashflowPoints()
    t0 = time.perf_counter()
    for person in stream.books:
        model.score(stream.facts(person, as_of))
    cash_scores = len(stream.books) / (time.perf_counter() - t0)
    # 3. repayment scores (the points table)
    repay = run(min(people, 20_000))["points_table_v1"]["people_per_second_per_core"]
    # 4. the ring index: people linked to phones and numbers, then lookups
    rng = random.Random(seed)
    index, n_links = RingIndex(), people * 3
    t0 = time.perf_counter()
    for _ in range(n_links):
        index.link(f"k{rng.randrange(people)}", "device", f"d{rng.randrange(people)}")
    link_rate = n_links / (time.perf_counter() - t0)
    t0 = time.perf_counter()
    for i in range(people):
        index.group(f"k{i}")
    lookups = people / (time.perf_counter() - t0)

    peak = TARGET["peak_over_average"]
    per_second = lambda per_day: per_day / 86_400 * peak
    cores = lambda need, rate: round(need / rate, 2)
    return {
        "made_up_people": people, "transactions": len(rows),
        "per_core_per_second": {"transactions_into_ledgers": round(ingest), "cash_flow_scores": round(cash_scores),
                                "repayment_scores": repay, "ring_links_added": round(link_rate),
                                "ring_lookups": round(lookups)},
        "cores_at_peak_for": {
            "1_billion_transactions_a_day": cores(per_second(TARGET["transactions_per_day"]), ingest),
            "100_million_cash_flow_scores_a_day": cores(per_second(TARGET["people_per_day"]), cash_scores),
            "100_million_repayment_scores_a_day": cores(per_second(TARGET["people_per_day"]), repay),
            "100_million_ring_checks_a_day": cores(per_second(TARGET["people_per_day"]), lookups),
        },
        "peak_assumed": f"{peak} times the daily average",
        "memory_note": "about 80 numbers per person per ledger and about 150 bytes per ring link, in plain Python",
    }


def service_run(db: str | None = None, checks: int = 2000, workers: int = 8, *, fin_prefix: str = "3",
                verify: bool = True) -> dict:
    """End-to-end checks against the service, `workers` at a time."""
    from .connectors import InMemoryLender
    from .consent import ConsentStore
    from .identity import KeyRing, MockFayda
    from .service import FinlineService
    as_of = date(2026, 11, 1)
    db = db or tempfile.mktemp(suffix=".db", prefix="finline-bench-")
    keyring = KeyRing("bench-secret")
    store = ConsentStore(db, chain_key=keyring.audit_key())
    identity = MockFayda()
    service = FinlineService(store, identity, keyring)
    service.MAX_CHECKS_PER_LENDER_PER_HOUR = 10 ** 9
    people = make_people(checks, as_of, seed=5)
    fins = [f"{fin_prefix}{i:0{12 - len(fin_prefix)}d}" for i in range(checks)]   # always 12 digits
    service.register_lender(InMemoryLender("lender-a", "A", {f: list(p.loans) for f, p in zip(fins, people)}))
    service.register_lender(InMemoryLender("lender-b", "B"))

    def one(fin: str) -> float:
        c = service.request_consent(fin, "lender-b", "Loan application", 7)
        service.confirm_consent(c.id, fin, identity.peek_code(c.txn_id))
        t0 = time.perf_counter()
        service.check(fin, "lender-b", c.id, as_of=as_of)
        return time.perf_counter() - t0

    started, t0 = time.time(), time.perf_counter()
    with ThreadPoolExecutor(workers) as pool:
        latencies = sorted(pool.map(one, fins))
    secs, ended = time.perf_counter() - t0, time.time()
    q = lambda p: round(1000 * latencies[min(len(latencies) - 1, int(p * len(latencies)))], 1)
    return {"database": store.db.kind, "checks": checks, "workers": workers, "seconds": round(secs, 2),
            "full_checks_per_second": round(checks / secs, 1),
            "check_ms": {"median": round(1000 * statistics.median(latencies), 1), "p95": q(0.95), "p99": q(0.99)},
            "audit_intact": store.verify_audit_chain() if verify else None, "started": started, "ended": ended,
            "latencies": latencies if not verify else None}


def _one_server(job: tuple) -> dict:
    db, index, checks, workers = job
    return service_run(db, checks, workers, fin_prefix=f"{40 + index:02d}", verify=False)


def servers_run(db: str | None = None, servers: int = 4, checks: int = 500, workers: int = 8) -> dict:
    """Several server processes sharing one database, as app servers behind a load balancer would. Each process
    builds its own service and makes `checks` full checks for its own made-up people; afterwards the whole
    audit trail is checked, to show that writers in separate processes never fork the chain.
    db="embedded" starts a throwaway PostgreSQL (needs `pip install pgserver`)."""
    import multiprocessing as mp
    from .consent import ConsentStore
    from .identity import KeyRing
    server = None
    if db == "embedded":
        import pgserver
        server = pgserver.get_server(tempfile.mkdtemp(prefix="finline-bench-pg-"), cleanup_mode="delete")
        db = server.get_uri()
    db = db or tempfile.mktemp(suffix=".db", prefix="finline-bench-")
    ConsentStore(db, chain_key=KeyRing("bench-secret").audit_key())     # tables made once, before the servers start
    with mp.get_context("spawn").Pool(servers) as pool:
        parts = pool.map(_one_server, [(db, i, checks, workers) for i in range(servers)])
    secs = max(p["ended"] for p in parts) - min(p["started"] for p in parts)
    latencies = sorted(x for p in parts for x in p["latencies"])
    q = lambda f: round(1000 * latencies[min(len(latencies) - 1, int(f * len(latencies)))], 1)
    store = ConsentStore(db, chain_key=KeyRing("bench-secret").audit_key())
    out = {"database": store.db.kind, "servers": servers, "checks": servers * checks, "workers_per_server": workers,
           "seconds": round(secs, 2), "full_checks_per_second": round(servers * checks / secs, 1),
           "per_server": [p["full_checks_per_second"] for p in parts],
           "check_ms": {"median": round(1000 * statistics.median(latencies), 1), "p95": q(0.95), "p99": q(0.99)},
           "audit_entries": store.db.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"],
           "audit_intact": store.verify_audit_chain()}
    if server is not None:
        server.cleanup()
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--scale" in args:
        n = int(args[args.index("--people") + 1]) if "--people" in args else 50_000
        print(json.dumps(scale_run(n), indent=1))
        sys.exit(0)
    if "--servers" in args:
        opt = lambda name, default: args[args.index(name) + 1] if name in args else default
        r = servers_run(opt("--db", None), int(opt("--servers", 4)), int(opt("--checks", 500)), int(opt("--workers", 8)))
        print(json.dumps(r, indent=1))
        sys.exit(0)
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
