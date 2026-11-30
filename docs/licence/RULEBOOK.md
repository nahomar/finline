# FINline rulebook: what a lender agrees to

Draft of 30 November 2026. Part of the licence readiness pack (`docs/licence/README.md`).

These are the rules a lender would accept to join FINline. The National Bank's draft strategy says a framework for
a private credit bureau "will establish the rules for participation and data contribution" (Action 14; source at
the end). This is our first draft of those rules.

How to read it:

- **Code** means the rule is enforced by the code today. The file and function are named. The code was read on
  30 November 2026 (version 0.22.0) while it was being changed; check again before use.
- **README** means the rule is written in the README's "Rules the code enforces" but the code cannot fully check it.
- **Proposal** means the rule is ours and is not in the code. No lender, lawyer or regulator has agreed to it.

No lender has signed this. All lenders in the demo are made up.

## 1. Who may join

| # | Rule | Source |
| --- | --- | --- |
| 1.1 | Banks, microfinance institutions, SACCOs, digital lenders, leasing companies and other lenders may ask to join. Each sends the paper that lets it lend: a National Bank licence, or for a SACCO its registration from the cooperative authority (federal or regional). A digital lender may send the licence of the bank or microfinance institution whose loans it offers | Code: `onboarding.py: KINDS`, `documents_for` |
| 1.2 | Each also names who answers for data protection and who runs the connection | Code: `onboarding.py: CONTACT_DOCUMENTS`, `Onboarding.submit_documents` |
| 1.3 | The path has five stages: request, documents, test area, conformance, live. A test key works only with the five made-up test people | Code: `onboarding.py: STAGES`, `TEST_FINS`, `Onboarding.submit_documents` |
| 1.4 | The lender passes conformance with a sample file in its own layout, or with its live HTTPS address. A live address is called for the five test people; it must be on the public internet, answer each person within 5 seconds and the whole check within 20 seconds | Code: `onboarding.py: check_file`, `check_live`, `Onboarding.run_conformance`, `Onboarding.run_live_check` |
| 1.5 | A lender that passed with a file must still give the address of the FINline connector running in its own building. FINline never holds the file | Code: `onboarding.py: Onboarding._live_step`, `Onboarding.switch_on` (refuses without a checked connection); `config.py: Settings.from_env` |
| 1.6 | **FINline staff switch a lender on.** Only after its checks passed and its connection was checked, and only when a staff member states that they checked the licence or registration with its issuer. The switch-on, who did it and the note go into the audit trail | Code: `api.py: admin_switch_on` (refuses unless `licence_checked`), `onboarding.py: Onboarding.switch_on` |
| 1.7 | The check with the issuer is done by a person. The code records only that staff said they did it | Proposal: write down how staff check a licence (whom they call, what they keep as proof) |
| 1.8 | Staff may refuse to switch a lender on. They must say why, so the lender can put it right | Code: `onboarding.py: Onboarding.refuse`; `api.py: admin_refuse` |
| 1.9 | On switch-on the lender gets an id and one manager key, shown once. If someone else collected it, FINline switches every key off and issues a new one | Code: `onboarding.py: Onboarding.collect_key`, `Onboarding.new_key` |
| 1.10 | Before joining, a lender signs this rulebook, a data protection agreement (section 12) and the price terms (section 10) | Proposal |

**Mismatch found, and fixed on 30 November 2026:** the onboarding help text said a lender goes live as soon as its
checks pass, and that every consent ends within 30 days. It now says staff check the licence and switch the lender
on, and that a repeat-borrowing consent can run up to 6 months (`onboarding.py: ANSWERS`).

## 2. Ask only if you answer

| # | Rule | Source |
| --- | --- | --- |
| 2.1 | A lender can ask about a person only if it also answers requests | Code: `service.py: FinlineService._require_member` |
| 2.2 | A lender sends the list of people it holds loans for, as Fayda numbers that become fingerprints on arrival, up to 50,000 per call, and removes people whose loans have gone. It is asked about a person only if its list names them. A lender with no list is never asked | Code: `service.py: FinlineService.publish_directory`, `FinlineService._collect`; `api.py: publish_directory` (manager key) |
| 2.3 | Every loan a lender sends is labelled with its own id, whatever its answer says | Code: `connectors.py: HttpLender.fetch` |
| 2.4 | A lender answers only from its own loan records, never with data it obtained from the National Bank's Credit Reference System (CRB/02/2019 Art. 7.12, as `docs/ETHIOPIA.md` states it) | README. The code cannot tell where a lender's data came from |
| 2.5 | A lender still checks the National Bank's Credit Reference System before every loan. FINline adds to that check; it does not replace it (CRB/02/2019 Art. 8.1, as `docs/ETHIOPIA.md` states it) | README; `onboarding.py: ANSWERS["bureau"]` |
| 2.6 | A lender keeps its customer list up to date at least once a month | Proposal |

## 3. How a lender answers

| # | Rule | Source |
| --- | --- | --- |
| 3.1 | One row per instalment: Fayda number, loan id, amount lent, date given, due date, instalment amount, date paid. Optional: balance, limit, status | README ("A lender's daily file"); `importer.py` |
| 3.2 | A status word that could mean two things (such as "Settled") is never guessed. The lender says what it means | README; `importer.py` |
| 3.3 | A loan restructured, settled for less, written off or sent to collections is never shown as repaid in full | README |
| 3.4 | A live connection uses HTTPS | Code: `connectors.py: HttpLender.__init__` |
| 3.5 | All lenders are asked at once. A lender that has not answered within 8 seconds counts as not reached for that check, and is asked again later | Code: `service.py: FinlineService.FETCH_SECONDS`, `FinlineService._collect`, `FinlineService.retry_missed` |
| 3.6 | Each lender's answer rate and speed are measured over 30 days | Code: `monitor.py: lender_answers` |
| 3.7 | A lender with 10 or more disputes, more than 20% of them corrected, is marked "review this lender's data" | Code: `monitor.py: lender_quality` |
| 3.8 | A lender answers at least 80% of questions in time each month, and keeps its connection up at least 99% of each month | Proposal. The 80% bar is in the code only as a condition for being paid (section 10) |
| 3.9 | A lender marked under 3.7 must check its data and report what it fixed within 30 days | Proposal |

## 4. Consent

| # | Rule | Source |
| --- | --- | --- |
| 4.1 | No check without an active consent from that person for that lender | Code: `service.py: FinlineService._usable_consent` |
| 4.2 | Only the person approves: on the phone menu or on their own signed-in page. A lender's system cannot send the person's code | Code: `api.py: confirm` (refused outside demo mode), `me_confirm`, `ussd` |
| 4.3 | A consent names one lender and one purpose. The purpose cannot be empty | Code: `consent.py: ConsentStore.start` |
| 4.4 | An application consent lasts at most 30 days and allows at most 3 checks | Code: `consent.py: MAX_CONSENT_DAYS`, `MAX_DAYS`; `service.py: FinlineService.MAX_CHECKS_PER_CONSENT`, `FinlineService.check` |
| 4.5 | A repeat-borrowing consent lasts at most 183 days, allows at most 4 checks in any 30 days and 24 in all, and may be asked for only by a lender whose customer list names the person. A lock stops it at once. A lawyer must confirm it meets CRB/02/2019 Art. 7.1 before real use (README) | Code: `consent.py: REPEAT_MAX_DAYS`, `REPEAT_CHECKS_PER_30_DAYS`, `REPEAT_MAX_CHECKS`; `service.py: FinlineService.request_consent`, `FinlineService.check` |
| 4.6 | An alert consent is separate, lasts at most 365 days, gives yes/no alerts at most once a day, never a score or a loan. It is off for real people until a lawyer confirms it. Alerts are for looking after a loan, never for unsolicited offers of credit (FCP/01/2020 Art. 5.3.8, as `docs/ETHIOPIA.md` states it) | Code: `consent.py: MAX_DAYS`; `service.py: FinlineService.ALERT_CONSENTS`, `FinlineService.alert_check`; `config.py` (`FINLINE_ALERT_CONSENTS`) |
| 4.7 | A consent states how far back the history goes: 6 to 60 months, 36 unless the lender asks otherwise. Loans finished before that are left out; a debt still owed always counts | Code: `consent.py: HISTORY_MONTHS`; `consent_record.py: in_window`; `service.py: FinlineService._run_check` |
| 4.8 | Fayda fills in the lender's form only with the details the consent names (name, date of birth, sex, address, phone number), only for an application consent, given once | Code: `consent.py: IDENTITY_FIELDS`, `ConsentStore.start`; `identity_share.py: IdentityShares.take` |
| 4.9 | The person can withdraw any consent. Fayda details not yet collected are deleted at once | Code: `service.py: FinlineService.withdraw_consent`; `identity_share.py: IdentityShares.drop` |
| 4.10 | A locked record cannot be asked about at all | Code: `service.py: FinlineService.request_consent` |
| 4.11 | At most 5 consent requests to one person per hour, across all lenders. At most 2,000 checks per lender per hour | Code: `service.py: FinlineService.MAX_REQUESTS_PER_PERSON_PER_HOUR`, `MAX_CHECKS_PER_LENDER_PER_HOUR` |
| 4.12 | A lender asks for consent only when the person has applied for a loan, or for a repeat or alert consent it is allowed to ask for | Proposal. The code cannot tell whether a real application exists |
| 4.13 | A lender keeps the signed consent record with its loan file | Proposal; `docs/CONSENT.md` describes the record |

The data protection law sets conditions for consent. We read them in the Proclamation itself: consent given
"prior to the commencement of the processing" (Art. 8(1)); "free, informed, specific, clear" with "an active
action" (Art. 8(2)); withdrawal "at any time", with information about withdrawal given first (Art. 8(3)); the
controller bears "the burden of proof" that consent was given, and a consent request "cannot be bundled with other
terms and conditions" (Art. 8(5)). Whether a Fayda one-time code meets the National Bank's "written and signed off"
rule (CRB/02/2019 Art. 7.1) is still a question for a lawyer (`docs/ETHIOPIA.md`).

## 5. People at the lender

| # | Rule | Source |
| --- | --- | --- |
| 5.1 | Each staff member signs in with their own account, officer or manager, never a shared key. Passwords at least 10 characters, kept only as scrypt hashes. Five wrong tries lock an account for 15 minutes. Sessions last 8 hours | Code: `staff.py: Staff.login`, `MIN_PASSWORD`, `MAX_FAILS`, `LOCK_MINUTES`, `SESSION_HOURS` |
| 5.2 | A lender keeps at least one active manager. A person switched off is signed out at once | Code: `staff.py: Staff.set_active` |
| 5.3 | Every check records which staff member ran it | Code: `service.py: FinlineService.check`; `api.py: run_check` |
| 5.4 | Staff with 5 or more refused checks in 30 days are listed for review | Code: `monitor.py: staff_review` |
| 5.5 | The lender reviews every listed staff member within 10 working days and tells FINline what it found | Proposal |
| 5.6 | Two-factor sign-in for every manager before real use | Proposal (README: not built) |

## 6. After a check

| # | Rule | Source |
| --- | --- | --- |
| 6.1 | The score, the default rate and the suggested limit are advice. Warnings never change a score and never refuse anyone. The lender's own staff decide | README; `limits.py`; `calibration.py` |
| 6.2 | The lender records its decision, once per consent | Code: `service.py: FinlineService.record_decision` |
| 6.3 | If it refuses, it gets the notice text with the reasons that lowered the score, and sends it to the person by text message. FINline cannot send it: it holds no phone numbers | Code: `api.py: record_decision`; `i18n.py: refusal_notice` |
| 6.4 | The lender sends the refusal notice within 2 working days | Proposal |
| 6.5 | A refused person can ask for a person at the lender to review the decision. It becomes a case the lender answers within 10 working days, in writing (FCP/01/2020 Art. 5.5.3, as `docs/ETHIOPIA.md` states it) | Code: `api.py: me_ask_review`; `cases.py: ROUTES["human_review"]`; `deadlines.py: DEFAULT_WORKING_DAYS` |
| 6.6 | A lender uses what it learned in a check only for the purpose named in the consent | Proposal; README rule on purpose |

The Proclamation gives every person the right "not to be subject to a decision based solely on automated
processing", "to obtain human intervention" and "to express his views" (Art. 31(1)), with exceptions such as a
contract or explicit consent (Art. 31(2)). Rules 6.1 and 6.5 are how FINline meets this. A lawyer should confirm.

## 7. Disputes and complaints

| # | Rule | Source |
| --- | --- | --- |
| 7.1 | A person can dispute an entry from their own page, with a reason | Code: `service.py: FinlineService.dispute`; `consent.py: DISPUTE_REASONS` |
| 7.2 | The lender answers within 5 working days, "corrected" or "upheld", with a written answer (CRB/02/2019 Art. 9.2, as `docs/ETHIOPIA.md` states it). Working days skip Ethiopian public holidays | Code: `deadlines.py: WORKING_DAYS`; `consent.py: ConsentStore.disputes_for_lender`, `ConsentStore.answer_dispute` |
| 7.3 | While a dispute is open, the entry is left out of every score | Code: `policy.py: apply`; `service.py: FinlineService._run_check` |
| 7.4 | A dispute for identity theft also sets a fraud alert | Code: `service.py: FinlineService.dispute` |
| 7.5 | A lender that misses the 5 days: the dispute shows as overdue. Nothing else happens in the code | Code: `consent.py: ConsentStore.disputes_for_lender` (`overdue`) |
| 7.6 | An overdue dispute goes to FINline staff the next working day. A lender with more than 5% of its disputes overdue in a month is reported to the governance body | Proposal |
| 7.7 | When a lender corrects an entry, FINline tells every other lender that checked the person in the year before the dispute was opened, naming that lender's own consents, never the Fayda number (Proclamation Art. 27(2)). The lender corrects any copy it keeps (Art. 27(3)) | Code: `consent.py: ConsentStore._tell_of_correction`; `GET /v1/lender/corrections`; console, Disputes page |
| 7.8 | A person can complain about FINline or a lender and gets a case number and an answer-by date. Complaints are answered in writing within 10 working days (FCP/01/2020 Art. 5.5.3, as `docs/ETHIOPIA.md` states it) | Code: `api.py: me_complaint`; `cases.py: ROUTES` |
| 7.9 | A lender sees and changes only its own cases | Code: `api.py: case_scope` |
| 7.10 | Every notice to a person names their right to complain to the Ethiopian Communications Authority. The Authority decides within 21 days; its decision can be appealed to the Federal High Court within 60 days (Proclamation Art. 58) | Proposal for the notice. The law we read |

## 8. Fraud reports, locks and alerts

| # | Rule | Source |
| --- | --- | --- |
| 8.1 | A lender may report a person for fraud, and must say what happened | Code: `service.py: FinlineService.report_fraud` |
| 8.2 | Anyone linked to a reported person through shared phones is flagged. A flag never changes a score and never refuses anyone | Code: `network.py: Network.signals`; README |
| 8.3 | A person flagged wrongly can open a case; a person reviews it | Code: `cases.py: ROUTES["wrongly_flagged"]` |
| 8.4 | A fraud report lapses after 2 years unless the lender confirms it, and is removed at once when the review finds it wrong | Proposal. Today a report never lapses (`docs/licence/DATA_RETENTION.md`) |
| 8.5 | A lender registers its branch and agent phones, so honest customers using them are not flagged | Code: `network.py: Network.register_shared_point`; `api.py: shared_point` |
| 8.6 | A person can lock their record or set a fraud alert. Unlocking takes 24 hours; for 7 days after, every check warns the lender. A lender that gets such a warning confirms the person another way before lending | Code: `consent.py: UNLOCK_WAIT_HOURS`, `RECENT_UNLOCK_DAYS`; `service.py: FinlineService._run_check`. The duty to confirm: proposal |

## 9. Forbearance and learning approvals

| # | Rule | Source |
| --- | --- | --- |
| 9.1 | A lender may declare a forbearance period only for its own loans | Code: `service.py: FinlineService.declare_forbearance`; `api.py: declare_forbearance` (manager) |
| 9.2 | A period for every lender changes everyone's score, so only FINline staff may declare one | Code: same; operator key |
| 9.3 | FINline declares a period for every lender only on the governance body's advice, or when a public body declares an emergency | Proposal (`docs/AT_SCALE.md` calls this a policy question) |
| 9.4 | "Approve anyway for learning" is off unless a lender agrees in writing. At most 10% of weak-band applicants in the FINline group, picked by a keyed hash. The score never changes | Code: `pilot.py`; `config.py` (`FINLINE_EXPLORE_SHARE`, `FINLINE_EXPLORE_LENDERS`) |

## 10. Fees

The price rules below are in the code since 30 November 2026 (`billing.py`). The code says they are "the prices
proposed in the KAMA application" and "not agreed with any lender yet".

| # | Rule | Source |
| --- | --- | --- |
| 10.1 | The asking lender pays per check: 0.5% of the loan being considered, at least 10 birr and at most 1,000 birr | Code: `billing.py: RATE`, `MIN_PRICE`, `MAX_PRICE`, `price_for` |
| 10.2 | A check that does not say the loan size costs 1,000 birr, so leaving it out never pays less | Code: `billing.py: NO_AMOUNT_PRICE`, `price_for` |
| 10.3 | 40% of each fee is shared by the lenders whose records answered | Code: `billing.py: ANSWERER_SHARE`, `statement` |
| 10.4 | A lender earns its share for a month only if at least 80% of the questions sent to it that month were answered in time. A share not earned is not paid to anyone else; every statement shows it | Code: `billing.py: MIN_ANSWER_RATE`, `statement` |
| 10.5 | Each lender's manager sees its monthly statement: checks made, fees owed, questions answered, answer rate, earned, withheld, net to pay | Code: `api.py: billing_statement`; `billing.py: statement` |
| 10.6 | A person's own view of their record is always free (CRB/02/2019 Art. 4.4.2 and FCP/01/2020 Art. 5.4.9, as `docs/ETHIOPIA.md` states them) | README; `docs/ETHIOPIA.md` |
| 10.7 | Statements are issued by the 5th working day of the next month and paid within 30 days. Prices change only with 60 days' notice and the governance body's agreement | Proposal. Invoices, payment terms and tax are not in the code |

The monthly statement is built from the audit trail (`billing.py: statement`). If the trail were cut to 30 days
mid-month, the bill would be wrong (`docs/licence/DATA_RETENTION.md`, section 6).

## 11. Switching a lender off

| # | Rule | Source |
| --- | --- | --- |
| 11.1 | FINline staff can switch a member off, with a written reason. Every key it holds stops at once; it is no longer asked and can no longer ask | Code: `onboarding.py: Onboarding.switch_off`; `api.py: admin_switch_off`, `sync_members`; `service.py: FinlineService._require_member` |
| 11.2 | The switch-off, who did it and the reason go into the audit trail | Code: `api.py: admin_switch_off` |
| 11.3 | Switching a member off also switches off its staff console accounts and ends their sessions at once | Code: `api.py: admin_switch_off`. **Proposal:** let a manager back in, read-only, to answer open disputes and cases and see bills, for 60 days |
| 11.4 | When a member is switched off, its loans stop counting in every score, good or bad | Code: `api.py: sync_members`. **Proposal:** the governance body decides whether a switched-off member must keep answering for a set time, so people do not lose a good record |
| 11.5 | Grounds for switch-off. The code accepts any written reason. Our proposed list: the licence or registration is withdrawn; the lender answers with data from the National Bank's Credit Reference System; it asks without a real application; it uses alerts for offers of credit; it misses the dispute deadline again and again (rule 7.6); its answer rate stays under 80% for 3 months in a row; its data is marked for review (rule 3.7) and not fixed; it does not tell FINline of a security breach within 24 hours; it does not pay | Proposal |
| 11.6 | Except when people are at risk, FINline gives the member written notice and 21 days to reply before switching it off. This copies the 21 days the Authority must give before cancelling a data protection registration (Proclamation Art. 38(2)) | Proposal |
| 11.7 | A member may appeal a switch-off to the governance body (`docs/licence/GOVERNANCE.md`) | Proposal |
| 11.8 | Staff can switch every key of a member off and issue a new one, for a key that may be stolen | Code: `onboarding.py: Onboarding.new_key`; `api.py: admin_new_key` |

## 12. Data protection duties

| # | Rule | Source |
| --- | --- | --- |
| 12.1 | Each lender is registered with the Ethiopian Communications Authority. The law says a data controller or processor "shall be registered with the Authority" to process personal data (Proclamation Art. 33(1)); a certificate lasts two years (Art. 35(2)) | Proposal as a joining condition. The law we read |
| 12.2 | Each lender names a data protection contact. FINline already asks for one | Code: `onboarding.py: CONTACT_DOCUMENTS` |
| 12.3 | A lender tells FINline of any breach that touches FINline data within 24 hours, so FINline can tell the Authority within 72 hours (Proclamation Art. 43(1)) and the people affected within 72 hours (Art. 44(1)) | Proposal for the 24 hours. The law we read for the 72 |
| 12.4 | FINline and each lender sign an agreement that says who is the data controller for what, and who answers people's requests. If they decide purposes together, the law calls them joint controllers, who "shall determine in their contracts their responsibilities" (Art. 51) | Proposal. Who is controller is a question for a lawyer |
| 12.5 | Data stays on servers in Ethiopia (Proclamation Art. 22(1)) | Proposal as a joining condition; hosting not set up |

## 13. Changing these rules

| # | Rule | Source |
| --- | --- | --- |
| 13.1 | Rules change only with the governance body's agreement and 60 days' notice to members, except to meet a new law or a regulator's order | Proposal |
| 13.2 | A rule in the README's "Rules the code enforces" changes only with the owner's agreement (CLAUDE.md) | README; CLAUDE.md |
| 13.3 | FINline publishes this rulebook, the record format and the consent record format | Proposal (`docs/AT_SCALE.md` asks for this) |

## Sources

Read on 30 November 2026 unless noted.

- National Bank of Ethiopia, "National Digital Payments Strategy 2026-2030", marked DRAFT, Action 14 (printed pages
  34 and 35) and its targets (printed page 93):
  https://nbe.gov.et/wp-content/uploads/2025/12/NATIONAL_DIGITAL_PAYMENT_STRATEGY_2026-2030_Draft_Document.pdf
- Personal Data Protection Proclamation No. 1321/2024, Federal Negarit Gazette, 30th Year No. 35, 24 July 2024,
  English text, from the Ethiopian Communications Authority's site:
  https://www.eca.et/wp-content/uploads/2025/10/personal_data_protection_proclamation_No_1321_2024.pdf
  (listed at https://www.eca.et/resources/). Articles cited: 8, 27, 31, 33, 35, 38, 43, 44, 51, 58.
- This repository's code and README, read on 30 November 2026.
- CRB/02/2019 and FCP/01/2020: cited as `docs/ETHIOPIA.md` states them (that file says both were read in full on
  28 November 2026). We did not reread them today.
