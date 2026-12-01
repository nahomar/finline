# FINline

A person's repayment record, carried to the next lender with their consent, verified with Fayda.

Formerly Repayment Passport, then FaydaScore. FIN is the Fayda Identification Number on every ID card, and
"line" comes from "tradeline", the US word for one loan on a credit report.

## What a US lender would call it

In the United States this is a credit report from a consumer reporting agency (a credit bureau). The closest
kind is a specialty bureau for small digital loans, such as Experian's Clarity Services or Equifax's DataX.
FINline differs in one way: it keeps no database of loans, and asks the lenders each time, with the person's consent.

| US term | In FINline |
| --- | --- |
| Credit report, credit file | The person's record, put together for one check |
| Tradeline (one account on the report) | One loan, with its instalments and status |
| Furnisher (a lender that sends data) | A lender that answers. It can ask only if it also answers |
| Inquiry, hard pull | A check, made under one consent and shown to the person |
| Permissible purpose | The purpose named in the consent |
| Credit score (FICO) | The 0-100 score with its reasons |
| Adverse action notice | The refusal notice |
| Credit freeze, fraud alert | Lock, fraud alert |
| Dispute (FCRA, 30 days) | Dispute, answered within 5 working days, the National Bank's rule (CRB/02/2019 Art. 9.2) |

"Credit Passport" is a registered trademark of Nova Credit in the US, one more reason for the new name.

Built for the KAMA / FaydaVerse challenge "A verified ID becomes a credit record".

## What it does

1. A lender asks to see an applicant's repayment record.
2. The applicant approves with a Fayda check (a one-time code on any phone).
3. The service asks the lenders that hold the person's record.
4. It returns a score from 0 to 100 with up to three reasons, plus loans open elsewhere.
5. The lender's own staff decide. The score only advises.

## Run it

Live demo, made-up people only: https://finline-demo.onrender.com (Render free plan: the first visit after a quiet
spell takes about a minute, and demo data starts fresh).

```bash
pip install -r requirements.txt
uvicorn finline.api:app --reload
```

With no `FINLINE_SECRET` set it starts in demo mode. Open http://127.0.0.1:8000 for the demo, /app for the borrower app, /console for the lender console (made-up staff accounts are shown on its sign-in page), /lender for the lender screen, /me for a person's own record and /connect for a lender connecting itself. It starts with two made-up lenders and five
made-up applicants. Interactive API pages are at http://127.0.0.1:8000/docs.

```bash
python -m pytest -q          # 244 automated tests
python -m finline.backtest  # scoring check on made-up borrowers
python -m finline.train --help   # fit a scorecard on a lender's real past loans
python -m finline.bench     # speed: people scored per second
python -m finline.bench --service [--db postgresql://...]   # speed of a whole check, with the database
python -m finline.bench --scale   # every model at national size: cores needed for 1 billion transactions a day
python -m finline.bench --servers 4 --db embedded   # several server processes sharing one PostgreSQL
FINLINE_TEST_PG=embedded python -m pytest -q   # every test again on PostgreSQL (pip install pgserver)
python -m finline.study <folder> out.json   # the large real-data study
```

## One platform, three FaydaVerse challenges

The application answers one challenge, the credit record. The same code already carries the
measures for the other two, because the credit record needs them anyway:

| FaydaVerse challenge | What in this project serves it | Its measures come from |
| --- | --- | --- |
| 03 A verified ID becomes a credit record | Consent, connectors, score, signals, pilot tools | `GET /v1/pilot/metrics` |
| 02 Institutions connected in days | Self-serve path: documents, test key, automatic file check, live | `GET /v1/onboarding/metrics` |
| 01 Failed checks resolved at the counter | One case number across channels, routed to the right fix, five languages named | `GET /v1/cases/metrics` |

For 01 and 02 the working parts are the tracking, routing and checking. What they would fix
inside Fayda's own systems (fingerprint re-capture, the partner portal) is FaydaVerse's side.

## Tested on real loans

On 4,368 real customers of a Nigerian digital lender, repayment history alone separated
people who repaid their next loan about 9 times in 10 from people who repaid about 6 times
in 10. Details and limits are in `docs/MODEL_CARD.md`. It has not been tested on Ethiopian
loans yet; that needs a partner lender.

On a second, larger real file (263,491 applicants, 1.7 million earlier loans at other lenders,
27.3 million monthly repayment records) a model with 28 facts put an 18.3% default rate in its
riskiest tenth against 3.1% in its safest, and opening three or more loans in 90 days marked
people who defaulted 2.9 times as often as average.

## What is real and what is a stand-in

| Part | Status |
| --- | --- |
| Consent rules, audit trail, score, connectors, pilot measures, HTTP interface | Working and tested |
| Fayda check | **Stand-in** (`MockFayda`) by default. The real connection is written (`finline/fayda.py`, `FINLINE_IDENTITY=fayda`) to Fayda's published partner steps: client sign-in, a code sent to the person's phone, then the signed and encrypted check. **It is untested against the real service**, only against a fake Fayda in the tests. Six details to confirm in Fayda's test area are listed in the file |
| Fingerprint key | Held by the service by default. It can be held in HashiCorp Vault or OpenBao instead (`FINLINE_VAULT_*`), so a stolen copy of the service and database reveals no Fayda numbers. Do this before real people's data |
| Lender data | **Made up.** Real lenders connect live (`HttpLender`). A lender that can only make a daily file runs the FINline connector (`python -m finline.connector_server`) in its own building, so the file never leaves it |
| Alerts for existing lenders | Built. On in the demo; **off for real people** until a lawyer confirms the consent (`FINLINE_ALERT_CONSENTS=1` turns it on). The National Bank's directives set no limit on how long a consent lasts and allow "periodic portfolio reviews" of a lender's own borrowers (CRB/02/2019 Art. 7.14.2). A lender that already lends to a person can ask, at most once a day, whether they have fallen behind elsewhere |
| Text messages to phones | Not sent. In demo mode the code is shown on screen |
| Score models | Points table (shown) and a scorecard fitted on real Nigerian loans (challenger). Neither is checked on Ethiopian loans yet. Each band says how people in it repaid when tested, and where that was measured (`GET /v1/models/odds`) |
| Apps for people | Built. `GET /v1/me/summary` gives a signed-in person a short summary (no Fayda number, lender names, loan numbers or amounts) for an app such as EthioShare to show, and an assistant such as Tibeb to explain. EthioShare's side is a local draft (`ethioshare-ai/docs/finline.md`) |
| Refusal notice | Built. The lender records its decision and gets the notice text, in English and draft Amharic, to send by text message. The service does not hold phone numbers, so it cannot send it itself |
| Lender connecting itself | Built. A lender passes conformance with a sample file, or by giving its live HTTPS address: the service asks it about the five test people and checks every answer. Addresses inside a private network are refused. Since 0.22 a person at FINline checks the licence with its issuer and switches it on with one click (`/operator`); the lender collects its own key once, and members are known to every server. Its test key works in the test area (`/test`, made-up people only). Developer guide: `docs/API.md` |
| Works for every institution | Built (after 0.20). Banks, microfinance institutions, SACCOs, digital lenders and leasing companies connect, each asked for the right paper: a licence from the National Bank of Ethiopia, or for a SACCO its registration from the cooperative authority (federal or regional). Their loan file can come as their own system makes it (`finline/importer.py`): core banking exports (column names of Temenos T24, Oracle Flexcube, Infosys Finacle) or Excel sheets, English or Amharic headers, Gregorian or Ethiopian dates, amounts like "Br 3,000.00", commas, semicolons or tabs. The check shows how each column was read and gives a profile the lender saves for its connector; staff can check a file in the console ("Check a file"). One row per instalment only. The column names come from the systems' published field names and common spreadsheet wording, not yet from a real lender's file |
| Second silent challenger | Built, off by default. A 28-fact gradient-boosted model (`finline/boosted.py`) runs beside the others and is compared, never shown. Needs scikit-learn and a model file you trained, checked by its SHA-256 |
| Learning approvals | Built, off by default. A lender that agrees in writing can let up to 10% of weak-band applicants in the FINline group be marked "approve anyway for learning". The score is never changed |
| Basic-phone menu | Working against the gateway request shape. It answers only a gateway that sends the key in `FINLINE_USSD_KEY`. Not yet connected to a telecom operator |
| Languages | Done the way telebirr, Singapore (Singpass) and India (Bhashini) do it (`docs/LANGUAGES.md`): a person picks a language once from a menu in each language's own script, the choice is kept, and every screen and the refusal notice come from that language's templates. English is complete and Amharic is a draft. Afaan Oromoo, Tigrinya and Somali have machine drafts from an open model run on our own GPU job (`tools/translate/`), with a glossary first, automatic checks, a translation back into English and a meaning check: 95 of 157 texts in Afaan Oromoo, 85 in Tigrinya and 135 in Somali passed. Drafts show in the demo only. A native speaker approves each text through a checked spreadsheet (`python -m finline.i18n export om`, then `import`) before a real borrower sees it; until then, English. `GET /v1/languages` shows what is waiting |
| Consent record | Built (0.17): every consent as a signed JSON record (`finline-consent/1`, `docs/CONSENT.md`), checkable offline with FINline's public key, with a live status call. The history window and check limit it states are enforced. Modelled on India's consent artefact and ISO/IEC TS 27560; not certified against either |
| Forms filled from Fayda | Built (0.17), the way Singapore's Myinfo works. In the demo the details are made up. The real route asks Fayda's own sign-in page (eSignet) for exactly the details a consent names; it is written to eSignet's published claims and tested against a fake eSignet only |
| Wider data: regular payments | Built (0.18): utilities, Equb platforms, SACCOs, schools and landlords can answer as payment providers (`finline/payments.py`) under a consent that includes regular payments; the lender sees months covered and payments on time, late and unpaid, per kind, beside the score. Two made-up providers in the demo; no real provider connected and no HTTP provider connector yet |
| Several servers | Measured (0.18): several server processes sharing one PostgreSQL never fork the audit trail; 4 processes on one MacBook made about 450 full checks a second. All sign-in state, including Fayda's released details, is in the database. Beyond about 4 servers the one database-wide write lock is the limit (`docs/AT_SCALE.md`) |
| Borrower app | Built (0.19, `/app`): phone first, with Home (score and reasons), Requests (each request with what the lender would see and which Fayda details it asks for; agree with the code or decline), Activity, Loans and More (language, how to improve, signed copy, complaint). Every word comes from the translation tables (English, draft Amharic). Meant to live inside an app such as EthioShare or telebirr; not yet tested with borrowers |
| Lender console | Built (0.19, `/console`): staff sign-in with roles, a new check that waits for the applicant live, one decision screen (score, reasons, default rate, suggested limit, regular payments, the Fayda form, warnings, approve or decline with the notice), requests, disputes and team. The demo accounts are made up. No password reset, two-factor sign-in or single sign-on with a bank's own staff system yet |
| Dates | Shown to people in the Ethiopian calendar |
| Lender that was down | Remembered and retried by `python -m finline.jobs`, run on a timer |
| Sign-ins | Kept in the database, so a restart does not sign people out. The Fayda number is not stored with them |
| Database | SQLite (one file) or PostgreSQL (`FINLINE_DB=postgresql://...`). Every test passes on both, on GitHub too. Speed on a MacBook, made-up people, a whole check (consent, approval, check, audit entries): SQLite about 1,700 a second, PostgreSQL about 380 a second from one server process. A managed PostgreSQL with backups is still to be set up |
| Signed record for wallets | Built, to published standards (SD-JWT VC, OpenID4VCI). The person adds a signed copy of their record to a wallet by QR code and PIN, and shows only the facts they choose. Any lender can check it offline with FINline's public key. Not yet tried with FaydaPass or Inji |
| Sign in with Fayda | Built to NIDP's VeriFayda 2.0 guide (v1.8, Confluence version 23, 23 October 2026): PKCE, a signed client assertion with a fresh jti, the key as a base64 JWK, encrypted user information (JWE), names per language, and every published error shown to the person in plain words (English and draft Amharic). Wired to FaydaVerse's public test area with its published test client (`tools/fayda-test-area/run.sh`): the sign-in link and the test area's published settings ran end to end with a test person on 30 November 2026: Fayda's page, the code, the token exchange with FINline's signed assertion, and every check on Fayda's ID token passed. Three differences from the published guide were found and handled: the published test key's CRT value is wrong (worked out again), ID tokens are signed PS256 not RS256, and the token's issuer is `.../v1/esignet` while discovery says the bare host. **The last step fails on Fayda's side:** the test area signs the user-information answer with a key (id `A9nh…`) that is not in its published key set, so it cannot be verified; FINline refuses it, as the guide requires. Reported to FaydaVerse in the drafted email |
| Group loans and guarantors | Built. A loan can carry a group id, and a person can be a guarantor. A guaranteed loan never moves the guarantor's score; the lender is told if it is overdue |
| Cash-flow view | Built. A wallet or bank statement the applicant gives the lender becomes a separate view: steady or uneven income, money left over, an affordable instalment. Tested on made-up statements; no wallet sends statements directly yet |
| Cash-flow score | Built: a 0-100 score from a wallet or bank statement, for people with no loan history, separate from the repayment score. A points table now, and a logistic scorecard fitted on real outcomes when a wallet provider has them (`python -m finline.cashflow_score train`). Reads airtime top-ups too, the phone-use signal in the World Bank study the brief cites. Not yet checked on real data |
| Fraud rings | Built: an in-memory index of who shares phones and numbers answers in constant time, and a model fitted on lenders' own fraud reports adds a RING_RISK warning (`Network.train_ring_model`, `FINLINE_RING_MODEL`). Tested on made-up rings only |
| National scale | Measured on one MacBook core (`bench --scale`): 260,000 wallet transactions a second into people's running ledgers, 61,000 cash-flow scores and 62,000 repayment scores a second, 3 million ring lookups a second. A billion transactions a day at five times the average peak needs about a quarter of one core for the models |
| Default rate and suggested limit | Built. Every check carries a default rate with a range, from the lender's own past loans once it calibrates (`POST /v1/lender/calibration`), else from the model's Nigerian test. A suggested limit grows with repayment and is cut to what income can carry. Both are advice |

## Rules the code enforces

- No check without an active consent from that person for that lender.
- Only the person can approve a consent: on the phone menu, or on their own signed-in page. A lender's system
  cannot send the person's code, so "read me your code" fraud has no way in.
- A consent names one lender and one purpose and lasts at most 30 days. The person can withdraw it.
  One exception, chosen by the owner on 29 November 2026: a repeat-borrowing consent, only for a lender the
  person already borrows from, lets that lender look before each new loan for at most 6 months, at most 4 times
  in any 30 days. It never carries Fayda's form details. The person sees every look and can stop it at any time;
  locking the record stops it at once. One Fayda check covers it, so a person who borrows often approves once.
  A lawyer must confirm it meets the National Bank's consent rule (CRB/02/2019 Art. 7.1) before real use.
- Every consent is a signed, machine-readable record (`docs/CONSENT.md`). It states how far back the history goes
  (6 to 60 months, 36 unless the lender asks otherwise) and how many checks it allows (at most 3), and the
  service holds every check to it: loans finished before that window are left out, while a debt still owed always
  counts. A signed record never proves that a consent is still active; its status is asked for separately.
- Fayda fills in a lender's form only with the details the consent names and the person agreed to (name, date of
  birth, sex, address, phone number; never the photo, the fingerprints or the Fayda number). FINline keeps them
  sealed for at most a day, gives them to the lender once, and deletes them.
- An alert consent is separate, and off for real people until a lawyer confirms it. It is asked for on its own, says that
  refusing does not affect the loan, lasts at most 12 months, and can be withdrawn at any time. Only a lender that
  already lends to the person may ask for one. It answers at most once a day, with yes/no alerts only (more than
  30 days late, three new loans, a loan written off elsewhere): never a score and never a loan. The person sees
  every alert check. An alert consent can never be used for a check, nor an application consent for alerts.
  Alerts are for looking after the loan, never for unsolicited offers of credit (FCP/01/2020 Art. 5.3.8).
- A lender can ask only if it also answers.
- People at a lender sign in to the console with their own accounts (officer or manager), never a shared key.
  Passwords are kept only as scrypt hashes; five wrong tries lock an account for 15 minutes; a person who is switched
  off is signed out at once; a lender keeps at least one manager. Every check records which staff member ran it.
  The console never keeps a Fayda number: staff type it from the application each time.
- The Fayda number is never stored, only a keyed fingerprint of it.
- Loan details are fetched, scored and discarded. No copy of anyone's loan history is kept. In real use the
  service will not hold a lender's daily file: a lender with only a file runs the connector in its own building.
- A file check (onboarding, or "Check a file" in the console) keeps nothing and logs nothing, and shows Fayda
  numbers masked. A lender's file is read the way its saved profile says; a status word that could mean two things,
  such as "Settled", is never guessed: the lender says what it means.
- Every event goes into an audit trail that shows if an entry was changed or removed. Entries older than
  a set age (never less than 30 days) can be removed on purpose, but never the entries of a consent still in force or of an open dispute; the removal is itself logged and the rest of the trail still checks.
- A person can see their own score, see who has looked, and dispute an entry. The lender must answer a dispute within
  5 working days (CRB/02/2019 Art. 9.2); the entry is left out of every score meanwhile.
- A lender answers only from its own loan records, never with data it obtained from the National Bank's Credit
  Reference System (CRB/02/2019 Art. 7.12). The service adds to the bureau check every lender must make before a
  loan (Art. 8.1); it does not replace it.
- The score uses repayment facts only: no gender, ethnicity, religion, contacts or location.
- A loan the person guarantees is someone else's: it never changes their score. The lender is told if it is overdue.
- Regular payments that are not loans (bills, rent, Equb, savings, school fees) are fetched only when the consent
  includes them, only inside its history window, and are shown beside the score, never in it, until a model using
  them has been tested on real repayment outcomes. Payment providers answer; they never ask.
- The cash-flow view is separate from the score and never changes it. It reads only dates, amounts, balances and a
  few neutral kinds; descriptions and names are dropped on arrival, and the statement is not kept.
- A signed record holds no Fayda number. The person chooses which facts to show, can stop it working, and sees every
  lender that checks it. It expires after 30 days.
- A default rate and a suggested limit are advice, like the score. They never refuse anyone.
- Every phone-menu screen fits a basic phone in each language: about 80 characters once any Ge'ez letter is on it.
- A person can lock their record so that no lender can even ask. Unlocking needs a Fayda code and takes
  effect 24 hours later; locking again cancels it. For 7 days after a lock lifts, every check warns the lender.
- A person can set a fraud alert instead: lenders can still ask, but every check tells them to confirm it is really the person.
- A person can see every lender allowed to see their record, and withdraw each consent, on their page or on the phone menu.
- A refused person can ask for a person at the lender to review the decision. It becomes a case the lender must answer
  within 10 working days, in writing, like every complaint (FCP/01/2020 Art. 5.5.3).
- A person can complain about FINline or a lender from their own page, and gets a case number and an answer-by date.
- One application consent allows at most three checks.
- A new lender is switched on only after a person at FINline checks its licence or registration with the issuer.
  Its key is shown once, to the lender only. Switching a lender off stops its keys and its staff accounts at once.
- A person can download their whole credit report, free, at any time: every loan as each lender reports it, who
  looked, every consent, dispute and complaint, and their rights.
- When a lender corrects an entry after a dispute, every other lender that checked the person in the year before is
  told, so it can correct its own copy (Personal Data Protection Proclamation 1321/2024, Art. 27(2)).
- A decision records only whether the lender's own bureau check found a record: never the bureau's data.
- The test area knows only the five made-up people; any other Fayda number is refused.
- On a real server the test area is off unless `FINLINE_TEST_AREA=1`. When on, it never calls private addresses
  and cannot change the real server's settings (languages shown, holidays).
- When a record is too short for the main score, a model that scores from one payment answers, and the answer says so.
- Requests to one person, and sign-in codes for one person, are limited per hour. Lender keys are held only as hashes.
- A lender sees and changes only its own cases and pilot records.
- A lender answers only for itself: every loan it sends is labelled with its own id.
- A lender is asked about a person only if its customer list names them. A lender that has sent no list is
  never asked, so no lender learns the Fayda number of someone who is not its customer.
- A lender can excuse late payments in a crisis (forbearance) only on its own loans. A period for every
  lender changes everyone's score, so only the service's own staff can declare one.
- The phone menu answers only the telecom operator's gateway, which must send its key.
- A second model scores silently, so a change of model can be judged before it is made.
- Phone numbers and device identifiers are kept only as keyed fingerprints.
- Warnings never change a score and never refuse anyone. A person decides.
- A learning approval never changes a score. It is off unless a lender agrees, picks by a keyed hash so staff cannot choose, and is capped at 10%.
- A person refused after a check is told what lowered their score. The lender sends the notice; the person also sees it in their own record.
- A loan that was restructured, settled for less, written off or sent to collections is never shown as repaid in full.
- Outside the demo, a lender's manager must turn on two-step sign-in (an authenticator app) before using manager
  pages. A manager can reset a staff member's password to a one-time one; they choose their own at next sign-in.
- No record is looked at for anyone under 16, where Fayda gives the date of birth (Personal Data Protection
  Proclamation 1321/2024, Art. 2(15) and 11(3)-(4): no profiling of a minor).
- A person is told how long FINline keeps each thing, and can ask FINline to delete what it holds about them. What
  must stay (proof of consents, open disputes and complaints, a lock, pilot records) is named, with the reason
  (Art. 24, 25, 28). A lawyer must confirm these exceptions before real use.
- A dispute not answered by its date escalates to FINline's staff, and the person is told. A lender's fraud report
  lapses after two years (a proposal, docs/licence/).
- A text message goes to the person when a lender asks, through the telecom operator, addressed by Fayda number:
  FINline keeps no phone numbers, and only the message's kind and status. Later news goes to their in-app inbox.
- A payment provider (utility, Equb platform, school, landlord) answers only under a consent that names regular
  payments, and can never ask.
- A person asked during the pilot, in the FINline group, is told so on the request, and can still refuse.
- Week 3 study sessions are recorded by participant code, never by name.
- /metrics holds counts only, never a person or a Fayda number, and needs its own key.
- Pages and answers are sent compressed: the borrower app in Amharic is about 31 KB, under 2 seconds on slow 3G.
- A webhook carries no Fayda number, name or loan history, is signed with the receiver's own secret, and goes only to
  the lender it concerns and to platforms that lender let in. Its address must be public HTTPS.
- A platform acts for a lender only after that lender's manager lets it in, only as that lender, and every check it
  runs names it in the audit trail. FINline's staff cannot grant that access; the lender can take it away at once.

## Files

```
finline/models.py      the common record format (loans and instalments)
finline/identity.py    the Fayda stand-in, and fingerprint keys (held here or in a vault)
finline/fayda.py       the real Fayda connection, to Fayda's published steps (untested against the real service)
finline/consent.py     consents, audit trail, disputes
finline/connectors.py  how lenders answer: in memory, daily file, or live
finline/connector_server.py  the program a lender runs in its own building to answer from its daily file
finline/score.py       both score models and the reasons
finline/train.py       fit a scorecard on real past loans
finline/adapters/      turn a lender's export into the common format
finline/model_files/   fitted weights (no data)
finline/service.py     the rules that tie it together
finline/monitor.py     risk signals (stacking, many new loans) and drift measure
finline/network.py     device and phone links: shared phones, fraud rings, new SIM
finline/study.py       the large real-data study
finline/bench.py       speed test
finline/cases.py       one tracked case per problem, across phone menu, app, counter and call centre
finline/onboarding.py  an institution connects itself: documents, test key, file or live-connection check, live
finline/importer.py    reads a lender's file in its own layout (core banking exports, Excel sheets, Amharic headers,
                       Ethiopian dates) into the common rows, through a profile the lender saves
finline/boosted.py     the 28 facts from the record format, and the 28-fact model as a second silent challenger
finline/fairness.py    checks the score for unfair treatment of groups, on a consented research sample
finline/i18n.py        words shown to people, by language, and the Ethiopian calendar
finline/policy.py      forgetting after five years, forbearance periods, disputed entries left out
finline/billing.py     price per check (0.5% of the loan, 10 to 1,000 birr), and the share earned by lenders that answer (80% rule)
finline/pilot.py       random assignment and the four pilot measures
finline/synth.py       made-up borrowers for demos and tests
finline/backtest.py    does the score separate repayers from non-repayers?
finline/api.py         the HTTP interface
finline/config.py      settings for real use, and the lenders file
finline/db.py          one small storage interface, SQLite or PostgreSQL, safe for many threads
finline/jose.py        signed tokens and public keys (the JOSE standards), for wallets and Fayda sign-in
finline/credentials.py a signed copy of the record for the person's wallet (SD-JWT VC, OpenID4VCI)
finline/esignet.py     Sign in with Fayda, through Fayda's eSignet
finline/cashflow.py    the cash-flow view from a wallet or bank statement
finline/calibration.py default rates per score, fitted on a lender's own past loans
finline/limits.py      the suggested loan limit, with each lender's own numbers
finline/logit.py       logistic regression: fitted offline with numpy, scored in plain Python
finline/cashflow_score.py  the cash-flow score: a points table, and a scorecard fitted on outcomes
finline/deadlines.py   answer-by dates under the National Bank's rules, in working days around Ethiopian holidays
finline/sessions.py    sign-in sessions kept in the database, without the Fayda number
finline/jobs.py        upkeep to run on a timer: retries, purges, full audit check, dispute escalation
finline/onboarding.py  an institution connects itself; staff switch it on; members and their keys
finline/operations.py  running the pilot: shared lists, incidents, funnel, reports, statistics, sprints, Week 3 study
finline/holdout.py     test the score on a lender's own past loans, as of each loan's day
finline/fit_lenders.py fit the score on partner lenders' past loans, with an out-of-time test
finline/fayda_check.py check the connection to Fayda's test area, step by step, for Week 1
finline/invoices.py    monthly invoices and payouts from the billing statement
finline/notify.py      the text message when a lender asks, and each person's inbox
finline/retention.py   how long things are kept, deletion on request, and deletion by age
finline/staff.py       console accounts: passwords, two-step sign-in, resets
web/index.html          demo: one check from start to finish
web/lender.html         lender screen: pilot measures, models, disputes, onboarding, and a panel to work cases
web/me.html             a person's own record, in English or draft Amharic
web/operator.html       FINline's own staff: switch lenders on, live view, plan, incidents, study, billing, reports
deploy/                 hosting at two sites: compose, backups, restore drill, monitoring (see docs/RUNBOOK.md)
tools/                  the test-gated commit script, and the overview and demo-video scripts
tests/                  automated tests (conftest.py runs them on PostgreSQL too)
docs/sandbox/           draft application to the National Bank's regulatory sandbox (FS/01/2026)
docs/MODEL_CARD.md      how the models were checked, and their limits
docs/ROADMAP.md         what comes next, and the lessons from the United States
docs/ETHIOPIA.md        Ethiopia's pain points, and the product checked against the brief
docs/AT_SCALE.md        what would go wrong if this ran for the whole country, and what is and is not solved
docs/ABROAD.md          how the United States, Europe and Singapore handle this, and what was taken from them
docs/API.md             the developer guide
docs/RUNBOOK.md         running FINline at its sites
docs/PILOT_BUILD.md     the four weeks and the twelve-week pilot, item by item
docs/pilot/STUDY.md     Week 3's protocol
docs/licence/           what a private credit bureau licence would need
Dockerfile              run it as a container
```

## A lender's daily file

The file stays in the lender's building. The lender runs the connector there, which answers FINline one
person at a time over HTTPS and sends the customer list:

```
FINLINE_CONNECTOR_KEY=... python -m finline.connector_server --file loans.csv --lender-id mfi-c \
    --ssl-keyfile key.pem --ssl-certfile cert.pem --publish https://<finline address>
```

FINline then connects to it as a live lender. The file's columns:

One row per instalment. Dates are YYYY-MM-DD; `paid` is empty if not yet paid.
Optional columns: `balance` (still owed today), `limit` (credit limit), and `status`:
`normal`, `restructured`, `settled`, `written_off` or `in_collection`.

```
fin,loan_id,principal,opened,due,amount,paid
100000000001,X1,3000,2026-05-01,2026-05-31,1000,2026-05-30
100000000001,X1,3000,2026-05-01,2026-06-30,1000,
```

Any other layout works too, one row per instalment: the column names of the lender's own system, in English
or Amharic; dates like 20260531, 31/05/2026, 31-MAY-2026 or Ethiopian dates (21/09/2018 E.C., ግንቦት 21 2018 ዓ.ም);
amounts like "Br 3,000.00" or "ETB 3000"; commas, semicolons, tabs or pipes. FINline proposes a profile that
says how to read the file; the lender checks it, corrects any column or status word read wrongly, saves it, and
gives it to the connector. The file never leaves the building for this either:

```
python -m finline.importer suggest loans.csv > profile.json      # then read and correct profile.json
python -m finline.importer check loans.csv --profile profile.json
python -m finline.connector_server --file loans.csv --profile profile.json ...
```

A profile is small JSON, for example:

```
{"finline_profile": 1, "delimiter": ";", "header_line": 1, "calendar": "ethiopian", "date_order": "dmy",
 "decimal": ".", "columns": {"fin": "የፋይዳ ቁጥር", "loan_id": "የብድር ቁጥር", "principal": "የብድር መጠን",
 "opened": "የተሰጠበት ቀን", "due": "የሚከፈልበት ቀን", "amount": "የክፍያ መጠን", "paid": "የተከፈለበት ቀን", "status": "ሁኔታ"},
 "statuses": {"ንቁ": "normal", "Rescheduled": "restructured", "Settled": null}, "roles": {}}
```

`null` means FINline does not know the word: the file check names it, and the lender fills it in. Words about
lateness alone (In arrears, NPL) are read as normal, because FINline takes lateness from the payment dates.
A file with one row per loan and a days-past-due column is recognised, and the check asks for the repayment
schedule instead: FINline does not score from it.

## A live lender's customer list

A lender connected by live link sends the Fayda numbers of the people it holds loans for, with a manager's key.
It is asked about those people only. The numbers become fingerprints on arrival and are not kept.
Up to 50,000 numbers per call; send `remove` for people whose loans have gone.

```
POST /v1/lender/directory   {"fins": ["100000000001", ...], "remove": []}
```

A lender connected by daily file needs no list: its file already says who it holds.

## Before any real person's data touches this

1. Legal review: does issuing a score from shared records need National Bank approval?
2. Register with the Ethiopian Communications Authority under the data protection law.
3. Host in Ethiopia, behind a proxy that gives HTTPS and limits request size. Set the settings below.
   Move from the single-file database to a managed one with backups before real volume.
4. Switch to the real Fayda check (`FINLINE_IDENTITY=fayda`) after testing it in Fayda's test area.
5. Move the fingerprint key into a vault (`FINLINE_VAULT_ADDR`).
6. Give each lender its own key and a secure connection.
7. Check the score on real past loans with names removed.

## Settings for real use

Every setting is listed in `finline/config.py`. The main ones:

| Setting | What it does |
| --- | --- |
| `FINLINE_SECRET` | A long private value. Every fingerprint is made with it. Keep it in a vault |
| `FINLINE_CHALLENGER2`, `_SHA256` | The 28-fact model file and its checksum, as a second silent challenger |
| `FINLINE_EXPLORE_SHARE`, `FINLINE_EXPLORE_LENDERS` | Learning approvals: a share up to 0.10, for the lenders listed. Only with their written agreement |
| `FINLINE_IDENTITY` | `fayda` for the real Fayda check, with the `FINLINE_FAYDA_*` settings in `finline/fayda.py`. Default `mock` |
| `FINLINE_VAULT_ADDR`, `_TOKEN`, `_KEY`, `_KEY_VERSION` | Make fingerprints with a key held in Vault's Transit engine. It becomes the newest key version, and old data moves to it lazily |
| `FINLINE_SECRET_V2`, `_V3`, ... | A newer key version. Old data is still found, and moves to the newest version when the person is next seen. Remove an old version only when `python -m finline.jobs` reports `"records": 0` under `rows_on_old_keys` |
| `FINLINE_DB` | A SQLite file path, or a `postgresql://` address. Real use will not start without it |
| `FINLINE_HOLIDAYS` | This year's moving public holidays (Eids, Mawlid, Good Friday, Easter Monday), as 2027-03-30,... |
| `FINLINE_MAX_CHECKS_30_DAYS`, `FINLINE_MAX_PEOPLE_PER_LENDER` | A pilot's limits. Off unless set |
| `FINLINE_THIN_FILE` | `0` turns off the one-payment model for short records. On by default |
| `FINLINE_CASHFLOW_MODEL`, `FINLINE_RING_MODEL` | Model files fitted on real outcomes (cash-flow scorecard; ring model fitted on fraud reports). Without them, the points table and no ring model |
| `FINLINE_ALERT_CONSENTS` | `1` allows alert consents for real people, `0` turns them off in the demo. By default on in the demo, off in real use |
| `FINLINE_PUBLIC_URL` | Where this service is reached (https). Named as the issuer in every signed record |
| `FINLINE_ISSUER_KEY` | An Ed25519 private key (PEM file) that signs records. Without it a key is derived from the secret |
| `FINLINE_ESIGNET_URL`, `_CLIENT_ID`, `_PRIVATE_KEY`, `_REDIRECT_URI`, `_ID_CLAIM` | Sign in with Fayda. Details in `finline/esignet.py` |
| `FINLINE_DEMO` | `0` for real use. If not set, demo mode is on only when there is no secret |
| `FINLINE_TEST_AREA` | `1` to open the developer test area (`/test`, made-up people only) on a real server. Off by default |
| `FINLINE_HOSTED_DEMO` | `1` for a demo on a public server (`render.yaml`): made-up data only. Private addresses are refused, only the five made-up people are accepted, shared demo accounts and staff settings cannot be changed, and requests over 1 MB are refused |
| `FINLINE_LENDER_KEYS` | Who may call: `key1:lender-a,key2:lender-a:officer,key3:service:operator` |
| `FINLINE_LENDERS` | A JSON file of the lenders that answer, live (`http`) or by daily file (`file`) |
| `FINLINE_USSD_KEY` | The key the telecom operator's menu gateway sends. Without it the menu is off |
| `FINLINE_AUDIT_KEEP_DAYS` | For the timer job only. Agree the period with a lawyer before setting it |
| `FINLINE_KEEP_CLOSED_DAYS` | Delete ended consents, disputes, complaints and messages this many days after they end (the timer job). Set with a lawyer; the licence pack proposes 730 |
| `FINLINE_MIN_AGE` | No record is looked at for anyone younger. Default 16 |
| `FINLINE_AUDIT_KEY`, `FINLINE_SEAL_KEY` | The audit chain's key and the sealing key, each apart from FINLINE_SECRET. Set before real data |
| `FINLINE_METRICS_KEY` | The key monitoring sends to read /metrics. Without it /metrics is off |
| `FINLINE_FAYDA_FEE` | FaydaVerse's price per check in birr, passed through at cost. Not billed while unknown |
| `FINLINE_SMS_URL`, `FINLINE_SMS_KEY` | The telecom operator's message gateway, for the text when a lender asks |

Roles: a **manager** sees money and reports and declares forbearance for its own loans. An **officer**
runs checks. An **operator** is the service's own staff: every case queue, retries and audit upkeep.

Run the upkeep every hour against the same database:

```bash
python -m finline.jobs      # retries, removes ended sign-ins and old phone links, checks the whole audit trail
```

It exits with code 1 if the audit trail was changed, so the timer can raise an alarm.
`/health` checks only the entries added since it last looked, so it stays fast.

