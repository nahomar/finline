# Building with FINline: the developer guide

FINline is an open way for lenders in Ethiopia to share repayment records, with the person's consent through Fayda.
Any bank, microfinance institution, SACCO, digital lender, core-banking vendor or credit-scoring company can build to
it. This guide covers the parts a developer needs. Every endpoint, with its request and answer shapes, is listed by
the service itself at `/docs` (and as OpenAPI at `/openapi.json`).

FINline is a prototype on made-up data. The Fayda check is a stand-in until FaydaVerse gives test credentials. The
prices are proposals. Nothing here has been used with a real person.

## 1. Two places to call

| | Base address | Who is in it | Keys |
| --- | --- | --- | --- |
| The test area | `<service>/test` | The five made-up people, `100000000001` to `100000000005`, and made-up lenders. Any other Fayda number is refused | The test key you get at the documents step of onboarding |
| The service | `<service>` | Real people, once a pilot starts | The manager key you collect once after FINline switches you on |

In the test area the person's one-time code comes back in the answer (`demo_code`), so a whole flow can run in a
script. Build and test there first. The test area keeps its own data, in memory, apart from the service.

## 2. Keys and roles

- **A lender's system** sends `X-Lender-Key: <key>` on every call.
- **A person at the lender** signs in to the console (`POST /v1/console/login`) and sends `Authorization: Bearer <token>`.
- **Roles**: an officer asks for consent, runs checks and decides. A manager also adds staff, sees billing and sets
  limit rules. A collected member key is a manager key; with it, add your staff's console accounts
  (`POST /v1/console/team`, body `{"username", "name", "role": "officer"|"manager", "password"}`, password 10 or more characters).
- **Lost or leaked key**: ask FINline. Staff switch every key of yours off and leave a new one to collect once.

## 3. Joining: an institution connects itself

| Step | Call | What happens |
| --- | --- | --- |
| 1 | `POST /v1/partners` `{"name", "kind"}` | Kinds: `bank`, `microfinance`, `sacco`, `digital_lender`, `leasing`, `other`. The answer's `partner_id` is your only pass: keep it private |
| 2 | `POST /v1/partners/{id}/documents` `{"documents": {"licence" or "registration", "data_protection_contact", "technical_contact"}}` | Gives your test key at once |
| 3a | `POST /v1/partners/{id}/conformance` `{"file_text", "profile"?}` | A sample of your loan file, in your system's own layout. Checked at once; nothing is kept |
| 3b | `POST /v1/partners/{id}/live-check` `{"url", "api_key"}` | FINline asks your connection about the five test people and checks every answer. `api_key` is the key FINline will send you; it is kept sealed. After a file passes, this is where you give your connector's address |
| 4 | (FINline staff) | A person checks your licence or registration with its issuer and switches you on, or sends you back with a reason |
| 5 | `POST /v1/partners/{id}/key` | Your manager key, shown once |

`GET /v1/partners/{id}` shows where you are and the next step. `POST /v1/partners/{id}/questions` `{"question"}`
answers common questions at once and sends the rest to staff.

## 4. Asking: one check, start to finish

```
POST /v1/consents              {"fin", "purpose", "history_months"?, "max_checks"?, "identity_fields"?, "regular_payments"?}
        -> {"consent_id", "status": "pending", ...}        the person gets the request on their phone
(the person agrees, on the phone menu or in their app, with a Fayda code; your system cannot send the code)
GET  /v1/consents/{id}/record  -> {"status": "pending"|"active"|"withdrawn"|"expired", "record", "signed", ...}
POST /v1/checks                {"fin", "consent_id", "amount_requested", "term_months"?, "affordable_monthly_instalment"?}
        -> {"usable", "score", "band", "reasons", "loans_open_elsewhere", "signals", "default_rate",
            "suggested_limit", "lenders_asked", "lenders_answered", ...}
POST /v1/consents/{id}/decision {"approved", "bureau": "no_record"|"has_record"|"not_checked"}
        -> if refused: the notice to send the person, in their language
```

- `history_months` is 6 to 60 (36 if not given). One application consent allows at most three checks and lasts at
  most 30 days.
- `identity_fields` asks Fayda to fill your form: `name`, `birthdate`, `gender`, `address`, `phone_number`. Collect them
  once with `GET /v1/consents/{id}/identity`.
- `amount_requested` sets the check's price and one warning. Leave it out and the check costs the most.
- `signals` are warnings for a person to look at, such as loan stacking. They never change the score.
- `bureau` says only whether your own check at the National Bank's Credit Reference System found a record. Every
  loan still needs that check (CRB/02/2019 Art. 8.1). FINline adds to it and never replaces it.
- Everything is advice. Your staff and your rules decide.

Other kinds of consent: `"kind": "repeat"` lets a lender the person already borrows from look before each new
loan, up to 6 months, at most 4 looks in 30 days. `"kind": "alerts"` is switched off for real people until a
lawyer confirms the wording.

## 5. Answering: a lender that asks must also answer

Two ways. Either way, your records stay with you and FINline keeps no copy.

**A live link.** FINline calls `POST {your address}/records` with `Authorization: Bearer <the key you gave>` and
`{"fin": "100000000001"}`. Answer within 5 seconds with `{"loans": [...]}`, one object per loan:

```json
{"loan_id": "X1", "principal": 3000, "opened": "2026-05-01", "status": "normal", "role": "borrower",
 "balance": null, "limit": null, "group_id": null,
 "instalments": [{"due": "2026-05-31", "amount": 1500, "paid": "2026-05-30"},
                 {"due": "2026-06-30", "amount": 1500, "paid": null}]}
```

`status` is `normal`, `restructured`, `settled`, `written_off` or `in_collection`. `role` is `borrower` or
`guarantor`. FINline labels every loan with your lender id, whatever the answer says. Answer only from your own loan
records, never with data from the National Bank's Credit Reference System (CRB/02/2019 Art. 7.12).

Send your customer list so FINline asks you only about your own customers:
`POST /v1/lender/directory {"fins": [...], "remove": [...]}`. FINline keeps only keyed fingerprints of the numbers.

**A daily file.** Run the FINline connector in your building beside the file (`python -m finline.connector_server`,
see the README, "A lender's daily file"). It answers the same `/records` call and sends the customer list for you.
Any layout your system makes can be read through a profile; the console's "Check a file" page makes one.

## 6. After a check

| Call | What for |
| --- | --- |
| `GET /v1/lender/disputes`, `POST /v1/lender/disputes/{id}/answer {"outcome": "corrected"\|"upheld", "answer"}` | A person says an entry you hold is wrong. Answer within 5 working days; the entry is left out of every score until you do |
| `GET /v1/lender/corrections`, `POST /v1/lender/corrections/{id}/seen` | Another lender corrected a record that was part of one of your checks in the year before. Correct any copy you keep (Data Protection Proclamation 1321/2024 Art. 27) |
| `GET /v1/cases/queue/lender`, `POST /v1/cases/{id} {"channel": "app", "note", "outcome"?}` | A refused person asked for a review, or complained about you. Answer in writing within 10 working days |
| `GET /v1/lender/billing/{YYYY-MM}` | Your monthly statement: checks made and fees, questions answered in time, what you earned |
| `GET` and `PUT /v1/lender/limits {"starter", "weak", "fair", "strong"}` | The numbers behind your suggested first limits |
| `GET /v1/lender/inclusion` | Of your decisions, how many were for people with no bureau record |

### The pilot, cut-offs and testing on past loans

| Call | What for |
| --- | --- |
| `POST /v1/pilot/applications {"fin", "has_bureau_record"}` | Place an applicant in the FINline or control group (a keyed hash, not a choice) |
| `GET /v1/pilot/applications`, `PATCH /v1/pilot/applications/{id}` | Your own pilot applicants; record a control group's decision and every first instalment. FINline-group steps are recorded by themselves |
| `PUT /v1/lender/cutoffs {"approve_from", "review_from"}` | Your own cut-offs; each check then says `your_policy.suggests`. Advice only |
| `POST /v1/lender/past-loans-test {"file_text", "groups_text"?, "bad_days"?, "calibrate"?}` | Test the score on your own past loans (managers). Nothing is kept |
| `GET /v1/lender/invoices` | Your invoices and payouts |
| `GET /v1/lender/weekly`, `GET /v1/lender/decision-times` | Your weekly numbers, and time from request to decision |

### Payment providers (utilities, Equb platforms, schools, landlords)

A provider joins like a lender, with kind `payment_provider`, and connects by a live link only. FINline calls
`POST {your address}/payments` with `Authorization: Bearer <key>` and `{"fin"}`, and expects
`{"accounts": [{"kind": "electricity"|"water"|"rent"|"equb"|"sacco_savings"|"school_fees"|"telecom"|"insurance",
"account_ref", "payments": [{"due", "amount", "paid"}]}]}`. You are asked only when a person's consent names regular
payments. A provider never asks.

### Monitoring

`GET /metrics` (Prometheus text) with `X-Metrics-Key` or a bearer token: counts only. See `deploy/monitoring/METRICS.md`.

### Webhooks: FINline tells your system

`PUT /v1/lender/webhooks {"url", "events"?}` (managers) registers your HTTPS address and returns a signing secret,
shown once. FINline then POSTs JSON the moment something happens:

| Type | When |
| --- | --- |
| `consent.agreed` | The applicant agreed with their Fayda code: run the check |
| `consent.withdrawn` | The person withdrew or refused |
| `check.completed` | A check ran (score and band only) |
| `dispute.opened` | A person disputes a loan you hold: answer within 5 working days |
| `record.corrected` | Another lender corrected a record you used in the past year |
| `case.opened` | A review request or complaint about you |
| `ping` | `POST /v1/lender/webhooks/test` |

Body: `{"id": "evt_…", "type", "created_at", "lender_id", "data": {…}}`. Never a Fayda number, a name or a loan
history. Header `FINline-Signature: t=<unix time>,v1=<hex>`: v1 is HMAC-SHA256 with your secret over `"<t>.<raw body>"`.
Compare in constant time and reject a `t` more than 5 minutes old. Answer 2xx. A failed delivery is tried again after
1 minute, 5 minutes, 30 minutes, 2 hours and 12 hours. The same `id` can arrive twice: treat it once.

```python
import hashlib, hmac, time
def valid(secret, body: bytes, header: str) -> bool:
    parts = dict(p.split("=", 1) for p in header.split(","))
    mac = hmac.new(secret.encode(), f"{parts['t']}.".encode() + body, hashlib.sha256).hexdigest()
    return abs(time.time() - int(parts["t"])) < 300 and hmac.compare_digest(mac, parts["v1"])
```

### Platforms that serve several lenders

A company running lending software for several institutions gets one platform key from FINline staff. Each lender's
manager lets it in (`PUT /v1/lender/platforms/{platform_id} {"role": "officer"|"manager"}`; take it away with
`DELETE`). The platform then calls the ordinary API with its key and `X-On-Behalf-Of: <lender id>`: it acts as that
lender only, with that lender's consents, rules and bill, and every check it runs is recorded as run by the platform.
It cannot let in other platforms. `GET /v1/platform/me` lists the lenders that let it in;
`PUT /v1/platform/webhooks` gives one address for all their events, each naming its `lender_id`.

## 7. Prices (proposed, not agreed)

A check costs 0.5% of the loan being considered, at least 10 and at most 1,000 birr; 1,000 if no amount is given.
40% of each fee goes to the lenders whose records answered. A lender earns its share for a month only if at least
80% of the questions sent to it that month were answered in time, the rule India's account aggregator network uses
from 1 December 2026. `GET /v1/lender/billing/{month}` returns these terms with every statement.

## 8. Checking what FINline signs

- A consent record: `POST /v1/consent-records/verify` (also returns whether it is still in force). Format: `docs/CONSENT.md`.
- A person's signed copy of their record (SD-JWT VC): `POST /v1/credentials/verify`, or offline with the key at
  `/.well-known/jwt-vc-issuer`.

## 9. Errors

Errors come as `{"detail": {"code", "message"}}`. The message is plain English for a person to read.

| Status | Codes |
| --- | --- |
| 400 | `bad_step`, `bad_limits`, `bad_month`, `licence_not_checked`, `bad_outcome` |
| 401 | `bad_key`, `bad_code` |
| 403 | `no_consent`, `consent_inactive`, `not_a_member`, `locked`, `consent_used_up`, `pilot_full`, `role`, `test_people_only` |
| 404 | `no_partner`, `no_dispute`, `no_case`, `no_notice` |
| 409 | `already_decided` |
| 429 | `too_many`, `busy` |
| 503 | `identity_failed`, `menu_off` |

## 10. Try it

In the test area, with your test key:

```sh
K="X-Lender-Key: <your test key>"; T=http://127.0.0.1:8000/test
C=$(curl -s -H "$K" -H 'Content-Type: application/json' -d '{"fin":"100000000002","purpose":"Test loan"}' $T/v1/consents)
ID=$(echo "$C" | python3 -c 'import json,sys; print(json.load(sys.stdin)["consent_id"])')
CODE=$(echo "$C" | python3 -c 'import json,sys; print(json.load(sys.stdin)["demo_code"])')
curl -s -H 'Content-Type: application/json' -d "{\"fin\":\"100000000002\",\"code\":\"$CODE\"}" $T/v1/consents/$ID/confirm
curl -s -H "$K" -H 'Content-Type: application/json' -d "{\"fin\":\"100000000002\",\"consent_id\":\"$ID\",\"amount_requested\":5000}" $T/v1/checks
```

In the test area only, `POST /v1/consents/{id}/confirm` stands in for the person agreeing on their phone. In the
service it does not exist: only the person can approve.
