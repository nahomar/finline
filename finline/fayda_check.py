"""Check FINline's connection to Fayda's test area, step by step, for Week 1's shared list.

    python -m finline.fayda_check --fin <a test Fayda number> [--code 123456 | --ask-code | --no-verify] [--repeat 5]

It uses the same settings as the service (FINLINE_FAYDA_* for the one-time code; FINLINE_ESIGNET_* for Sign in with
Fayda, if set) and times each call: client sign-in and a code request, the code check, and eSignet's published
settings and signing keys. It prints a JSON report: each step's result, error code, and time, with the slowest and
median over repeats. It never prints a secret, and shows only the last four digits of the Fayda number.

Running it for real needs FaydaVerse's test credentials. The report is what Week 1 asks for: "the one-time code,
Fayda sign-in and the wallet, with their response times, errors and limits".
"""
from __future__ import annotations

import argparse
import json
import os
import time
from statistics import median


def _step(name: str, fn) -> dict:
    started = time.monotonic()
    try:
        value = fn()
        out = {"step": name, "ok": True}
        if isinstance(value, dict):
            out.update(value)
    except Exception as exc:   # every failure is reported, never raised: this is a diagnostic
        out = {"step": name, "ok": False, "error": getattr(exc, "code", type(exc).__name__),
               "message": getattr(exc, "message", str(exc))[:200]}
    out["ms"] = round((time.monotonic() - started) * 1000)
    return out


def run(fin: str, *, fayda=None, esignet=None, code: str | None = None, ask_code=None, verify: bool = True,
        repeat: int = 1) -> dict:
    """fayda: a FaydaPlatform; esignet: an ESignet. Either may be None (not configured)."""
    masked = "•••• •••• " + fin[-4:]
    steps: list[dict] = []
    if fayda is not None:
        for n in range(repeat):
            holder: dict = {}

            def request():
                holder["txn"] = fayda.request_otp(fin)
                return {"transaction": "received"}
            steps.append(_step(f"otp_request#{n + 1}", request))
            if verify and "txn" in holder:
                typed = code if code is not None else (ask_code() if ask_code else None)
                if typed:
                    steps.append(_step(f"otp_verify#{n + 1}", lambda: {"accepted": bool(fayda.verify_otp(fin, holder["txn"], typed))}))
    else:
        steps.append({"step": "otp", "ok": False, "error": "not_configured", "message": "Set the FINLINE_FAYDA_* settings."})
    if esignet is not None:
        steps.append(_step("esignet_settings", lambda: {"endpoints": sorted(k for k, v in esignet.metadata().items() if v)}))
        steps.append(_step("esignet_keys", lambda: {"keys": len(esignet._keyset(refresh=True).get("keys", []))}))
    else:
        steps.append({"step": "esignet", "ok": False, "error": "not_configured", "message": "Set the FINLINE_ESIGNET_* settings."})
    timed = {}
    for s in steps:
        if "ms" in s:
            timed.setdefault(s["step"].split("#")[0], []).append(s["ms"])
    return {"fin": masked, "steps": steps, "ok": all(s["ok"] for s in steps),
            "times_ms": {k: {"median": median(v), "slowest": max(v), "calls": len(v)} for k, v in timed.items()},
            "errors": sorted({s["error"] for s in steps if not s["ok"]})}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check the connection to Fayda's test area.")
    ap.add_argument("--fin", required=True, help="a test Fayda number FaydaVerse gave you")
    ap.add_argument("--code", help="the one-time code that arrived")
    ap.add_argument("--ask-code", action="store_true", help="ask for the code when it arrives")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--repeat", type=int, default=1)
    a = ap.parse_args(argv)
    from .esignet import ESignet, ESignetSettings
    from .fayda import FaydaPlatform, FaydaSettings
    fayda = FaydaPlatform(FaydaSettings.from_env(os.environ)) if os.environ.get("FINLINE_FAYDA_BASE_URL") else None
    es = ESignetSettings.from_env(os.environ)
    report = run(a.fin, fayda=fayda, esignet=ESignet(es) if es else None, code=a.code,
                 ask_code=(lambda: input("Code that arrived: ").strip()) if a.ask_code else None,
                 verify=not a.no_verify, repeat=max(1, a.repeat))
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
