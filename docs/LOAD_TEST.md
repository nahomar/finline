# Load test, 30 November 2026

What one FINline server can carry, so the hosting request asks for the right size.

## How it was run

- One server process (as in `deploy/compose.yml`), SQLite, on an Apple Silicon Mac with 12 cores.
- Each "check" is the full path: the lender asks for consent, the person agrees with the code, the check runs.
  That is three requests.
- Made-up people and the two demo lenders, answering inside the same process. A real lender's own system adds its
  own answer time on top.
- The hourly caps per person and per lender were raised for this test only (`tools/load/serve.py`), to stand
  in for many different people. In real use they stay on.

```
PYTHONPATH=tools/load FINLINE_DEMO=1 FINLINE_SECRET=made-up FINLINE_DB=/tmp/load.db uvicorn serve:app --port 8050
python tools/load/load.py http://127.0.0.1:8050 <users at once> <seconds>
```

## Results

| Users at once | Full checks a second | Median time | Slowest 5% | Errors |
| --- | --- | --- | --- | --- |
| 1 | 118 | 8 ms | 11 ms | 0 |
| 4 | 121 | 32 ms | 43 ms | 0 |
| 16 | 97 | 166 ms | 205 ms | 0 |

Storage: about 5 KB a check (consent, audit entries, check). A million checks is about 5 GB.

## What it means

- One process carries about 100 full checks a second, about 8 million a day. Ethiopia's lenders together
  would need far less than that for years. Speed is not what limits FINline. Lenders' own answer times
  and Fayda's are.
- Past about 4 users at once, waiting time grows, because one process does one thing at a time. If needed,
  run more processes in front of PostgreSQL.
- Not yet measured: PostgreSQL, real Fayda, real lender systems over the network. Repeat this test on the
  hosting partner's servers before the pilot.
