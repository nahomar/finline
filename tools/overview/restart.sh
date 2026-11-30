#!/bin/bash
# Fresh private demo server on port 8031 (in-memory, made-up data), then the seed for the screenshots.
P="${FINLINE_MEDIA_DIR:-/tmp/finline-media}"
pkill -f "uvicorn finline.api:app --host 127.0.0.1 --port 8031" ; sleep 1
cd /Users/nahom/ethioshare/finline && (nohup .venv/bin/uvicorn finline.api:app --host 127.0.0.1 --port 8031 > $P/pdf/server.log 2>&1 &)
for i in $(seq 1 40); do curl -s http://127.0.0.1:8031/health >/dev/null && break; sleep 0.5; done
B=http://127.0.0.1:8031
BASE=$B bash $P/shots/app/seed.sh
curl -s -X POST $B/v1/consents -H 'X-Lender-Key: demo-key-a' -H 'Content-Type: application/json' \
  -d '{"fin":"100000000001","purpose":"Repeat loans at Digital Lender A","kind":"repeat","days":180}' | head -c 80; echo
# a made-up console account for Digital Lender A, the lender that holds the demo loans (so its Disputes page has one)
curl -s -X POST $B/v1/console/team -H 'X-Lender-Key: demo-key-a' -H 'Content-Type: application/json' \
  -d '{"username":"officer@lendera","name":"Meron (made-up credit officer)","role":"manager","password":"demo-lendera-pass"}'; echo
