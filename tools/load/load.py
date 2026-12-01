"""Full checks against a FINline server: request consent, the person agrees, the check runs. Made-up Fayda numbers."""
import asyncio, random, statistics, sys, time
import httpx
B, SECS = sys.argv[1], float(sys.argv[3])
CONC = int(sys.argv[2])
KEYS = ["demo-key-a", "demo-key-b"]
FINS = ["1000000000%02d" % i for i in range(1, 9)]
lat, codes = [], {}
async def one(c):
    h = {"X-Lender-Key": random.choice(KEYS)}; fin = random.choice(FINS)
    t = time.perf_counter()
    r = await c.post("/v1/consents", headers=h, json={"fin": fin, "purpose": "Load test"})
    if r.status_code != 200: codes[r.status_code] = codes.get(r.status_code, 0) + 1; return
    j = r.json()
    r = await c.post(f"/v1/consents/{j['consent_id']}/confirm", json={"fin": fin, "code": j["demo_code"]})
    if r.status_code != 200: codes[r.status_code] = codes.get(r.status_code, 0) + 1; return
    r = await c.post("/v1/checks", headers=h, json={"fin": fin, "consent_id": j["consent_id"], "amount_requested": 3000})
    codes[r.status_code] = codes.get(r.status_code, 0) + 1
    if r.status_code == 200: lat.append(time.perf_counter() - t)
async def worker(c, end):
    while time.perf_counter() < end: await one(c)
async def main():
    async with httpx.AsyncClient(base_url=B, timeout=30, limits=httpx.Limits(max_connections=CONC)) as c:
        end = time.perf_counter() + SECS
        await asyncio.gather(*(worker(c, end) for _ in range(CONC)))
    q = sorted(lat)
    print(f"conc={CONC:3d} checks/s={len(q)/SECS:6.1f} median={1000*statistics.median(q):6.0f}ms p95={1000*q[int(.95*len(q))-1]:6.0f}ms codes={codes}")
asyncio.run(main())
