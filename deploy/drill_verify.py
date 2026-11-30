"""Check a restored database: its audit chain is intact, and its newest entries match the heads the jobs runner
copied off the server (deploy/jobs/runner.py writes audit-heads.jsonl).

    python deploy/drill_verify.py <database address or SQLite file> [--heads audit-heads.jsonl]

Uses the service's own secret (FINLINE_SECRET, or FINLINE_AUDIT_KEY if set) to check the chain. Exit 0 if
everything checks; 1 if the chain is broken or no recorded head is found in the restored trail.
"""
from __future__ import annotations

import json
import os
import sys


def verify(db: str, heads_file: str | None = None, env=os.environ) -> tuple[bool, str]:
    from finline.consent import ConsentStore
    from finline.identity import KeyRing
    if env.get("FINLINE_AUDIT_KEY"):
        key = env["FINLINE_AUDIT_KEY"].encode()
    else:
        key = KeyRing(env["FINLINE_SECRET"]).audit_key()
    store = ConsentStore(db, chain_key=key)
    if not store.verify_audit_chain():
        return False, "The audit chain in the restored database is broken."
    entries = store.db.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"]
    if heads_file and os.path.exists(heads_file):
        heads = [json.loads(line) for line in open(heads_file, encoding="utf-8") if line.strip()]
        hashes = {r["hash"] for r in store.db.execute("SELECT hash FROM audit")}
        matched = [h for h in heads if h.get("hash") in hashes]
        if heads and not matched:
            return False, "None of the recorded audit heads is in the restored trail: it may have been rewritten."
        return True, f"Chain intact; {entries} entries; {len(matched)} of {len(heads)} recorded heads found."
    return True, f"Chain intact; {entries} entries; no recorded heads to compare."


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    heads = args[args.index("--heads") + 1] if "--heads" in args else os.environ.get("DRILL_AUDIT_HEADS")
    ok, text = verify(args[0], heads)
    print(text)
    sys.exit(0 if ok else 1)
