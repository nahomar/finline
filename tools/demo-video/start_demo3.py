"""A fresh private demo for the 0.23 recording: the server on :8031 (made-up people and lenders), the relay on :8040,
and the state the storyboard needs. Writes totp.txt (the made-up manager's two-step secret) next to this file.

    python3 tools/demo-video/start_demo3.py
"""
import json, os, secrets, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
B = "http://127.0.0.1:8031"


def call(method, path, body=None, headers=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"status": e.code, **json.loads(e.read() or b"{}")}


def totp(secret_b32, at=None):
    import base64, hashlib, hmac, struct
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8), casefold=True)
    c = int((time.time() if at is None else at) // 30)
    mac = hmac.new(key, struct.pack(">Q", c), hashlib.sha1).digest(); o = mac[-1] & 15
    return str((struct.unpack(">I", mac[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** 6).zfill(6)


def start(secret):
    subprocess.run(["pkill", "-f", "uvicorn finline.api:app --host 127.0.0.1 --port 8031"])
    time.sleep(1)
    env = {**os.environ, "FINLINE_DEMO": "1", "FINLINE_SECRET": secret,
           "FINLINE_LENDERS": str(HERE / "lenders" / "lenders.json"), "FINLINE_LENDER_KEYS": "demo-key-c:mfi-c,demo-key-d:sacco-d"}
    for k in ("FINLINE_DB",):
        env.pop(k, None)
    subprocess.Popen([str(ROOT / ".venv/bin/uvicorn"), "finline.api:app", "--host", "127.0.0.1", "--port", "8031"], cwd=ROOT, env=env,
                     stdout=open(HERE / "server.log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(80):
        try:
            urllib.request.urlopen(B + "/health", timeout=1); return
        except Exception:
            time.sleep(0.25)
    sys.exit("server did not start")


# Dawit must land in the pilot's FINline group (a keyed hash of the secret): try secrets until he does.
for attempt in range(12):
    start("made-up-demo-secret-" + secrets.token_hex(8))
    if call("POST", "/v1/pilot/applications", {"fin": "100000000002", "has_bureau_record": False}, {"X-Lender-Key": "demo-key-b"})["arm"] == "finline":
        break
else:
    sys.exit("could not place Dawit in the FINline group")
OPS = {"X-Lender-Key": "demo-key-ops", "X-Staff-Id": "ops-demo"}
call("PUT", "/v1/admin/pilot/settings", {"sprint": 1, "max_people_per_lender": 200}, OPS)
call("PUT", "/v1/lender/cutoffs", {"approve_from": 70, "review_from": 55}, {"X-Lender-Key": "demo-key-b"})

# one earlier look: Digital Lender A, a top-up loan, approved
r = call("POST", "/v1/consents", {"fin": "100000000002", "purpose": "Top-up loan"}, {"X-Lender-Key": "demo-key-a"})
call("POST", f"/v1/consents/{r['consent_id']}/confirm", {"fin": "100000000002", "code": r["demo_code"]})
call("POST", "/v1/checks", {"fin": "100000000002", "consent_id": r["consent_id"]}, {"X-Lender-Key": "demo-key-a"})
call("POST", f"/v1/consents/{r['consent_id']}/decision", {"approved": True}, {"X-Lender-Key": "demo-key-a"})

# Microfinance C's console account
call("POST", "/v1/console/team", {"username": "officer@mfic", "name": "Tigist (made-up loan officer)", "role": "manager",
                                  "password": "demo-mfic-pass"}, {"X-Lender-Key": "demo-key-c"})

# Bank B's manager turns on two-step sign-in (the recording signs in with a code)
tok = call("POST", "/v1/console/login", {"username": "manager@bankb", "password": "demo-manager-pass"})["token"]
st = call("POST", "/v1/console/two-step/start", headers={"Authorization": "Bearer " + tok})
call("POST", "/v1/console/two-step/confirm", {"code": totp(st["secret"])}, {"Authorization": "Bearer " + tok})
(HERE / "totp.txt").write_text(st["secret"])

# a few made-up Week 3 sessions, and earlier checks so the operator pages have numbers
for i, (ch, ok) in enumerate((("menu", True), ("app", True), ("menu", True), ("app", False), ("menu", True)), 1):
    call("POST", "/v1/admin/study", {"participant": f"P{i:02d}", "role": "applicant", "channel": ch, "language": "am",
                                     "tasks": {"approve_request": "unaided" if ok else "helped", "read_record": "unaided", "lock_record": "unaided"},
                                     "seconds": 180 + 25 * i, "can_explain": ok}, OPS)
call("POST", "/v1/admin/study", {"participant": "O1", "role": "officer", "channel": "console", "tasks": {"run_check": "unaided", "decide": "unaided"}}, OPS)
for item in call("GET", "/v1/admin/pilot/items?list=requirements", headers=OPS)[:5]:
    call("POST", f"/v1/admin/pilot/items/{item['id']}", {"status": "confirmed", "sign_by": "FaydaVerse (made up)"}, OPS)

subprocess.run(["pkill", "-f", "proxy.py"])   # any earlier relay, wherever it was started from
subprocess.run("lsof -tiTCP:8040 -sTCP:LISTEN | xargs kill 2>/dev/null", shell=True)
time.sleep(0.8)
subprocess.Popen([sys.executable, str(HERE / "proxy.py")], stdout=open(HERE / "proxy.log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
for _ in range(40):
    try:
        urllib.request.urlopen("http://127.0.0.1:8040/health", timeout=1); break
    except Exception:
        time.sleep(0.25)
print("demo ready; Dawit is in the FINline group; two-step on for manager@bankb")
