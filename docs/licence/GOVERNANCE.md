# Governance and security: a proposal

Draft of 30 November 2026. Part of the licence readiness pack (`docs/licence/README.md`).

**Everything in this file is a proposal.** Nobody has agreed to it: no lender, no consumer group, no regulator, no
lawyer. No company has been registered yet, so there is no board. Where a line says what the code already does,
it names the file and function, read on 30 November 2026. Where it quotes the law, we read the law itself
(sources at the end).

## 1. Why FINline needs a governing body

`docs/AT_SCALE.md` already says it: at national scale, one company holding this "becomes a public utility in all
but name", and software "cannot answer who is allowed to declare forbearance, who audits lenders, who hears
appeals, or what the state may demand". The National Bank's draft strategy wants a framework that sets "the rules
for participation and data contribution" for a private bureau (Action 14). Lenders will not join a system whose
rules one company can change alone. People will not trust it either.

So the rules (`docs/licence/RULEBOOK.md`) should belong to a body in which lenders, people who borrow and the
regulators all have a voice, and FINline runs the system under those rules.

## 2. Conflicts of interest

| Conflict | Proposed rule |
| --- | --- |
| A bureau that also lends could use what it sees to win customers | **FINline never lends, never holds money and never takes deposits.** This is already its design: the sandbox drafts say so, and the sandbox directive forbids unauthorised lending or deposit-taking by participants (FS/01/2026 Art. 25.11, as `docs/sandbox/README.md` states it). Proposal: write it into the company's articles |
| A member that owns FINline could bend the rules | No member, or group of related members, owns more than 10% of FINline or holds more than one seat |
| FINline's staff or owners hold stakes in lenders | Declared each year. No controlling stake in any member |
| FINline earns per check, so more checks earn more | Limits already in the code cap checks per consent and per person (`consent.py: MAX_CHECKS`; `service.py: FinlineService.MAX_REQUESTS_PER_PERSON_PER_HOUR`). The council reviews check volumes per member each quarter |
| FINline could sell data or offers | FINline never sells data, lists of people, scores outside a consented check, or offers of credit. Alerts are never for offers (`service.py: FinlineService.alert_check`; FCP/01/2020 Art. 5.3.8 as `docs/ETHIOPIA.md` states it) |
| Members compete with each other | A council member leaves the room for a decision about its own institution or a direct competitor's switch-off |

## 3. The council

A **Rules Council** of nine voting seats.

| Seat | How chosen | Votes |
| --- | --- | --- |
| Independent chair | Chosen by the other voting members for 3 years. No tie to any member or to FINline | 1 |
| Bank | Elected by member banks | 1 |
| Microfinance institution | Elected by member microfinance institutions | 1 |
| Digital lender | Elected by member digital lenders | 1 |
| SACCO | Elected by member SACCOs | 1 |
| Members at large | Elected by all members, one vote each whatever their size, so small lenders are not outvoted | 1 |
| Consumer voice (organisation) | Named by a consumer or civil society organisation that works with borrowers | 1 |
| Consumer voice (independent) | A person with consumer finance or legal experience, not working for any lender | 1 |
| Data protection and security | An independent expert | 1 |
| FINline | Its chief executive. Runs the secretariat | None |
| National Bank of Ethiopia | Invited as observer: all papers, may attend, may put items on the agenda | None |
| Ethiopian Communications Authority | Invited as observer, for data protection | None |

How lenders are represented: by kind, so a SACCO is heard as well as a bank, and one seat at large on one-member-
one-vote. How people are represented: two seats that no lender can fill, paid from FINline's fees, not by members.
How the regulator is represented: as observer, not as a member, because it supervises the system and should not
also vote on its rules. It sees everything and can raise anything.

Decisions:
- A simple majority of voting seats decides.
- A change to a rule that affects people (consent, disputes, retention, what is shown to lenders) also needs at
  least one consumer seat in favour, or waits 30 days and is published with both sides' reasons before a second vote.
- Minutes are published, with personal data removed.

## 4. What the council decides, and what it never does

It decides:
- changes to the rulebook, prices and the share paid to answering lenders (`billing.py`);
- appeals against a refusal to switch a lender on, or a switch-off (`docs/licence/RULEBOOK.md`, rules 1.8 and 11.7);
- the retention schedule (`docs/licence/DATA_RETENTION.md`), with a lawyer and within the law;
- advice on forbearance for every lender after a drought, conflict or shutdown. The code lets only FINline staff
  declare such a period (`service.py: FinlineService.declare_forbearance`); the council advises them;
- whether a new score model replaces the current one, after the silent comparison (`api.py: _comparison`) and a
  fairness check (`fairness.py`);
- the yearly audit plan for members' data.

It never:
- sees an individual person's data;
- decides on any loan;
- tells a lender whom to lend to.

## 5. Appeals for people

| Step | Who answers | Time |
| --- | --- | --- |
| 1. Dispute an entry | The lender that holds it | 5 working days (code: `deadlines.py`; CRB/02/2019 Art. 9.2 as `docs/ETHIOPIA.md` states it) |
| 2. Human review of a refusal, or a complaint | The lender, or FINline for complaints about FINline | 10 working days (code: `cases.py`, `deadlines.py`) |
| 3. Review by FINline of an unanswered or disputed outcome | FINline's complaints officer, not in the team that runs the service | 10 working days (proposal) |
| 4. Complaint to the Ethiopian Communications Authority | The Authority | It notifies its decision in writing within 21 days; the decision can be appealed to the Federal High Court within 60 days (Personal Data Protection Proclamation Art. 58(2), 58(3)) |

Every notice FINline or a lender sends a person names steps 2 to 4 (proposal). The law also gives a person the
right "to lodge a complaint for the authority" and requires that they be told of it (Art. 24(1)(l)). Complaints to
the National Bank under its consumer protection rules are a further route; a lawyer should say how they fit.

## 6. Audits and reports

- **Yearly independent audit** of FINline against the rulebook and the data protection law. Report to the council
  and the observers (proposal).
- **Sample audits of members' data.** `docs/AT_SCALE.md` lists invented repayment histories as "Not solved. Needs
  audits of lenders by the regulator." Proposal: each year an auditor checks a random sample of each member's
  answers against its own books, with the National Bank's agreement.
- **Yearly public report** (proposal): checks made; disputes per member and the share corrected
  (`monitor.py: lender_quality`); disputes answered late; complaints and how they ended; each member's answer rate
  (`monitor.py: lender_answers`); fairness results across groups (`fairness.py`); security incidents; model changes.
- **Open rules and formats.** Publish the rulebook, the record format and the consent record format
  (`docs/CONSENT.md`), so the system can be governed, audited or copied (`docs/AT_SCALE.md`).

## 7. Data protection duties

We read these in the Personal Data Protection Proclamation No. 1321/2024 itself. What FINline must do about each
is for a lawyer to confirm.

| Duty in the law | Article | FINline today | Proposal |
| --- | --- | --- | --- |
| Register with the Authority to process personal data; a certificate is valid two years and renewed | Art. 33(1), 35(2) | Not done (README step 2) | Register before any real person's data |
| Store personal data collected in Ethiopia on a server or data centre in Ethiopia | Art. 22(1) | Hosting not set up | Host, back up and keep keys in Ethiopia |
| Name a data protection officer where core activities need "regular and systematic monitoring of data subjects on a large scale" | Art. 40(1)(b) | None | Appoint one before the pilot, whether or not the law requires it. Publish the contact and tell the Authority (Art. 40(5)) |
| Keep a record of all processing, with logs of reading, disclosure and transmission | Art. 46 | The audit trail logs every check, consent and disclosure (`consent.py: ConsentStore.log`) | Write the record in the form Art. 46(2) lists. `docs/licence/DATA_RETENTION.md` is the start |
| Impact assessment before "a systematic and extensive evaluation of personal aspects ... based on automated processing, including profiling, and on which decisions are based" with significant effects | Art. 47(2)(a) | None | Do one before the pilot. The score only advises, but a lawyer may still find it applies |
| Consult the Authority first if the assessment shows high risk | Art. 48(2) | None | Follow the assessment |
| Notify the Authority of a breach within 72 hours; tell the people affected within 72 hours | Art. 43(1), 44(1) | No incident process in code | Section 8.6 |
| Data protection by design and by default | Art. 49 | Many design choices already: fingerprints not numbers, no loan copy, consent per lender and purpose | Write them down for the assessment |
| Minors: a person below sixteen; profiling a minor is not allowed | Art. 2(15), 11(4) | **No age check.** `docs/AT_SCALE.md` lists children as "Not handled. Needs Fayda to say so" | Ask Fayda for an age signal, or refuse a consent unless the lender confirms the person is an adult |
| Sensitive data includes biometric data and "communications data, including content and metadata" | Art. 2(5)(b), (i) | FINline never takes photos or fingerprints. It keeps keyed fingerprints of phone numbers and device ids (`network.py`) | Ask a lawyer whether these count as communications metadata. If so, they need written consent (Art. 9(2)(a)) |

## 8. Security plan

### 8.1 Already in the code

| Measure | Where |
| --- | --- |
| The key that makes Fayda-number fingerprints can live in HashiCorp Vault or OpenBao (Transit engine), never in the service; Vault must be reached over HTTPS | `identity.py: VaultTransit`; `config.py` (`FINLINE_VAULT_ADDR`, `_TOKEN`, `_KEY`, `_KEY_VERSION`, `_RING_VERSION`) |
| Key versions: a new key takes over, old data moves to it when the person is next seen; the timer job reports rows still on old keys | `identity.py: KeyRing`; `service.py: FinlineService._move_to_newest_key`, `FinlineService.rows_on_old_keys`; `jobs.py: run` |
| Tamper-evident audit trail: each entry carries an HMAC of the one before; the full chain is checked by the timer job, new entries by `/health`; the newest hash is printed to keep elsewhere | `consent.py: ConsentStore.log`, `ConsentStore.verify_audit_chain`, `ConsentStore.head`; `jobs.py: run` |
| Lender keys stored only as SHA-256 hashes; a stolen key can be replaced | `api.py: _hash_key`; `onboarding.py: key_hash`, `Onboarding.new_key` |
| Staff passwords as scrypt hashes, lockout after 5 wrong tries, roles | `staff.py: hash_password`, `check_password`, `Staff.login` |
| Fayda form details, released sign-in details, and keys waiting for a lender sealed with AES-GCM | `identity_share.py: IdentityShares._seal`; `onboarding.py: Onboarding._seal` |
| Lender connections only over HTTPS; onboarding refuses addresses inside a private network and does not follow redirects | `connectors.py: HttpLender.__init__`; `onboarding.py: check_live`, `_public_address` |
| Limits per person, per lender and per hour | `service.py: FinlineService` limits; `consent.py: ConsentStore.count_recent` |
| Safety headers and no caching of personal answers | `api.py: safety_headers` |
| Records signed with Ed25519; a key from a file can be set | `credentials.py: issuer_key`; `config.py` (`FINLINE_ISSUER_KEY`) |

### 8.2 Gaps found

- **Only the fingerprint key can sit in Vault.** The audit-chain key (`identity.py: KeyRing.audit_key`), the
  AES-GCM sealing keys (`identity_share.py: IdentityShares.__init__`, `onboarding.py: Onboarding.__init__`), the
  session sealing (`sessions.py: Sessions._pad`) and, without `FINLINE_ISSUER_KEY`, the record-signing key
  (`credentials.py: issuer_key`) all come from `FINLINE_SECRET`, held by the service. Anyone with that secret and
  the database could open sealed details waiting to be collected and rewrite the audit trail without detection,
  unless the printed audit heads were kept elsewhere.
- The lender console has no password reset, two-factor sign-in or single sign-on (README).
- No hosting, no managed database, no backups, no second site (README; `docs/AT_SCALE.md`).
- No written incident process, and no security test by anyone outside the project.

### 8.3 Key management (proposal)

1. Before real data: switch the fingerprint key to Vault (README step 5), with Vault's own keys in a hardware
   security module, in Ethiopia.
2. Move the other keys too: use Vault's Transit engine to seal and to sign, so `FINLINE_SECRET` no longer opens
   anything on its own. This needs code changes; it is not built.
3. Keep the oldest local secret for as long as the audit trail it signed is kept (`identity.py: KeyRing.audit_key`).
4. Copy each printed audit head (`jobs.py: run`) every hour to storage FINline's operators cannot change, such as a
   regulator's or an auditor's system.
5. Rotate the fingerprint key once a year and after any suspected leak. Remove an old version only when the timer
   job reports no rows left on it (README).
6. Two people needed to read or change any key; every use logged by Vault.

### 8.4 Independent penetration test (proposal)

- **When:** before the first real person's data; then once a year; and after any large change.
- **Who:** a tester with no part in building FINline, under a written scope.
- **Scope:** the HTTP interface, the lender console, the borrower app, the phone-menu gateway path, the connector
  a lender runs, the onboarding live check (it calls addresses lenders give), Vault and the database, and the
  hosting.
- **Then:** every critical and high finding fixed and retested before go-live. A short summary goes to the council
  and the observers.
- The sandbox directive asks for an INSA certificate or clearance, or one from another appropriate authority
  (FS/01/2026 Art. 22.2.2, as `docs/sandbox/README.md` states it). Ask INSA what it needs, and plan the test so its
  results serve both.

### 8.5 ISO/IEC 27001 path (proposal)

ISO/IEC 27001:2022, "Information security, cybersecurity and privacy protection - Information security management
systems - Requirements", edition 3.0, published 2022-10-25, with Amendment 1:2024 ("Climate action changes"),
published 2024-02-23 (IEC webstore). It "specifies the requirements for establishing, implementing, maintaining
and continually improving" an information security management system, and excluding any requirement in Clauses
4 to 10 is not acceptable when claiming conformity (same source).

| Stage | When | What |
| --- | --- | --- |
| 0. Start | Before the pilot | Name an owner. Set the scope: the FINline service, its hosting, its keys and its staff. List assets. First risk assessment. Basic policies: access, keys, incidents, suppliers, backups |
| 1. Run it | During the pilot | Choose controls and write the Statement of Applicability. Train staff. Log incidents. First internal audit and management review |
| 2. Certify | Before national use | Audit by an outside certification body. Which bodies certify in Ethiopia, and at what cost: not verified |

### 8.6 Incidents and continuity (proposal)

- A written incident plan. In the sandbox, report to the National Bank within 24 hours (FS/01/2026 Art. 18, as
  `docs/sandbox/README.md` and `docs/sandbox/04-test-plan.md` state it). Under the data protection law, notify the Authority within 72 hours
  and the people affected within 72 hours (Art. 43(1), 44(1)), unless an exception in Art. 44(3) applies.
- The timer job already exits with an error if the audit chain is broken (`jobs.py: main`), so an alarm can be
  raised. Wire that alarm to a person on call.
- Two sites in Ethiopia (`docs/AT_SCALE.md`). Backups tested by restoring them; the law asks for "the ability to
  restore the availability and access to personal data in a timely manner" (Art. 17(4)(c)) and "a process for
  regularly testing" the measures (Art. 17(4)(d)).
- A written plan for lenders to work without FINline during an outage. The score only advises, so they can
  (`docs/AT_SCALE.md`).

## Sources

Read on 30 November 2026 unless noted.

- Personal Data Protection Proclamation No. 1321/2024, Federal Negarit Gazette, 30th Year No. 35, 24 July 2024,
  English text, from the Ethiopian Communications Authority's site:
  https://www.eca.et/wp-content/uploads/2025/10/personal_data_protection_proclamation_No_1321_2024.pdf
  (listed at https://www.eca.et/resources/). Articles cited: 2, 9, 11, 17, 22, 24, 33, 35, 40, 43, 44, 46 to 49, 58.
- National Bank of Ethiopia, "National Digital Payments Strategy 2026-2030", marked DRAFT, Action 14 (printed pages
  34, 35 and 93):
  https://nbe.gov.et/wp-content/uploads/2025/12/NATIONAL_DIGITAL_PAYMENT_STRATEGY_2026-2030_Draft_Document.pdf
- IEC webstore, ISO/IEC 27001:2022: https://webstore.iec.ch/en/publication/79694 ; Amendment 1:2024:
  https://webstore.iec.ch/en/publication/92579 . (ISO's own page, https://www.iso.org/standard/27001, refused an
  automated read.)
- This repository's code and docs, read on 30 November 2026.
- FS/01/2026 Articles 18, 22.2.2 and 25.11, and FCP/01/2020 Art. 5.3.8, CRB/02/2019 Art. 9.2: cited as
  `docs/sandbox/` and `docs/ETHIOPIA.md` state them. We did not reread those texts today.
