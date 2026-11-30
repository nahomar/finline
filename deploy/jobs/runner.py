"""Runs `python -m finline.jobs` every hour and records what happened, so the alarms can see it.

    python deploy/jobs/runner.py            # forever, every JOBS_EVERY_SECONDS (default 3600)
    python deploy/jobs/runner.py --once     # one run; exits with the jobs' own exit code

It uses the same settings as the service (finline.env). After each run it writes:

  $JOBS_STATE_DIR/jobs-last.json          the jobs' last report (counts, lender ids, consent ids; no Fayda numbers)
  $JOBS_STATE_DIR/audit-heads.jsonl       one line per run: the newest audit entry and its hash. Copy this file
                                          off the server every hour (docs/licence/GOVERNANCE.md 8.3, step 4).
  $METRICS_TEXTFILE_DIR/finline_jobs.prom metrics for node-exporter (deploy/monitoring/METRICS.md)

If AUDIT_HEAD_POST_URL is set, each head is also sent there (with AUDIT_HEAD_POST_TOKEN as a bearer token).
If FINLINE_VAULT_ADDR is set, it renews the service's Vault token, so a periodic token never runs out.

Exit codes of `python -m finline.jobs`: 0 all well; 1 the audit chain is broken (or the job crashed: read its
log); 2 it found demo settings. This runner never changes them: it reports them.
"""
from __future__ import annotations

import json
import math
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

EVERY = int(os.environ.get("JOBS_EVERY_SECONDS", "3600"))
STATE = Path(os.environ.get("JOBS_STATE_DIR", "/state"))
TEXTFILE = os.environ.get("METRICS_TEXTFILE_DIR", "")


def finline_home() -> str:
    """Where the finline package is: /app in the image, the repository root when run from a checkout."""
    if os.environ.get("FINLINE_HOME"):
        return os.environ["FINLINE_HOME"]
    if Path("/app/finline").is_dir():
        return "/app"
    return str(Path(__file__).resolve().parents[2])


def now() -> datetime:
    return datetime.now(timezone.utc)


def run_jobs() -> tuple[int, dict | None, float]:
    started = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, "-m", "finline.jobs"], cwd=finline_home(), capture_output=True,
                              text=True, timeout=max(300, EVERY - 60))
        code, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        code, out, err = 124, exc.stdout or "", f"finline.jobs did not finish within {exc.timeout} seconds\n"
        out = out.decode() if isinstance(out, bytes) else out
    sys.stdout.write(out)
    sys.stderr.write(err)
    sys.stdout.flush()
    try:
        report = json.loads(out)
    except ValueError:
        report = None
    return code, report if isinstance(report, dict) else None, time.monotonic() - started


def append_head(report: dict) -> dict | None:
    head = report.get("audit_head")
    if not isinstance(head, dict):
        return None
    line = {"recorded_at": now().isoformat(timespec="seconds"), "entry": head.get("entry"), "at": head.get("at"),
            "hash": head.get("hash"), "audit_intact": report.get("audit_intact")}
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / "audit-heads.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return line


def post_head(line: dict) -> bool | None:
    url = os.environ.get("AUDIT_HEAD_POST_URL")
    if not url:
        return None
    import httpx
    headers = {}
    if os.environ.get("AUDIT_HEAD_POST_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['AUDIT_HEAD_POST_TOKEN']}"
    try:
        resp = httpx.post(url, json=line, headers=headers, timeout=10)
        resp.raise_for_status()
        return True
    except Exception as exc:   # the alarm on the metric tells a person; the next run tries again
        print(f"runner: could not send the audit head: {type(exc).__name__}", file=sys.stderr)
        return False


def vault_token_ttl() -> tuple[bool, float | None] | None:
    """Renew the service's Vault token. Returns (worked, seconds left; inf if it never expires), or None without Vault."""
    addr, token = os.environ.get("FINLINE_VAULT_ADDR"), os.environ.get("FINLINE_VAULT_TOKEN")
    if not addr or not token:
        return None
    import httpx
    try:
        with httpx.Client(base_url=addr.rstrip("/"), headers={"X-Vault-Token": token}, timeout=10) as client:
            resp = client.post("/v1/auth/token/renew-self", json={})
            if resp.status_code == 200:
                return True, float(resp.json()["auth"]["lease_duration"])
            look = client.get("/v1/auth/token/lookup-self")   # not renewable (for example a root token)
            look.raise_for_status()
            data = look.json()["data"]
            ttl = float(data.get("ttl") or 0)
            return True, (math.inf if ttl == 0 and not data.get("expire_time") else ttl)
    except Exception as exc:
        print(f"runner: could not renew the Vault token: {type(exc).__name__}", file=sys.stderr)
        return False, None


def write_metrics(values: list[tuple[str, str, str, dict, float]]) -> None:
    """values: (name, type, help, labels, value). Written whole, then renamed, so node-exporter never reads half a file."""
    if not TEXTFILE:
        return
    lines, seen = [], set()
    for name, kind, text, labels, value in values:
        if name not in seen:
            lines += [f"# HELP {name} {text}", f"# TYPE {name} {kind}"]
            seen.add(name)
        tag = ",".join(f'{k}="{v}"' for k, v in sorted(labels.items()))
        shown = "+Inf" if value == math.inf else repr(float(value))
        lines.append(f"{name}{{{tag}}} {shown}" if tag else f"{name} {shown}")
    folder = Path(TEXTFILE)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / ".finline_jobs.prom.tmp"
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o644)
    os.replace(tmp, folder / "finline_jobs.prom")


class Memory:
    """What earlier runs found, kept while the runner lives, so one failure does not hide the last success."""
    last_success: float = 0.0
    last_full_check: float = 0.0
    last_full_check_ok: float | None = None
    last_head_sent: float = 0.0


def once(memory: Memory) -> int:
    code, report, took = run_jobs()
    stamp = time.time()
    m = [("finline_jobs_last_run_timestamp_seconds", "gauge", "When python -m finline.jobs last finished.", {}, stamp),
         ("finline_jobs_last_exit_code", "gauge", "Exit code of the last run: 0 all well, 1 audit chain broken or crash, 2 demo settings.", {}, code),
         ("finline_jobs_last_duration_seconds", "gauge", "How long the last run took.", {}, took)]
    if code == 0:
        memory.last_success = stamp
    m.append(("finline_jobs_last_success_timestamp_seconds", "gauge", "When a run last ended with exit code 0 (0 = not since the runner started).", {}, memory.last_success))
    if report is not None:
        STATE.mkdir(parents=True, exist_ok=True)
        (STATE / "jobs-last.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        memory.last_full_check, memory.last_full_check_ok = stamp, 1.0 if report.get("audit_intact") else 0.0
        head = append_head(report)
        if head is not None:
            m.append(("finline_audit_head_entry", "gauge", "Number of the newest audit entry.", {}, float(head.get("entry") or 0)))
            if post_head(head):
                memory.last_head_sent = stamp
        keys = report.get("rows_on_old_keys") or {}
        for kind in ("records", "audit"):
            if isinstance(keys.get(kind), (int, float)):
                m.append(("finline_jobs_rows_on_old_keys", "gauge", "Rows still under an older key version (remove a version only at records 0).", {"kind": kind}, keys[kind]))
    if memory.last_full_check_ok is not None:
        m += [("finline_audit_chain_full_check_ok", "gauge", "1 if the last full audit chain check passed, 0 if it found a change.", {}, memory.last_full_check_ok),
              ("finline_audit_chain_full_check_timestamp_seconds", "gauge", "When the full audit chain check last ran.", {}, memory.last_full_check)]
    if os.environ.get("AUDIT_HEAD_POST_URL"):
        m.append(("finline_audit_head_sent_timestamp_seconds", "gauge", "When an audit head was last accepted by the outside store (0 = not yet).", {}, memory.last_head_sent))
    vault = vault_token_ttl()
    if vault is not None:
        worked, ttl = vault
        m.append(("finline_vault_token_check_ok", "gauge", "1 if the service's Vault token could be renewed or read.", {}, 1.0 if worked else 0.0))
        if ttl is not None:
            m.append(("finline_vault_token_ttl_seconds", "gauge", "Seconds before the service's Vault token expires (+Inf: never).", {}, ttl))
    write_metrics(m)
    return code


def main(argv: list[str]) -> int:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    memory = Memory()
    if "--once" in argv:
        return once(memory)
    while True:
        started = time.monotonic()
        once(memory)
        time.sleep(max(60.0, EVERY - (time.monotonic() - started)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
