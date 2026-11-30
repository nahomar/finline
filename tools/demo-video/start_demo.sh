#!/bin/bash
# Fresh private demo server on :8031 (made-up people), a clean history for the recording, and the relay on :8040.
V="${FINLINE_MEDIA_DIR:-$(cd "$(dirname "$0")" && pwd)}"
pkill -f "uvicorn finline.api:app --host 127.0.0.1 --port 8031"; pkill -f "$V/proxy.py"; sleep 1
cd /Users/nahom/ethioshare/finline && (FINLINE_DEMO=1 FINLINE_LENDERS=$V/lenders/lenders.json FINLINE_LENDER_KEYS="demo-key-c:mfi-c,demo-key-d:sacco-d" nohup .venv/bin/uvicorn finline.api:app --host 127.0.0.1 --port 8031 > $V/server.log 2>&1 &)
for i in $(seq 1 40); do curl -s http://127.0.0.1:8031/health >/dev/null && break; sleep 0.5; done
B=http://127.0.0.1:8031; FIN=100000000002
j() { python3 -c "import sys,json;print(json.load(sys.stdin)$1)"; }
# one earlier look: Digital Lender A, a top-up loan, approved
r=$(curl -s -X POST $B/v1/consents -H "X-Lender-Key: demo-key-a" -H 'Content-Type: application/json' -d "{\"fin\":\"$FIN\",\"purpose\":\"Top-up loan\"}")
id=$(echo "$r" | j '["consent_id"]'); code=$(echo "$r" | j '["demo_code"]')
curl -s -X POST $B/ussd -H 'Content-Type: application/json' -d "{\"sessionId\":\"s\",\"phoneNumber\":\"+251900000000\",\"text\":\"1*$code\",\"fin\":\"$FIN\",\"language\":\"en\"}" >/dev/null
curl -s -X POST $B/v1/checks -H "X-Lender-Key: demo-key-a" -H 'Content-Type: application/json' -d "{\"fin\":\"$FIN\",\"consent_id\":\"$id\"}" >/dev/null
curl -s -X POST $B/v1/consents/$id/decision -H "X-Lender-Key: demo-key-a" -H 'Content-Type: application/json' -d '{"approved":true}' >/dev/null
# a console account at Microfinance C (a first loan, and answering a dispute)
curl -s -X POST $B/v1/console/team -H 'X-Lender-Key: demo-key-c' -H 'Content-Type: application/json' \
  -d '{"username":"officer@mfic","name":"Tigist (made-up loan officer)","role":"manager","password":"demo-mfic-pass"}' >/dev/null
(nohup python3 $V/proxy.py > $V/proxy.log 2>&1 &)
for i in $(seq 1 20); do curl -s -o /dev/null http://127.0.0.1:8040/health && break; sleep 0.3; done
echo "demo ready: $(curl -s http://127.0.0.1:8040/health | head -c 60)"
