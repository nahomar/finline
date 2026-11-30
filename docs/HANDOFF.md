# Handoff: finish FINline

## What this is

An entry for the KAMA programme, FaydaVerse challenge 03 ("A verified ID becomes a credit record").
Deadline to apply: **7 January 2027**. With a person's consent through Fayda, the repayment record they built
at one lender is shown to the next lender as a score with reasons. Records stay with the lenders.

The application answers challenge 03. The same code also carries the measures for challenge 02
(institutions connect in days) and challenge 01 (failed checks resolved), which is the selling point.

## State today (version 0.23)

Added in 0.23 (30 November 2026), 244 tests. The owner asked to build everything the four weeks and the twelve-week
pilot need except what needs Ethiopian data, partners or people. The list, item by item: `docs/PILOT_BUILD.md`.
- Running the pilot (`finline/operations.py`, operator pages Live, Plan and go/no-go, Incidents, Week 3 study,
  Billing, Reports): Week 1's requirements and Week 4's go/no-go lists, signed off item by item; incidents on the
  24-hour clock; the consent funnel and time to decision; weekly reports; the final report (core metric and
  guardrail with 95% intervals); sample sizes; sprint settings; Week 3 sessions by participant code.
- Lenders (console Pilot, Test the score, Limit rules, Security, Billing): pilot groups and outcomes; testing the
  score on their own past loans (`finline/holdout.py`, no look-ahead); their own cut-offs; two-step sign-in and
  password resets; invoices and payouts (`finline/invoices.py`); Fayda's fee passed through (FINLINE_FAYDA_FEE).
- People: a text when a lender asks, through the operator, addressed by Fayda number (`finline/notify.py`,
  FINLINE_SMS_URL); an inbox; retention periods and deletion on request (`finline/retention.py`); no record for
  anyone under 16; overdue disputes escalate; a pilot notice.
- Payment providers connect themselves by a live link and answer only.
- Tools: `python -m finline.fit_lenders` (fit on lenders' past loans, out-of-time test), `python -m
  finline.fayda_check` (Week 1's Fayda test), `/metrics`.
- Hosting pack (`deploy/`, `docs/RUNBOOK.md`): two sites in Ethiopia, encrypted backups, a restore drill,
  monitoring and alarms, a CI security job. Validated with `docker compose config`; not yet run on servers.
- Still needs Ethiopia: real Fayda, the operator's menu and messages, approved translations, partner lenders' loans,
  hosting servers, the Week 3 sessions, and a lawyer for consent wording, erasure exceptions and retention periods.

## State in version 0.22

Added in 0.22 (30 November 2026), 221 tests, after reading the National Bank's draft 2026-2030 strategy (actions 11-15,
summarised in docs/ETHIOPIA.md) and looking at Kifiya, which sells scoring to single lenders:
- Lenders switch themselves on: after the checks pass, a person at FINline checks the licence with its issuer and
  switches the institution on in one click (`/operator`, `onboarding.switch_on`). It becomes a member with its own id,
  FINline asks its checked connection, and a manager key waits for it to collect once (`POST /v1/partners/{id}/key`).
  Members, keys (hashed) and connection keys (AES-GCM sealed) are in the database, so every server and a restart know
  them. Staff can send an institution back, switch a member off (its keys and staff accounts stop at once) or
  replace its keys. A lender that passed by file adds its connector's address: FINline never holds the file.
- Prices in the code: 0.5% of the loan, 10 to 1,000 birr (1,000 with no amount); 40% to answering lenders, earned
  only when 80% of their questions that month were answered in time. Console: Billing; checks send the loan amount.
- The person's own credit report (`GET /v1/me/report`, app: More > My credit report), downloadable and printable.
- Console: Cases (answer review requests and complaints in writing), Limit rules (each lender's own starter amount
  and step-ups), Corrected after you checked (Disputes page), and the National Bank bureau check beside every
  decision: only whether a record was found is kept; an approval needs it; the Requests page shows approvals for
  people with no bureau record (`GET /v1/lender/inclusion`).
- Phone menu: 6. My consents, to withdraw a consent in two key presses.
- Corrections after a dispute reach every lender that checked the person in the year before (Proclamation Art. 27(2)).
- A working test area at `/test` for partners' test keys, made-up people only; developer guide `docs/API.md`.
- `docs/licence/`: what a private credit bureau licence would need (retention from the code, rulebook, governance).
  Its fixes: audit trimming never cuts into a consent in force or an open dispute; the timer removes every expired
  item; help text brought up to date. Still open there: the 30-day audit floor, erasure on request, telling people
  retention periods, an age check, more keys in a vault.
- docs/ETHIOPIA.md corrected: the Data Protection Proclamation requires storage in Ethiopia (Art. 22(1)).

## State in version 0.21

Added in 0.21 (29 November 2026), 207 tests:
- Overview review fixes (29 Nov 2026): a restructured loan is never repaid in full, even when the new schedule is
  paid (README rule now enforced, tested); the consent record names only the person's own page for withdrawing (the
  menu can refuse or lock, not withdraw); the default-rate label says how many people in the band it was measured on;
  onboarding says "FINline switches you on" when the file passes (passing does not yet register the lender: keys
  still come from FINLINE_LENDER_KEYS); demo bills fall due on the same day each month. Still open: a cases page in
  the console, a per-lender setting for the suggested-limit numbers, a menu option to withdraw a consent.
- A professional identity on every screen: deep navy for trust, emerald only for good news, a quiet demo strip.
- Any institution's loan file is read as it is (`finline/importer.py`): its own column names in English or Amharic,
  Ethiopian or Gregorian dates, "Br 3,000.00" amounts, any separator. Institution kinds in onboarding (bank,
  microfinance, SACCO, digital lender, leasing); "Check a file" in the console keeps and logs nothing.
- The repeat-borrowing consent (owner's decision): only a lender the person already borrows from; up to 6 months,
  at most 4 looks in 30 days; a lock stops it at once. A lawyer must confirm it before real use (README rule).
- "Report a mistake" on every loan in the borrower app (disputes answered in 5 working days).
- Each lender's answer rate and answer time per check (`monitor.lender_answers`, in the quality report).
- The pilot's core metric: approval rate and first-instalment repayment for applicants with no bureau record.
- Documents checked against their sources: docs/ETHIOPIA.md (problems as of November 2026), docs/AT_SCALE.md
  (working backwards from 130 million people), docs/WORLD.md (23 countries, and how these systems pay for
  themselves), docs/kama-application/answers.md (the application answers as submitted, each with its sources) and a
  12-page system overview PDF (docs/kama-application/FINline-system-overview.pdf, source in overview/).
- Open: Fayda's price per check and its currency; the price in the code is still the old placeholder (the
  application proposes 0.5% of the loan, 10 to 1,000 birr); India's 80% rule for paying answering lenders.


Added after 0.20: every lending institution's own loan file. `finline/importer.py` reads a lender's file as
its own system makes it: core banking exports (column names of Temenos T24, Oracle Flexcube, Infosys Finacle) and
Excel sheets saved as CSV; English or Amharic headers; commas, semicolons, tabs or pipes; a byte order mark; dates
as 2026-05-31, 20260531, 31/05/2026, 31-MAY-2026 or in the Ethiopian calendar (a new `i18n.from_ethiopian`, tested
against `to_ethiopian` for every day of fifty years); amounts like "Br 3,000.00"; the lender's status and role words.
A profile (small JSON) says how to read one lender's file. FINline proposes it, the lender corrects and saves it,
and the connector takes it (`--profile`); `python -m finline.importer` does the same in the lender's building.
Words that could mean two things ("Settled", "Loss") are never guessed. A file in FINline's own format is read
exactly as before. Onboarding now asks the kind of institution (bank, microfinance, sacco, digital_lender,
leasing, other; the old "lender" still works) and the right paper: a National Bank licence, or for a SACCO the
registration from the cooperative authority (federal or regional). The National Bank has said it will oversee
SACCOs too (Capital Ethiopia, 29 March 2026); no final rule was found. Capital Ethiopia also reports a new
Cooperatives Proclamation (No. 1416/2026): read it before the SACCO wording is final. The lender console has a
"Check a file" page: the file is read in the browser, checked, and nothing is kept or logged. Not yet: a real
lender's export to test the column names against; files with one row per loan (recognised, not scored); Excel
.xlsx files (save as "CSV UTF-8" first).

Changed in 0.20: the borrower app (`/app`) redesigned to look and work like the phone payment apps people in
Ethiopia already use. A green header shows the score as a payment app shows a balance, with a button to hide it;
one tap on a gold bar opens a waiting request; six service tiles; plain lists with hairlines instead of cards.
A request reads as short labelled lines (for, loans it sees, checks, also, from Fayda), the code goes in six
boxes, and Refuse and Agree sit side by side. The demo opens in Amharic, with English one tap away in the header.
Bigger type, Ethiopian dates in lists, no web fonts or images. 23 new `app.*` labels (English and draft Amharic).
Not yet: testing with real borrowers on low-cost Android phones.

Added in 0.19: the product screens (198 tests). `/app` is the borrower app, phone first (Home, Requests, Activity,
Loans, More), every word from the translation tables (64 new `app.*` keys, English and draft Amharic); requests show
what the lender would see and which Fayda details it asks for. `/console` is the lender console: staff sign in with
their own accounts (`finline/staff.py`: scrypt-hashed passwords, 5 wrong tries lock 15 minutes, 8-hour sessions,
officer and manager roles, a lender keeps at least one manager, switched-off staff are signed out at once); a new
check waits live for the applicant; one decision screen; requests, disputes and team. Every check records which
staff member ran it; the console never keeps a Fayda number. Also: Fayda sign-in now returns to the page it started
from (`/me` or `/app` only), loan and signed-copy dates come in the Ethiopian calendar too, and in the demo a waiting
request carries its code so the app can show it. Not yet: password reset, two-factor sign-in, testing with real
borrowers and loan officers.

Added in 0.18: wider data and several servers (195 tests). Payment providers (utilities, Equb platforms, SACCOs,
schools, landlords: `finline/payments.py`) answer, never ask, when a consent includes regular payments; the lender
sees, per kind, months covered and payments on time, late and unpaid, beside the score and never in it. In the demo
a made-up electricity company and a made-up Equb hold histories; the person with no loans now shows 18 of 18 bills
and 12 of 12 Equb contributions on time. `python -m finline.bench --servers N` runs several server processes on one
database: the audit trail never forks; 4 processes made about 450 full checks a second, 8 fell to 114 (the one
database-wide write lock; far above national need, see `docs/AT_SCALE.md`). The test found that servers starting
together could race to create the same table on PostgreSQL: every table change now takes the database lock. The
Fayda sign-in state added in 0.17 moved from memory into the database, so any server can finish a sign-in.

Added in 0.17: consent as a standard record, and forms filled from Fayda (193 tests). Every consent is a signed
JSON record (`finline-consent/1`, `finline/consent_record.py`, `docs/CONSENT.md`) modelled on India's Account
Aggregator consent and ISO/IEC TS 27560: who may see what, for what, how far back (6 to 60 months), how many
checks (1 to 3), until when, how to withdraw. It is signed with the same Ed25519 key as wallet records; anyone can
check it (`POST /v1/consent-records/verify`, which also gives the live status). The service enforces what it says:
loans finished before the window are left out, debts still owed always count, the check limit is per consent.
A lender can also ask Fayda to fill in its application form (name, date of birth, sex, address, phone number),
as Singapore's Myinfo does: the person sees them in the text message and on their page, agrees, and the lender
collects them once (`GET /v1/consents/{id}/identity`); FINline keeps them sealed (AES-GCM) for at most a day
(`finline/identity_share.py`). With Sign in with Fayda, eSignet's own page asks for exactly those details. The
demo uses made-up details (`synth.DEMO_DETAILS`). The demo screen shows the scope choices, the signed record and
the form; the person's page shows each consent's scope and which details went to whom.

Added in 0.16: one look for every screen (189 tests). `web/assets/finline.css` holds the design (light and dark,
phone first, Ge'ez fonts listed), `finline.js` draws the score gauge and the reason bars, `mark.svg` is the mark;
the service serves only these three files at `/assets/`. The demo shows its four steps as a progress bar beside a
real-looking phone; the person's page is a dashboard (score, loans, who looked; beside it consents, the signed copy
and complaints) that turns into one column, and the loans table into cards, on a phone; the lender screen is a
dashboard; connecting a lender is a four-step wizard. The person's record now names lenders (`lender_names`), so
screens say "Digital Lender A", not "lender-a". The lender screen's dispute deadline now says 5 working days, as the
code enforces (it said 30). Every element id, label and rule is unchanged.

Added in 0.15: languages the way Ethio Telecom's telebirr does it (187 tests). A first-time caller picks a
language from a menu in each language's own script (no translation needed); the choice is kept and used on the
phone menu, the person's page and the refusal notice; 7 changes it. Native speakers fill in a spreadsheet
(`python -m finline.i18n export om`) and `import` checks every blank and that every phone screen fits before it
is used. Machine drafts in all three languages come from Gemma 4 31B on Sol (`tools/translate/`, glossary first,
FINline's own checks, GlotLID language check, three candidates, translation back into English and a meaning
check): 95 of 157 texts in Afaan Oromoo, 85 in Tigrinya and 135 in Somali passed. They show in the demo only
(`finline/translations/drafts/`). Still needed: a native speaker for each of Afaan Oromoo, Tigrinya and Somali to
approve the drafts through the sheet, and one to correct the Amharic. See `docs/LANGUAGES.md`.

## State today (version 0.14, kept for history)

Added in 0.14 (28 November 2026), models built for national scale (182 tests, SQLite and PostgreSQL):
- Cash-flow facts from a running monthly ledger per person (`cashflow.Ledger`, `cashflow.Stream`), the same for a
  statement and a live wallet stream; a cash-flow score (points table now, fitted scorecard when outcomes exist).
- Airtime bought most months as a cash-flow fact, after the World Bank study the brief cites.
- A ring index (union-find) for shared phones and numbers, kept up to date across server processes, and a ring
  model fitted on lenders' fraud reports (RING_RISK warning).
- `finline/logit.py`: logistic regression fitted with numpy, scored in plain Python.
- `python -m finline.bench --scale`: models at national volume. CI now also installs requirements-train.txt.

## State today (version 0.13, kept for history)

Added in 0.13 (28 November 2026), on the owner's decisions (175 tests, SQLite and PostgreSQL):
- Alert consents for lenders that already lend to a person: separate, up to 12 months, yes/no alerts at most once a
  day, visible to the person, never usable for a check. Switched off (`FINLINE_ALERT_CONSENTS`) until a lawyer
  confirms the wording. No Ethiopian rule found that fixes a consent's length; the 30 days were a design choice.
- The FINline connector (`connector_server.py`): a lender with only a daily file runs it in its own building. In
  real use the service now refuses to hold a lender's file, so "no copy of anyone's loan history" is fully true.
- `docs/kama-application/`: draft KAMA answers. The exact prompts are only inside the signed-in form.
- Checked against the National Bank's directives CRB/02/2019 and FCP/01/2020 (see docs/ETHIOPIA.md): Ethiopian
  answer deadlines, lenders answer only from their own records (never bureau data), alerts never feed unsolicited
  offers, and a clean repayment now counts for ten years, as the national bureau keeps positive records.

## State today (version 0.12, kept for history)

Added in 0.12 (28 November 2026), so a pilot can start inside the National Bank's sandbox rules (169 tests,
SQLite and PostgreSQL):
- A score for short records: when the points table needs more history, the fitted scorecard (one payment is
  enough) answers, marked `thin_file`. This serves the challenge's first pilot measure.
- One consent allows at most three checks.
- Answer-by dates in working days that skip weekends and Ethiopian public holidays (`deadlines.py`). Since 0.13
  they follow the National Bank's rules: 5 working days for a disputed record (CRB/02/2019 Art. 9.2), 10 for a
  complaint or a human review (FCP/01/2020 Art. 5.5.3).
- Complaints from the person's own page, about FINline or about a lender, each with a case number.
- Pilot limits: checks per lender per 30 days, and people per lender.


Added in 0.11 (28 November 2026), what banks, microfinance institutions, digital lenders and wallets need
(each has tests; 164 in all, passing on SQLite and on PostgreSQL):
- A signed copy of the record for the person's wallet (`credentials.py`): SD-JWT VC, the person picks which
  facts to show, delivered to a wallet by OpenID4VCI (QR code and PIN), checked offline with the key at
  `/.well-known/jwt-vc-issuer` or online at `POST /v1/credentials/verify`. Not yet tried with FaydaPass or Inji.
- Sign in with Fayda through eSignet (`esignet.py`). Tested against a fake eSignet only. Confirm in Fayda's
  test area which claim carries the Fayda number, the ACR values, and whether user-info is encrypted.
- Group loans and guarantors in the record format, the daily file and the file check.
- A cash-flow view from a statement the applicant gives the lender (`POST /v1/cashflow`); separate from the score.
- A default rate with a range on every check, calibrated on the lender's own loans when it sends them, and a
  suggested limit.
- PostgreSQL (`FINLINE_DB=postgresql://...`), a second GitHub test run against PostgreSQL, and a speed test
  of the whole check (`python -m finline.bench --service`).
- Phone-menu screens checked to fit a basic phone in each language; refusal notices say how many text messages they take.
- `docs/sandbox/`: a draft application to the National Bank's sandbox. No call for applications is open yet.

Gaps the sandbox draft found, now closed in 0.12: the 10-working-day complaint clock, the caps on checks and
people, and a general complaint type. Still open: written consent to take part in a test may need a signed form.


Fixed in 0.10 (28 November 2026), after a review of the product's weak points (each has a test):
- In real use a lender's system can no longer send the person's code (`/v1/consents/{id}/confirm` is demo
  only). The person approves on the phone menu or, signed in, at `POST /v1/me/consents/{id}/confirm`. The demo
  page now approves through the phone menu, as a real phone would.
- Unlocking needs a Fayda code on the phone menu and takes effect 24 hours later. Locking again cancels it.
  For 7 days after, checks carry a RECENT_UNLOCK warning. This slows a thief with a swapped SIM.
- Live lenders send their customer list (`POST /v1/lender/directory`) and are asked only about listed people.
  Before, every check sent the Fayda number to every live lender. Lenders with no list are not asked, and
  the check says so (`lenders_not_asked_no_list`). The list of lenders that have sent one is kept in the
  database, so it survives a restart.
Still open from the same review: every holder learns its customer is applying elsewhere (the price of
records staying with lenders); the shown score needs three instalments due; one consent allows repeated
checks for 30 days; no Ethiopian data, lender partner or legal view yet.

Added in 0.9 (closer to how US credit reporting works):
- Loan statuses in the record format: restructured, settled, written off, in collection (see MODEL_CARD).
- Each check says how people in its band repaid when tested, and where (`GET /v1/models/odds`).
- Refusal notice: `POST /v1/consents/{id}/decision`. A refusal returns the text the lender sends the person.
- Key versions (item 4 below). Plain reason phrases in `i18n.py` (part of item 2).
- `GET /v1/me/summary`: a short summary for apps and assistants. EthioShare shows it and Tibeb explains
  it (local drafts, `ethioshare-ai/docs/finline.md`). Before relying on this in the application,
  settle the team question below: it ties this entry to EthioShare's.

Security review fixes in 0.9 (each has a test): Fayda numbers and codes must be plain ASCII digits (other
scripts' digits slipped past a lock); the audit chain is keyed and a purge anchor must match a logged purge;
rate limits count and record in one locked step; the Vault key version is explicit; learning-approval picks
cannot be re-rolled; pilot dates are validated; demo mode never starts because a secret is missing; the
live check has a total time limit, runs two at a time, waits a minute per partner and connects to the address
it checked; partner sign-ups are capped per hour; model statistics need a manager and are cached.

Taken from abroad in 0.9 (docs/ABROAD.md): fraud alert, standard dispute reasons, a human review of a refusal,
a consent dashboard with withdraw, "who holds my records", and a fairness check (`finline/fairness.py`).

Working and tested (164 tests): consent with a Fayda check (stand-in), approval by code or basic-phone menu,
lender connectors (memory, file, HTTP), record directory, two score models with silent comparison, reasons,
risk signals (stacking, new loans, device and phone links, new SIM, asking far above history), lock, self-view,
tips, disputes with a 5-working-day clock, forgetting after five years, forbearance periods, audit trail, retry of
lenders that were down, billing by loan size, staff roles, case tracker, self-serve onboarding, pilot assignment
and measures, English plus draft Amharic, Ethiopian calendar, four demo screens.

Safety fixes in 0.8 (from a review of what would break in real use):
- The phone menu answers only the operator's gateway (`FINLINE_USSD_KEY`) and keeps no session.
- Sign-in codes are limited per person per hour. Stand-in codes expire after ten minutes.
- A lender sees and changes only its own cases and pilot records. A new **operator** role is the service's staff.
- Forbearance is saved in the database. A lender covers only its own loans; a national period needs an operator.
- A live lender must use HTTPS, and its loans are always labelled with its own id.
- The person's view no longer shows the silent model's score or staff ids.
- Demo mode is on by default only when no secret is set. Real use needs `FINLINE_DB`.
- Lenders for real use come from a file (`FINLINE_LENDERS`). Before this, real mode had no lenders at all.
- One locked storage layer (`finline/db.py`): the audit chain no longer breaks under parallel requests.
- Indexes on the audit trail. `/health` checks only new entries; the timer job checks everything.
- Lenders are asked at the same time, with one 8-second limit in total.
- Safety headers on every answer; no caching of personal data.

Evidence already produced (do not redo; see `docs/MODEL_CARD.md`):
- 4,368 real Nigerian digital-loan customers: top third repaid 89.1%, bottom third 60.9%.
- 263,491 real applicants with 27.3 million repayment records: riskiest tenth defaulted 18.3%, safest 3.1%.

## What to finish, in this order

Do one item at a time. Add tests with each. Keep every existing test passing.

1. **DONE (0.9):** "Work a case" panel on `/lender`, with `GET /v1/cases/options`. It can be viewed as Bank B or as service staff.
   **Screens for cases and for staff.** Add a cases panel to `web/lender.html`: open a case, add a note, close it
   with an outcome, see the queue per route. All endpoints exist (`/v1/cases...`). Since 0.8 a lender sees only
   its own cases; the demo operator key `demo-key-ops` sees every queue.
2. **DONE (0.9):** every score reason has a text key with its numbers (`why.*`), so the person's view shows
   it in draft Amharic. The English lenders see is unchanged, word for word. `web/me.html` takes all its
   labels from `GET /v1/labels?page=me`. The product name is in one place: `i18n.PRODUCT`.
   **Score reasons and screen labels in Amharic.** Move reason texts (`finline/score.py`) and the remaining
   English labels in `web/me.html` into `finline/i18n.py`. Draft Amharic only; mark it as a draft.
3. **Retention. DONE in 0.8.** Exposed to the service operator (`POST /v1/admin/audit/purge`) and the timer
   job, not to lender managers, because the audit trail is shared by every lender. Never less than 30 days.
   Add `ConsentStore.purge(older_than_days)` that removes audit rows older than a set age while
   keeping the hash chain verifiable (keep the last removed row's hash as the new starting point). Expose it to managers.
4. **Key safety. DONE in 0.9.** Also in 0.9: the key can live in Vault (`identity.VaultTransit`). A key held
   by the service, if stolen with the database, lets someone try all 10^12 Fayda numbers in minutes.
   **Key safety. DONE in 0.9** (`identity.KeyRing`, `FINLINE_SECRET_V2`...). Sign-in sessions use only the
   newest key, so people sign in again after a change. Today one secret makes every fingerprint. Add key versions: store a version with each
   fingerprint, allow a new key to be introduced, and re-fingerprint lazily. Document that the key belongs in a
   hardware vault. Add a test that data written under version 1 still matches after version 2 is added.
5. **DONE (0.9), untested against the real service:** `finline/fayda.py`, from the 2022 Fayda Platform API
   Specification and the JWS and cryptography pages on nidp.atlassian.net. It is tested against a fake Fayda
   that checks the signature and decrypts the request. Six details to confirm in the test area are settings,
   listed at the top of the file. The most important: whether Fayda takes the 12-digit FIN as `UIN`, or wants
   a VID. Fayda's newer route, VeriFayda 2.0 (eSignet), suits an app sign-in, not the lender and menu flows.
   **Fayda connection.** Implement `identity.FaydaPlatform` against Fayda's published steps: client authentication,
   OTP request, resident authentication (base URL for testing: dev.fayda.et). It cannot be tested without partner
   credentials, so write it behind the existing interface, unit-test it against a fake HTTP server, and leave
   `MockFayda` as the default. Say plainly in the README that it is untested against the real service.
6. **DONE (0.9):** `onboarding.check_live` and `POST /v1/partners/{id}/live-check`, with a demo lender at
   `/demo/lender-api` to try it on (`/connect`). The address must be HTTPS and on the public internet; redirects
   are not followed, answers are capped at 1 MB and 5 seconds a person, 20 seconds in all, two checks at a time.
   The call goes to the very address that was checked (the name is kept for the certificate), so a name that
   changes a moment later cannot redirect it. An egress firewall is still good practice.
   **Live-connection check in onboarding.** Besides the file check, let a lender give an HTTPS address and have
   the service call it with the five demo Fayda numbers and validate the answers against the record format.
7. **Persistence. DONE in 0.8** (`finline/sessions.py`, `finline/jobs.py`). Menu sessions are not kept at all:
   the gateway sends the Fayda number with every request. Move sign-in sessions and menu sessions out of process memory into the database, so a
   restart does not sign everyone out. Add a small scheduler entry point (`python -m finline.jobs`) that runs
   `retry_missed`, the purges, and nothing else.
8. **Database. DONE (0.9) as far as it can go without PostgreSQL:** every SQLite-only statement now lives in
   `finline/db.py` (`tables`, `move_key`); the rest is SQL both understand, and a test keeps it that way. A
   PostgreSQL `Database` class would translate "?" to %s and use identity columns in the table definitions. Put the storage calls behind one small interface so SQLite can be swapped for PostgreSQL.
   Do not add PostgreSQL itself unless asked.
9. **DONE (0.9):** `finline/boosted.py`. Four of the 21 extra facts are approximations (listed in the file).
   No model file ships, because the Home Credit data may not be committed; train one with
   `python -m finline.boosted train <folder> boosted.pkl`. It is loaded only if its SHA-256 matches.
   **Third challenger.** Extend the record format use: when lenders send balance and limit, compute the extra
   facts from `finline/adapters/homecredit.py` that can be derived from `Loan`, and let a boosted model run as a
   second silent challenger if scikit-learn is installed. Shipping it switched on is NOT wanted.
10. **DONE (0.9):** "learning approvals" in `pilot.py`, off by default, per lender, at most 10%, shown on weak-band
   checks for FINline-group applicants, with their own measures in `GET /v1/pilot/metrics`.
   **Exploration in the pilot.** Add an option to `pilot.py` that marks a small random share of applicants
    the score would refuse as "approve anyway for learning", off by default, with a clear note that lenders must agree.
11. **A 12-page deck** for the optional upload (PDF or HTML): problem, flow, real-data results, Ethiopia pain
    points, one platform for three challenges, what is a stand-in, roadmap. Never use the made-up pilot numbers
    from the lender screen as if they were results.

## What NOT to do

- Do not claim the product is finished or in use. The Fayda check, lender data and phone network are stand-ins
  until the pilot.
- Do not tune score points to look better on the research data.
- Do not remove the labels that say data is made up.
- Do not write the "team" answer for the application. Only the founders can state their own experience.

## Things only the owner can do (remind him, do not attempt)

- Decide who is on this team. He is on the EthioShare application and one person can be on only one.
- Ask KAMA (info@kama.et): which lenders are FaydaVerse's pilot partners, when immersion starts, what
  "no prior record" means, and whether a winning team may extend into another challenge.
- Open apply.kama.et, copy the exact application questions, read the programme agreement.
- Have a native speaker correct the Amharic and supply the other three languages.
- Ask a lawyer whether scoring shared records needs National Bank approval, and check the device-data wording.

## Where the thinking is written down

- `docs/ETHIOPIA.md`: pain points, and the product checked against the brief.
- `docs/AT_SCALE.md`: what goes wrong at national scale, solved and unsolved.
- `docs/ROADMAP.md`: lessons from the United States, and versions.
- The working document with draft application answers: https://claude.ai/artifact/8jtd3fnqQ8FaUHQBCgpFEP
