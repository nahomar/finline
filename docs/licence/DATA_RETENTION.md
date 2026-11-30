# What FINline keeps, for how long, and why

Draft of 30 November 2026. Part of the licence readiness pack (`docs/licence/README.md`).

Every line in the first four sections comes from the code as it stood on 30 November 2026 (version 0.22.0 in
`finline/api.py`). The code was being changed that day, so check each line again before it is sent anywhere.
Each line names the file and the function or setting that does it. Where the code sets no limit, this file says
so and gives a limit marked **proposal**. A proposal is ours. No lawyer, lender or regulator has agreed to it.

FINline runs on made-up people and made-up lenders. No real person's data has ever been in it.

## 1. How deletion happens today

There are two ways.

1. **The timer job.** `python -m finline.jobs` runs `finline/jobs.py: run`. The README says to run it every hour.
   It does only these deletions:
   - phone and device links not seen for 365 days (`jobs.LINK_KEEP_DAYS`, `network.py: Network.purge`);
   - people's sign-in sessions that have ended (`sessions.py: Sessions.purge`, table `person_sessions` only);
   - Fayda details that no lender collected in time (`identity_share.py: IdentityShares.purge_expired`);
   - audit entries older than `FINLINE_AUDIT_KEEP_DAYS`, only if that setting is given (`consent.py: ConsentStore.purge`).
2. **At the moment of use.** Many short-lived items are deleted when they are used once, or when someone tries to
   use them after they end. These are listed in section 3.

FINline staff can also remove old audit entries by hand (`POST /v1/admin/audit/purge`, `api.py: purge_audit`,
operator key only).

## 2. What FINline never keeps

| Item | What the code does | Where |
| --- | --- | --- |
| Loan details (loans, instalments, amounts, dates) | Fetched from the lenders for one check, scored, and dropped. Not written to the database | `service.py: FinlineService._collect`, `FinlineService._run_check` |
| The Fayda number | Turned into a keyed fingerprint before anything is stored | `identity.py: KeyRing.key`; every table stores `fin_key` |
| A lender's daily file | Refused outside demo mode: the lender runs the connector in its own building | `config.py: Settings.from_env` and `api.py: create_app` both stop on a file lender when not in demo mode |
| A file checked during onboarding or in the console | Read, checked and dropped. Nothing logged | `onboarding.py: check_file`; README rule |
| A wallet or bank statement (cash-flow view) | Summarised and dropped. Only the number of transactions and the label go into the audit trail | `service.py: FinlineService.cashflow_view` |
| Phone numbers and device identifiers | Kept only as keyed fingerprints | `network.py: Network.observe`, `Network._hash` |
| A customer list's Fayda numbers | Turned into fingerprints on arrival | `service.py: FinlineService.publish_directory` |
| Fayda's photo, fingerprints, or the Fayda number as a form detail | Never asked for. Only name, date of birth, sex, address and phone number can be named | `consent.py: IDENTITY_FIELDS`, `ConsentStore.start` |
| Score models' training data | Not in the repository. Only fitted weights | `finline/model_files/`; CLAUDE.md |

## 3. What FINline keeps for minutes, hours or a day

| Item | How long | Deleted by | Where |
| --- | --- | --- | --- |
| A person's sign-in session (fingerprint, token hash, times) | 10 minutes | The timer job, or on first use after it ends, or on sign-out | `api.py: SESSION_MINUTES`; `sessions.py: Sessions.start`, `Sessions.info`, `Sessions.purge`, `Sessions.end` |
| The hop back from Fayda's sign-in page (`login_tickets`) | 2 minutes, one use | On use. **Not purged by the timer job** | `api.py: create_app` (`Sessions(..., 2, table="login_tickets")`); `sessions.py: Sessions.take` |
| A wallet's one-use offer code (`credential_offers`) | 10 minutes, one use | On use. **Not purged by the timer job** | `api.py: create_app`; `sessions.py: Sessions.take` |
| A wallet's access token (`credential_tokens`) | 5 minutes | On use after it ends. **Not purged by the timer job** | `api.py: create_app`; `sessions.py: Sessions.info` |
| Wallet proof nonces | 300 seconds | On use. The timer job removes it once expired (`jobs.purge_expired`, since 30 Nov 2026) | `credentials.py: Records.new_nonce`, `Records.use_nonce`, `Records.purge` |
| Fayda sign-in state (nonce, PKCE verifier, consent id, return page) | 10 minutes, one use | On use. The timer job removes it once expired (`jobs.purge_expired`, since 30 Nov 2026) | `esignet.py: STATE_MINUTES`, `SignIns.start`, `SignIns.take`, `SignIns.purge` |
| Details Fayda's sign-in page released, sealed (AES-GCM) | 10 minutes | When the agreement claims them, or the timer job | `api.py: FRESH_SIGN_IN_MINUTES`; `identity_share.py: IdentityShares.hold`, `IdentityShares.claim`, `IdentityShares.purge_expired` |
| Fayda details for a lender's form, sealed (AES-GCM) | At most 24 hours | When the lender collects them once; at once if the person withdraws; else the timer job | `identity_share.py: HOLD_HOURS = 24`, `IdentityShares.take`, `IdentityShares.drop`, `IdentityShares.purge_expired` |
| Phone-menu session (gateway session id, a count, a time; the code says no personal data) | Rows older than 1 hour | Only when a new language choice is saved. **Not by the timer job** | `api.py: ussd` (`DELETE FROM menu_sessions WHERE at < now - 1 hour`) |
| A lender staff member's console session (token hash, staff id, times) | 8 hours | On sign-out, or when the person is switched off. The timer job removes it once expired (`jobs.purge_expired`, since 30 Nov 2026) | `staff.py: SESSION_HOURS`, `Staff.logout`, `Staff.set_active`, `Staff.purge` |
| One-time codes in the demo's stand-in Fayda | 10 minutes, in memory | On expiry or use | `identity.py: MockFayda` (demo only) |
| Fingerprints already worked out, in memory | Up to 10,000, while the process runs | Oldest dropped first | `identity.py: KeyRing.CACHE` |
| Fayda's client token, in memory | Renewed after 20 minutes | Replaced | `fayda.py` (header notes) |
| A new lender key waiting to be collected, sealed (AES-GCM) | Until collected once. **No time limit** | On collection | `onboarding.py: Onboarding.switch_on`, `Onboarding.collect_key`, `Onboarding.new_key` |

## 4. What FINline keeps for longer

### With a limit in the code

| Item | How long | Why (as the code says) | Where |
| --- | --- | --- | --- |
| Phone and device links (fingerprints, first and last seen) | Deleted when not seen for 365 days | "The graph must not become a permanent map of who knows whom" | `jobs.py: LINK_KEEP_DAYS = 365`; `network.py: Network.purge` |
| Audit trail | Kept until removed. Never cut below 30 days. **With no setting it is kept for ever** | Evidence of every consent, check and decision; tamper-evident | `consent.py: MIN_AUDIT_KEEP_DAYS = 30`, `ConsentStore.purge`; `config.py` (`FINLINE_AUDIT_KEEP_DAYS`: "Not set = keep everything") |
| Lenders that were down during a check (`retries`) | Until the lender answers again or the consent ends | So the asking lender can check again | `service.py: FinlineService.retry_missed`, `FinlineService._run_check` |
| A fraud alert | Works for 365 days. The row stays after that until the person removes it | Lenders are told to confirm it is really the person | `consent.py: FRAUD_ALERT_DAYS`, `ConsentStore.set_alert`, `ConsentStore.alert_until` |
| A lock (freeze) | While locked. After an unlock, the row stays; the code reads it for a 7-day warning | Stops lenders asking; warns after an unlock | `consent.py: UNLOCK_WAIT_HOURS`, `RECENT_UNLOCK_DAYS`, `ConsentStore.set_frozen`, `ConsentStore.unlocked_recently` |
| A signed wallet record | Works for 30 days. The row (record id, fingerprint, dates, stopped) stays with no limit | Lets a lender check online that it was not stopped | `credentials.py: DAYS = 30`, `Records.issue`, `Records.revoke` |

The consent limits (30 days for an application, 183 for repeat borrowing, 365 for alerts; `consent.py: MAX_DAYS`)
say how long a consent can be **used**. They do not delete it.

### With no limit in the code

| Item (table) | What it holds | Deleted today | Proposed limit |
| --- | --- | --- | --- |
| Consents (`consents`) | Fingerprint, lender, purpose, dates, status, kind, history window, checks allowed, Fayda fields named | Never | **Proposal:** 2 years after the consent ends (expires or is withdrawn), with its audit entries, alert state and Fayda-share row. Reasons in section 6 |
| Audit trail (`audit`), when no setting is given | See section 5 | Never | **Proposal:** at least 2 years, and never an entry tied to a consent that still exists or a dispute or case still open. See section 6 |
| Disputes (`disputes`) | Fingerprint, lender, loan id, reason, the person's own words, the answer | Never | **Proposal:** 2 years after the answer. An open dispute is never deleted |
| Cases and case notes (`cases`, `case_events`) | Fingerprint, kind, language, channel, route, notes, outcome | Never | **Proposal:** 2 years after the case closes |
| Fraud reports (`fraud_reports`) | Fingerprint, reporting lender, the lender's reason, time | Never | **Proposal:** lapse after 2 years unless the lender confirms it; removed at once when a "wrongly flagged" case ends "corrected" |
| Fraud alert rows after they lapse (`fraud_alerts`) | Fingerprint, dates, reason | Only if the person turns the alert off | **Proposal:** delete the row when the alert lapses |
| Lock rows after an unlock (`freezes`) | Fingerprint, dates | Only when the person locks again | **Proposal:** delete 7 days after the unlock takes effect (the warning needs those 7 days) |
| Language choice (`languages`) | Fingerprint, language, date set | Never | **Proposal:** delete 2 years after it was set, unless the person is seen again. The code keeps no "last seen" date, so this needs one |
| Alert state (`alert_state`) | Consent id, last alert codes, time | Never | **Proposal:** delete with the consent |
| Fayda-share record (`identity_shares`, after the sealed details are gone) | Consent id, lender, field names, source, times | Never | **Proposal:** delete with the consent |
| Signed-record rows (`credentials`) | Record id, fingerprint, dates, stopped | Never | **Proposal:** 1 year after the record expires |
| Customer lists (`directory`) | Fingerprint and lender id for each customer | Only when the lender sends `remove` | **Proposal:** delete a member's whole list when it is switched off; ask every member to refresh its list each month (`directory_lenders.updated_at` already records when) |
| Branch and agent phones (`shared_points`) | Fingerprints of a lender's shared phones and devices | Never | **Proposal:** delete when the lender is switched off |
| Pilot records (`applications`) | Fingerprint, group, consent and decision flags, first instalment on time | Never | **Proposal:** the period the sandbox test plan sets (`docs/sandbox/04-test-plan.md`, "Data retention and deletion"); then keep totals only |
| Lender staff accounts (`staff`) | Name, user name, password hash (scrypt), role, active | Never; switching off only marks the account | **Proposal:** delete the password hash at switch-off; delete name and user name 2 years after switch-off (audit entries name the staff id) |
| Institutions that asked to join (`partners`, `partner_stages`, `partner_questions`) | Name, kind, documents text (up to 300 characters each, including contact persons), test key, questions | Never | **Proposal:** delete 1 year after the last step if never switched on; for members, delete contact persons 2 years after switch-off |
| Members (`members`, `member_keys`) | Name, kind, address, sealed connection key, who switched it on and off, key hashes | Never. After switch-off the sealed connection key stays | **Proposal:** delete the sealed connection key at switch-off; keep the rest as the governance body decides (it is mostly about institutions, not people) |
| Lender calibrations (`calibrations`) | Default rates per score group for one lender; counts only | Replaced when refitted | No personal data. Keep while the lender is a member |
| Forbearance periods (`forbearance`) | Dates, label, lenders, who declared | Never | No personal data. Keep: past scores depend on it |

## 5. What the audit trail holds

The README says "no loan details are logged". That is true for loans, instalments and amounts. But the audit
trail is still credit information about a person. A licence reviewer should see this list.

Every entry holds the time, the event, the person's fingerprint, the lender id and the consent id
(`consent.py: ConsentStore.log`). Some events add more:

| Event | Extra detail kept | Where it is written |
| --- | --- | --- |
| `consent_requested` | Purpose, days, kind, history months, checks allowed, Fayda fields named, wider data | `consent.py: ConsentStore.start` |
| `consent_given` | How the person agreed (code or Fayda sign-in) | `consent.py: ConsentStore.activate` |
| `check` | Score, band, model, reasons, purpose, which lenders' records answered, answer times per lender, lenders that failed, price, staff id, items left out, history months, regular-payment counts and kinds, the silent models' scores | `service.py: FinlineService._run_check` |
| `decision` | Approved or not, and the reasons that lowered the score | `service.py: FinlineService.record_decision` |
| `dispute_opened` | Loan id and reason | `consent.py: ConsentStore.open_dispute` |
| `identity_ready`, `identity_given` | Names of the Fayda fields (not their values) | `service.py: FinlineService.confirm_consent`, `FinlineService.identity_for` |
| `cashflow_viewed` | Number of transactions and the label | `service.py: FinlineService.cashflow_view` |
| `alert_checked` | Alert codes now and new ones | `service.py: FinlineService.alert_check` |
| `check_refused` | Why, and the staff id | `service.py: FinlineService._usable_consent` |
| `code_sent_for_consent`, `sign_in_code_sent`, `self_view` | Nothing more; these count requests for the hourly limits | `service.py: FinlineService._within_limit` |
| `member_switched_on`, `member_switched_off`, `member_refused` | Who did it, the reason or note | `api.py: admin_switch_on`, `admin_switch_off`, `admin_refuse` |
| `audit_purged` | How many entries, up to which entry, the anchor hash | `consent.py: ConsentStore.purge` |

So the trail shows, for each person, every lender that asked, every score given, and which lenders hold their
records. AT_SCALE.md already calls this "the most sensitive file in the country".

Two design facts matter for retention:

- **Removal is by age only.** `ConsentStore.purge` removes every entry older than the cut, of every kind, in
  order, so the hash chain still checks. One kind of entry cannot be kept longer than another.
- **The audit key outlives the entries.** The chain is signed with a key from the oldest local secret
  (`identity.py: KeyRing.audit_key`). The code says to keep `FINLINE_SECRET` "for as long as the audit trail it
  signed is kept". Old fingerprints in the trail are searched under every key version (`KeyRing.all_keys`).

## 6. Why 30 days is too short (finding)

The code allows the audit trail to be cut to 30 days. Several parts of the code read older entries:

| What reads the audit trail | How far back | Where |
| --- | --- | --- |
| Proof of how and when the person agreed, in the signed consent record | The whole life of the consent: up to 183 days (repeat) or 365 days (alerts) | `service.py: FinlineService.consent_given`; `api.py: consent_record_json` |
| Checks used under a consent | The whole life of the consent | `service.py: FinlineService.checks_used` |
| Monthly bills and each lender's 80% answer rate | The whole month | `billing.py: statement` |
| Model drift | 60 days | `api.py: _drift` |
| Model comparison; the person's 90-day summary | 90 days | `api.py: _comparison`, `me_summary` |
| The person's own history; a request for human review | All entries | `consent.py: ConsentStore.history_for`; `api.py: me_ask_review` |

If the trail were cut at 30 days while a repeat or alert consent was still active, the signed consent record would
show no agreement, and a repeat consent would allow more checks than the person agreed to.

The data protection law points the same way. We read the Proclamation itself (source at the end):

- The data controller "shall bear the burden of proof to establish that consent has been given" (Art. 8(5)).
- After correcting data, the controller must notify "any other data controller or any third party to whom that
  data has been disclosed during the one-year period before the correction was requested" (Art. 27(2)). To do
  that, FINline must know which lenders saw a person's record in the past year.
- "A person who uses a record of the personal data of a data subject to make a decision about the data subject
  shall retain the record for a period required or prescribed by law or a code of conduct" (Art. 15(4)).
- Logs of reading, disclosure and transmission must be kept, and "The Authority shall establish the retention
  periods of logs" (Art. 46(4)(e)). We found no directive from the Authority that sets this period
  (see `docs/licence/README.md`). Not verified that none exists.

**Built on 30 November 2026:** trimming never removes the entries of a consent still in force (pending or active,
not yet ended) or of an open dispute (`consent.py: ConsentStore.purge`). **Still a proposal:** raise the floor from
30 days to 2 years (a README rule; the owner decides). Two years covers: the one-year look-back in Art. 27(2); a complaint to the
Authority (decision within 21 days) and an appeal to the Federal High Court within 60 days (Art. 58); and the
sandbox's monitoring after exit, up to one year (FS/01/2026 Art. 24.2, as `docs/sandbox/README.md` states it).
The final period is for a lawyer and the Ethiopian Communications Authority. The national bureau keeps positive
records at least 10 years and negative ones at most 7 (CRB/02/2019 Art. 6.1.7, as `docs/ETHIOPIA.md` states it);
that rule is about the bureau's credit records, not about FINline's log.

**Proposal:** split the trail in two. Short-lived counters for the hourly limits (`code_sent_for_consent`,
`sign_in_code_sent`, `self_view`) need only an hour; evidence (consents, checks, decisions, disputes) needs years.
Today both live in one chain and leave together.

## 7. Other gaps against what a bureau would need

| Gap | What the law or a bureau needs | Status |
| --- | --- | --- |
| The timer job did not purge staff sessions, login tickets, wallet offers and tokens, wallet nonces, Fayda sign-in state or menu sessions | Storage limitation (Proclamation Art. 6(5), Art. 15(1)) | Fixed on 30 Nov 2026: `jobs.purge_expired` removes every expired one, and menu sessions older than an hour |
| No way for a person to ask for erasure | Right to erasure on request, free of charge (Art. 28(1)), with exceptions such as a legal obligation or a legal claim (Art. 28(3)(c), (d)) | Not built. A lawyer must say what FINline may keep under the exceptions |
| The person is not told how long things are kept | The person must be told "the retention periods" (Art. 24(1)(i)) and "the period for which the data will be stored" (Art. 25(1)(d)) | Not built. The signed consent record's `storage` field says what is kept, not for how long (`consent_record.py: build`). **Proposal:** add the periods once agreed |
| Deleted rows may stay readable on disk or in backups | Deletion "in a manner that prevents its reconstruction in an intelligible form" (Art. 50(2)) | Not checked in this repository. No managed database or backups are set up yet (README). **Proposal:** backups follow the same schedule, and deletion is tested on the real database |
| No list of retention periods per category for the Authority | The record of processing must give "where possible, the envisaged time limits for the erasure of the different categories of data" (Art. 46(2)(f)) | This file is the first draft of that list |
| Data must be stored in Ethiopia | "Every data controller or data processor shall ensure the storage, on a server or data center located in Ethiopia, of personal data collected or obtained locally" (Art. 22(1)) | Hosting not set up (README, step 3). Backups and the key vault must be in Ethiopia too (**proposal**) |
| A person's record at a switched-off lender disappears from scores | A bureau must keep records accurate and complete | When a member is switched off it is no longer asked (`api.py: sync_members`), so its loans, good or bad, stop counting. **Proposal:** decide this in the rulebook (`docs/licence/RULEBOOK.md`, rule 11.4) |

## Sources

Read on 30 November 2026 unless noted.

- Personal Data Protection Proclamation No. 1321/2024, Federal Negarit Gazette, 30th Year No. 35, Addis Ababa,
  24 July 2024, bilingual Amharic and English. Downloaded from the Ethiopian Communications Authority's own site,
  which lists it under "Laws" (https://www.eca.et/resources/):
  https://www.eca.et/wp-content/uploads/2025/10/personal_data_protection_proclamation_No_1321_2024.pdf .
  We read the English text of Articles 2, 3, 5 to 17, 22 to 33, 35, 38, 40 to 50, 53, 58 to 63 and 70. We did not
  check which language version prevails if they differ.
- This repository's code, read on 30 November 2026 (files and functions named in each line above).
- `docs/sandbox/README.md` (FS/01/2026 Art. 24.2) and `docs/ETHIOPIA.md` (CRB/02/2019 Art. 6.1.7): cited as the
  repository states them. We did not reread those directives today.
