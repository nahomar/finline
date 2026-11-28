# Test plan for FINline (Art. 10.1)

Draft of 28 November 2026. Submitted after admission (Art. 10.1). The National Bank may comment on it
(Art. 10.2) and decides within 30 working days (Art. 10.3).

- Everything in [square brackets] must be supplied by the lead applicant or the founder.
- Numbers marked "proposed" are our suggestion. They must be agreed with the lead applicant and accepted by
  the National Bank.
- The name "FINline" does not use the "Fayda" brand. A trademark search in Ethiopia is still to be done.

## The test at a glance

| Item | Proposed |
| --- | --- |
| Participants | [Lead applicant name] (lead applicant, lender) and [Technology partner name] (technology partner) |
| Lenders in the test | One: [Lead applicant name]. It both asks for records and answers for its own |
| Borrowers | At most 1,000 consenting adults, both groups together |
| Checks | At most 300 a month |
| Duration | Nine months, within the 12-month limit (Art. 12.1) |
| Start | Within 30 days of the Testing Approval Letter (Art. 12.2): [Start date] |
| Loans | Made only by [Lead applicant name], under its own products and credit policy |
| FINline's role | Advice to the lender's staff. It makes no loans, holds no money and refuses no one |

## Pre-test conditions

The first borrower is enrolled only when all of these hold. The Admission Letter may add more (Art. 2.2).

| No. | Condition | Owner | Status today |
| --- | --- | --- | --- |
| P1 | Legal review done; consent texts approved by counsel | [Founder name], [Lead applicant's legal officer] | Not done |
| P2 | Registration under the data protection law with the Ethiopian Communications Authority | [Technology partner name] | Not done |
| P3 | Trademark search for the name "FINline" in Ethiopia | [Founder name] | Not done |
| P4 | Real Fayda connection tested in Fayda's test area with partner credentials, then switched on (`FINLINE_IDENTITY=fayda`) | [Technology partner name] | Written; tested only against a fake Fayda |
| P5 | Hosting in Ethiopia behind an HTTPS proxy; fingerprint key in a vault (`FINLINE_VAULT_ADDR`); a managed database with backups | [Technology partner name] | Supported by the code, including PostgreSQL; not set up |
| P6 | Back-test on [Lead applicant name]'s past loans, with names removed. Decides which model is shown | Both | Not done; no lender data yet |
| P7 | Independent security test, with serious findings fixed | [Technology partner name], [Security tester] | Not done |
| P8 | A way for borrowers to approve on their own phone: the basic-phone menu through [Telecom operator or gateway], or the borrower's own signed-in page, or both | [Technology partner name] | Menu built; not connected to an operator. Fewer than one in four people has a smartphone (`docs/ETHIOPIA.md`) |
| P9 | Information sheet, consent form and messages in [languages], checked by native speakers | [Founder name] | English drafted here. Amharic in the product is a draft. Afaan Oromoo, Tigrinya and Somali are machine drafts awaiting native speakers |
| P10 | Product changes needed by this plan (list below) built and tested | [Technology partner name] | Built in version 0.12; settings to be applied on the test server |
| P11 | Branch staff trained on the test, consent and complaints | [Lead applicant name] | Not started |
| P12 | Compensation arrangement in place (section 10.1.6) | Both | Not agreed |
| P13 | Joint agreement signed (Art. 9.2) | Both | Not drafted |

Product changes needed by this plan (P10). All four were built in version 0.12 (28 November 2026), each with a
test. On the test server they are switched on with settings:

1. **Complaint clock.** Every complaint and human review must be answered within 10 working days (Art. 16.2;
   FCP/01/2020 Art. 5.5.3), and every disputed record within 5 (CRB/02/2019 Art. 9.2). This is the product's
   standing rule, not a setting. Working days skip weekends and Ethiopia's public holidays; holidays that move each
   year are listed in `FINLINE_HOLIDAYS`.
2. **A general complaint kind.** A borrower can complain about FINline or about a lender from their own
   page. Each complaint gets a case number and an answer-by date, and goes to the right queue.
3. **Cap on checks.** `FINLINE_MAX_CHECKS_30_DAYS=300` stops checks once a lender reaches 300 in 30 days.
   Separately, one consent allows at most three checks.
4. **Enrolment cap.** `FINLINE_MAX_PEOPLE_PER_LENDER=1000` stops new consent requests once 1,000 people
   have taken part with the lender. People already taking part can continue.
5. **Group loans and guarantors** (built in version 0.11, tested with stand-ins only). Needed only if [Lead applicant name]
   lends to groups. If they are not finished and back-tested before the start, the test covers individual
   loans only.

## 10.1.1 The innovation to be tested, and the rules involved

### What is tested

FINline, version [version at start of test]. With a borrower's consent, given by a Fayda one-time code on
the borrower's own phone, it asks [Lead applicant name]'s records and returns a score from 0 to 100, up to
three reasons, and the loans open there. The loan officer sees it as advice. The officer decides under
[Lead applicant name]'s credit policy.

| In scope | Out of scope in this test |
| --- | --- |
| Consent through a Fayda code on the borrower's phone | Any lender other than [Lead applicant name] |
| The record from [Lead applicant name]'s loans | Lending, holding money or taking deposits by FINline (Art. 25.11) |
| Score 0 to 100 with reasons; the points table shown, the fitted scorecard silent (or the reverse, if the back-test favours it) | The 28-fact boosted model (off) |
| Risk signals: several new loans, loans open elsewhere, a recent unlock | Learning approvals (off) |
| The borrower's own page: score, reasons, who looked, consents with withdraw | Signed record for the Fayda wallet (built in version 0.11, tested with stand-ins only) |
| Disputes, lock, fraud alert | "Sign in with Fayda" through eSignet (built in version 0.11, tested with stand-ins only) |
| Refusal notice; human review of a refusal | Cash-flow view (built in version 0.11, tested with stand-ins only) |
| Case tracking for complaints | Default rate per score and suggested loan limit (built in version 0.11, tested with stand-ins only) |
| Random assignment and the four pilot measures | Public advertising |
| Device and phone links, only if the legal review clears the wording (P1) | |

Anything in the right-hand column enters the test only with the National Bank's prior written approval
(Art. 25.6, Art. 25.7). A second answering lender would be the most useful addition, because carrying a
record between lenders is FINline's real job. One lender cannot test that.

### Rules to be evaluated during the test

- Whether a consent-based exchange of repayment records needs a licence or authorisation, and which.
- Customer confidentiality when a lender's records are used, with consent, for a check.
- Consent under the data protection law: specific, provable, kept in Ethiopia.
- Consumer protection in the directive: written disclosure and consent (Art. 15.1), plain terms (Art. 15.4),
  balanced risk statements (Art. 15.5), complaints within 10 working days (Art. 16.2).

### Requests for regulatory support (Art. 11)

- **Rule waivers or modifications (Art. 11.2.1).** None requested at this stage. [Confirm after the legal
  review.]
- **Tailored guidance (Art. 11.2.2).** We ask for guidance on:
  1. Which licence or authorisation would apply after a successful test.
  2. Whether a lender may let its repayment records be used for another lender's check on the customer's
     consent alone.
  3. Whether approval by code on the borrower's phone counts as "explicit written consent" (Art. 15.1), or
     whether a signed form is needed. This plan uses a signed form for taking part and a code for each check.
  4. Coordination with the National ID Program (partner access, use of the name "Fayda") and with the
     Ethiopian Communications Authority (data protection).
  5. How long test records must be kept, given Art. 17.1 and the data protection law.
  6. What INSA or other clearance is expected at exit (Art. 22.2.2).

These rules keep applying whatever support is given: fit and proper requirements; AML/CFT and
counter-proliferation; consumer protection, data privacy and cybersecurity laws; and licensing after the
test (Art. 11.3).

## 10.1.2 Objectives, duration, method and measures

### Objectives

| No. | Objective |
| --- | --- |
| O1 | Show that consent through Fayda works for real borrowers at a real lender |
| O2 | Check the score on Ethiopian loans: first on past loans, then on first instalments in the test |
| O3 | Measure the four pilot measures against a randomly assigned control group |
| O4 | Show that borrowers can use their rights, and that complaints are resolved in time |
| O5 | Show that the controls hold: no check without consent, no loan history stored, incidents reported in time |
| O6 | Give the National Bank evidence for its decision on licensing (Art. 23) |

### Duration and phases (proposed)

| Phase | Months | What happens | Limit |
| --- | --- | --- | --- |
| Before start | | Pre-test conditions; back-test on past loans (P6) | No borrowers |
| Phase 1 | 1 to 2 | First borrowers. Weekly internal review | At most 200 borrowers |
| Go or no-go | End of month 2 | Steering group decides on phase 2 and tells the National Bank in the monthly report | |
| Phase 2 | 3 to 6 | Enrolment up to the full cap | At most 1,000 borrowers in total |
| Phase 3 | 7 to 9 | No new borrowers. Follow first instalments. Close complaints. Assessment report, at least 30 working days before the end (Art. 20.1). Exit | |

### Method

- **Back-test before the start.** Score [Lead applicant name]'s past borrowers from their earlier loans, with
  names removed, and compare with whether they repaid later. Report the AUC and the default rate in each band,
  with ranges. This replaces the Nigerian figures the product shows today.
- **Random groups.** Each consenting borrower is placed in the FINline group or the control group by a keyed
  hash of their identity. Staff cannot choose. The same person always lands in the same group. In the
  FINline group the officer sees the score. In the control group the officer decides as usual.
- **Measures for both groups**, computed by the product's pilot tool (`GET /v1/pilot/metrics`).
- **Honest limits.** With at most 1,000 borrowers, only large differences in repayment can be detected.
  The test is first a test of safety and workability. The assessment report will give ranges, not just averages.

### Key performance indicators

| KPI | How it is measured | Proposed success criterion |
| --- | --- | --- |
| Checks made without an active consent | Audit trail | Zero |
| Audit trail integrity | Hourly full check of the trail | No unexplained change |
| Loan histories stored by FINline | Database review at each monthly report | None |
| Complaints resolved within 10 working days | Case tracker | All (Art. 16.2) |
| Incidents reported to the National Bank within 24 hours | Incident log | All (Art. 18) |
| Consents completed, as a share of consents started | Pilot tool | [Target agreed with the lead applicant] |
| Time from application to decision, both groups | Pilot tool | FINline group not slower than control [or a target] |
| Applicants with no bureau record who received a usable score | Pilot tool | Reported; [target] |
| Approval rate, both groups | Pilot tool | Reported, with ranges |
| First instalment paid on time, both groups | Pilot tool | FINline group not clearly worse than control |
| Score separation on past loans (AUC, default rate by band) | Back-test | Better than chance, with ranges; [threshold set by the lead applicant's credit risk team] |
| Disputes: number, share upheld, time to answer | Case tracker | Reported |
| Service available during branch hours | Monitoring | [Target] |

### Stop rules

The steering group pauses new checks and tells the National Bank within 24 hours if any of these happen:

- A check is made without an active consent.
- The audit trail check fails.
- Personal data is breached, or a breach is suspected.
- The monthly check cap or the borrower cap is exceeded.
- First-instalment repayment in the FINline group falls clearly below the control group at a monthly review.
- Complaints point to a systemic problem (Art. 18.2).

## 10.1.3 Control boundaries

| Boundary | Proposed limit | Why |
| --- | --- | --- |
| Type of consumer | Adults applying for [Loan products] at [Lead applicant name], with a Fayda number | People FINline can serve and the lender already serves |
| Where | At most three branches: [Branch names], in [City or region] | Staff can be trained and watched closely |
| Number of consumers | At most 1,000 in total, both groups; at most 200 in phase 1 | Small enough to manage (Art. 14.1); large enough to learn |
| Checks | At most 300 a month | Caps data movement and Fayda checks |
| Consent | One lender, one purpose (the loan application), 7 days, the product's default (the product allows up to 30) | Narrow use of data (Art. 25.2) |
| Requests per borrower | At most 5 consent requests an hour, as the code already enforces | Stops a phone being flooded |
| Loan size | Within [Lead applicant name]'s product limits; largest loan [Birr amount] | Set by the lender |
| Aggregate exposure | Loans decided in the FINline group: at most [Birr amount set by the lead applicant] | Limits the lender's risk |
| FINline's own exposure | None. No loans, no funds, no deposits | Art. 25.11 |
| Score use | Advice only. The officer decides. No automatic refusal | Product rule |
| Lenders | One. Any other only with prior approval | Art. 25.6, Art. 25.7 |
| Duration | Nine months | Within Art. 12.1 |

## 10.1.4 Consumer communication plan

### When and how borrowers hear from us

| Moment | What | Channel | Who |
| --- | --- | --- | --- |
| Before taking part | Information sheet and risk disclosure (sample A) | Paper, read aloud on request | Loan officer |
| Agreeing to take part | Signed consent form (sample B); a copy for the borrower | Paper | Loan officer |
| Each check | Menu prompt naming the lender and purpose, and the code warning (sample C) | Basic-phone menu or own page; Fayda sends the code | FINline and Fayda |
| After a refusal | Refusal notice with the reasons (sample C) | Text message or letter | [Lead applicant name] |
| A complaint | Case number at once; outcome in writing within 10 working days (sample D) | Text message, letter or own page | [Lead applicant name] |
| A change that adds to borrowers' obligations | Notice at least 10 working days ahead, and new consent | Text message or letter | [Lead applicant name] (Art. 15.6) |
| End of the test | Exit notice (sample E) | Text message or letter | [Lead applicant name] |

Rules for every message:

- Say that this is a test in the National Bank's sandbox and is not a licensed product (Art. 25.4, Art. 27.3).
- Give risks next to benefits (Art. 15.5). No claims of guaranteed approval (Art. 25.5).
- Plain, short sentences in the borrower's language (Art. 15.4).
- No public advertising. Branch materials are shared with the National Bank before use.
- FINline holds no phone numbers, so the lender sends text messages and letters.

### Sample A: information sheet and risk disclosure

> **A test of FINline at [Lead applicant name]**
>
> **What is this?**
> [Lead applicant name] is testing a new service called FINline. The National Bank of Ethiopia allows this
> test in its Regulatory Sandbox. This does not mean the National Bank has approved or licensed FINline.
> The test runs from [start date] to [end date].
>
> **What does FINline do?**
> With your permission, it looks at how you have repaid loans at [Lead applicant name]. It gives a score from
> 0 to 100 and the main reasons for it. Our loan officer uses it as advice. A person at [Lead applicant name]
> makes the decision, not the score.
>
> **Do I have to take part?**
> No. If you say no, we handle your application in the normal way. Saying no does not change our decision.
>
> **If you take part**
> - You are put by chance into one of two groups. In one group our officer sees your score. In the other the
>   officer does not. Staff cannot choose your group. Both groups follow our normal lending rules.
> - When we ask to see your record, Fayda sends a code to your phone. Only you enter it, on your own phone.
> - **Never tell this code to anyone. Our staff will never ask you for it, in person or by phone.**
> - Your permission is for [Lead applicant name] only, for this loan application only, and lasts 7 days.
>
> **What information is used**
> - Only your repayment facts: your loans, due dates, payments, and whether they were on time.
> - Never your gender, ethnicity, religion, contacts or where you live.
> - FINline does not keep a copy of your loan history. It does not store your Fayda number, only a coded
>   form of it.
> - It keeps a record that you agreed, and of who looked at your record and when.
> - [Only if device and phone links are used: It checks whether your phone is shared with many other people,
>   to stop fraud. It keeps only a coded form of your phone number and handset.]
>
> **Risks**
> - The score can be wrong. So far it has been tested on loans in other countries, not in Ethiopia. This test
>   is to check it.
> - A mistake in a loan record could lower your score. You can dispute it.
> - If the service fails, your decision may take longer. Our officer can still decide without it.
> - Any computer system can be attacked. We keep your data in Ethiopia and protect it, but no system is
>   perfectly safe.
>
> **Benefits**
> - A good repayment record can count in your favour.
> - You can see your own score, the reasons and who looked, free of charge: [how].
> - If you are refused, we tell you what lowered your score. You can ask for a person to look at the decision
>   again.
>
> **Your rights**
> - You can withdraw at any time: [how]. This does not affect your loans.
> - You can lock your record so no lender can ask to see it: choose 9 on the phone menu.
> - You can dispute anything in your record that is wrong.
> - You can complain free of charge. You get a case number at once. We answer in writing within 10 working
>   days.
> - Taking part costs you nothing.
>
> **If you are harmed by the test:** [compensation arrangement in plain words].
>
> **At the end of the test**
> We tell you in writing when the test ends. Your loans with [Lead applicant name] are not affected. We keep
> the test records for [retention period], as the law requires, and then delete them.
>
> **Questions or complaints:** [branch], [telephone], [hours]. FINline support: [contact].

### Sample B: consent form

> **Consent to take part in the FINline test**
>
> Name: [full name]
> Customer number at [Lead applicant name]: [customer number]
> Branch: [branch]
>
> Please tick each box you agree with.
>
> ☐ I received the information sheet in [language]. It was explained to me, or read to me.
> ☐ I understand this is a test in the National Bank of Ethiopia's Regulatory Sandbox. It is not a licensed
>   product.
> ☐ I agree to take part, and to be placed by chance in one of two groups.
> ☐ I understand that each check needs a code that only I enter on my own phone. I will not tell the code to
>   anyone.
> ☐ I know I can say no or withdraw at any time, and this does not change any decision on my loan.
>
> Optional, separate:
> ☐ [Only if the fairness check is run] I agree that my data, without my name or Fayda number, may be used to
>   check that the score is fair to all groups. Saying no here does not stop me taking part.
>
> Signature or thumbprint: ______________  Date: [date]
> Loan officer: [name], signature ______________
> Witness, if the form was read aloud: [name], signature ______________
>
> A copy of this form is given to the borrower. [Lead applicant name] keeps the original.

Do not write the Fayda number on paper forms. The lender's own customer number links the form to the borrower.

### Sample C: messages already in the product

On the basic-phone menu, when the lender asks (from `finline/i18n.py`):

> [Lead applicant name] asks to see your repayment record for: [purpose].
> 1. Agree
> 2. Refuse
> 9. Lock my record

Then: "Enter the 6-digit code sent to you by Fayda". Every consent message ends: "Never tell this code to
anyone who calls you. Bank staff will never call to ask for it." The consent message also says the service
"will also check whether this phone is shared with other people". Keep that sentence only if the legal review
clears device and phone links (P1).

Refusal notice, sent by the lender:

> [Lead applicant name] did not approve your loan application. The lender's own staff decided. Your repayment
> record was used and may be one of the reasons. What lowered your score: [reasons]. You can see your record
> for free, see who has looked, and dispute any entry that is wrong. You can also ask for a person at the
> lender to look at the decision again.

For the test, add one sentence: "This service is being tested in the National Bank of Ethiopia's Regulatory
Sandbox." These texts exist in English and draft Amharic. A native speaker must correct the Amharic.

### Sample D: complaint acknowledgement and outcome

> Your complaint is received. Your case number is [case number]. We will answer in writing by [date, 10
> working days later]. Use this number if you contact us again, at a branch, by phone or on the menu.

> Case [case number]. Outcome: [corrected / checked and found correct / other]. What we did: [short
> explanation]. If you are not satisfied: [next step, including how to reach the National Bank if it wishes
> this shown].

### Sample E: exit notice

> The FINline test at [Lead applicant name] ends on [date]. From then on, no lender can ask for your record
> through FINline. Your loans with [Lead applicant name] do not change. Any permission you gave has ended.
> Open complaints will still be answered. We keep test records for [retention period], as the law requires,
> and then delete them. Questions: [contact].

## 10.1.5 Risks and mitigations

Covers consumer harm, market integrity, financial stability, operational resilience, cybersecurity, fraud,
money laundering, information security and exit (Art. 13.1.1 to 13.1.5), and the items Art. 10.1.5 names:
data protection and cybersecurity, KYC and customer due diligence, and AML/CFT. For each: prevent, detect,
respond and recover (Art. 13.2).

| No. | Risk (Art.) | Scenario | Prevent | Detect, respond, recover | Owner |
| --- | --- | --- | --- | --- | --- |
| R1 | Consumer harm (13.1.1) | The score is wrong for Ethiopian borrowers and good borrowers are refused | Back-test on past loans first; advice only; reasons shown | Monthly comparison with control group; stop rule; refused borrowers can ask for human review | Steering group |
| R2 | Consumer harm (13.1.1) | A fraudster gets a borrower's code by phone | Only the borrower enters the code, on their own phone; a lender's system cannot send it; warning in every message | Fraud alert and lock for the borrower; unlocking waits 24 hours; checks warn for 7 days after an unlock; report within 24 hours (Art. 18.3) | [Lead applicant name] |
| R3 | Consumer harm (13.1.1) | A wrong entry in a loan record lowers a score | The lender's connection passes the product's conformance check (this checks the format, not the accuracy); the back-test shows gross errors | Dispute; the entry is left out while the dispute is open; answer in 10 working days | [Lead applicant name] |
| R4 | Consumer harm (13.1.1) | A borrower is pressured to take part | Voluntary; saying no has no effect; signed form with witness when read aloud | Complaints; spot checks by the compliance officer | [Lead applicant name] |
| R5 | Data privacy (13.1.1, 13.1.4) | Fayda numbers leak | Only keyed fingerprints stored; key in a vault (P5); hosting in Ethiopia | Audit trail; incident process; the key can be replaced with a new version | [Technology partner name] |
| R6 | Data privacy (13.1.4) | Data used beyond the test | Consent names one lender and one purpose; no other use without explicit consent (Art. 25.2) | Audit trail shows every check and its consent; monthly review | Both |
| R7 | Market integrity (13.1.2) | The test gives one lender an unfair advantage, or is used to avoid licensing | Time-bound; no exclusivity; the outcome feeds the licensing decision (Art. 23) | Reported in the assessment report | Steering group |
| R8 | Financial stability (13.1.3) | Over-lending based on the score | Small caps; exposure cap; lender's own credit policy decides | Monthly repayment review; stop rule | [Lead applicant name] |
| R9 | Operational resilience (13.1.3) | The service is down | The lender decides without the score; a managed database with backups (P5) | Health check; a lender that was down is retried; incident report if service to borrowers is affected (Art. 18.3) | [Technology partner name] |
| R10 | Cybersecurity (13.1.3) | Attack on the service | Independent security test (P7); HTTPS; lender keys held only as hashes; roles; rate limits; pinned software versions | Monitoring logs (Art. 14.2); staff who keep trying to look people up are listed for review; incident process | [Technology partner name] |
| R11 | Information security (13.1.4) | Someone alters the audit trail | Keyed hash chain on every entry | Hourly full check; the job exits with an error on any change, so the timer raises an alarm; report within 24 hours | [Technology partner name] |
| R12 | Fraud (13.1.3) | Fraud rings with many SIMs and phones | Signals for several new loans and shared phones (if cleared by P1) | Warnings to the officer; reports to the lender's fraud team; report within 24 hours (Art. 18.5) | [Lead applicant name] |
| R13 | KYC and customer due diligence (10.1.5) | Someone applies in another person's name | KYC stays with the lender's existing process. The Fayda code confirms consent; it does not replace KYC | Lender's normal checks; fraud alert | [Lead applicant name] |
| R14 | AML/CFT (10.1.5, 13.1.3) | The test is used to launder money | FINline moves no money. All money flows through the lender's existing controls (Art. 14.3) | Suspicions go to the lender's AML officer and to the National Bank within 24 hours (Art. 18.5) | [Lead applicant name] |
| R15 | Legal | The legal basis is wrong | Legal review and registration before the start (P1, P2) | Guidance from the National Bank (Art. 11.2.2) | [Founder name] |
| R16 | Language | Borrowers misunderstand the consent | Translations checked by native speakers (P9); read aloud on request | Complaints of type "consent problem"; review | [Lead applicant name] |
| R17 | Exit or wind-down (13.1.5) | The test ends suddenly | Loans stay with the lender; nothing to migrate | Exit plan (10.1.9) | Steering group |

The steering group reviews this register monthly and records changes (Art. 13.3, Art. 14.4).

## 10.1.6 Customer safeguards

### Compensation (Art. 15.8)

- Each participant is fully liable for loss or harm it causes (Art. 11.4). Both must keep resources to cover
  it (Art. 27.7).
- FINline holds no money, so direct financial loss is unlikely. Harm would come from a wrong decision, a
  fraud or a data breach.
- Arrangement: [compensation mechanism, for example insurance held by (party) or an amount set aside by
  (party): Birr (amount)]. [Which party pays for which kind of harm, as set in the joint agreement.]
- How a borrower claims: through the complaints process below. A claim is a complaint with a case number.

### Inquiries

At [Lead applicant name]'s test branches and call centre: [telephone], [hours]. FINline support for
technical questions: [contact]. Every inquiry that is a problem becomes a case.

### Complaints (Art. 16)

Built on the product's case tracker, which already gives every problem one case number across the phone menu,
the app, the counter and the call centre.

| Step | What happens | When |
| --- | --- | --- |
| 1 | A borrower complains at a branch, by phone, on the menu or on their own page. Free of charge (Art. 16.1) | Any time |
| 2 | A case opens with a unique 10-character case number (Art. 16.3). The borrower gets it at once (sample D) | Same day |
| 3 | The case is routed: a record dispute or human review to [Lead applicant name]; a consent or technical problem to FINline support; a wrong fraud flag to a person for review | Same day |
| 4 | Every note and channel is recorded on the case | Throughout |
| 5 | The case closes only with an outcome. The outcome goes to the borrower in writing (Art. 16.3) | Within 10 working days (Art. 16.2) |
| 6 | Cases near the deadline go to the project manager | Day 7 |
| 7 | A complaint that points to a systemic problem is reported to the National Bank | Within 24 hours (Art. 18.2) |

- The case tracker is the complaints database (Art. 16.4). The monthly report gives numbers, kinds, time to
  resolve, overdue cases and trends.
- A person who contacts us again about the same problem joins the same case, so the count is honest.
- Disputes about a loan entry use the product's seven standard reasons. The entry is left out of the score
  while the dispute is open.
- Changes needed in the product: the 10-working-day clock and a general complaint kind (P10).

## 10.1.7 Governance

| Role | Who | Responsibilities |
| --- | --- | --- |
| Steering group | [Lead applicant's senior credit or risk officer], [Lead applicant's compliance officer], [Founder name], [Project manager] | Oversight; risk register; go or no-go between phases; stop rules; approves any request to change the test plan before it goes to the National Bank |
| Project manager | [Project manager] | Day-to-day running; main contact with the National Bank (Art. 2.11); sends every report; keeps the test log (Art. 17.4) |
| Credit lead | [Name, lead applicant] | Loan officers' use of the score; credit policy; exposure cap |
| Compliance and AML officer | [Name, lead applicant] | Consent forms; KYC; AML/CFT; consumer protection checks; spot checks at branches |
| Customer care lead | [Name, lead applicant] | Complaints at branches and the call centre; written outcomes |
| Engineering lead | [Name, technology partner] | The service, its hosting and changes |
| Security lead | [Name, technology partner] | Security, monitoring, incidents, the key, data deletion |
| Data and model lead | [Name, technology partner] | Back-test; pilot measures; model monitoring |

- Each person is appointed in writing (Art. 6.1) and passes the fit and proper test (Art. 6.2, Art. 11.3.1).
- The steering group meets monthly, and within 24 hours of any incident or stop rule.
- No change to the test without the steering group's agreement and the National Bank's prior approval
  (Art. 25.7).

### Records (Art. 17)

- The audit trail records every consent, check, withdrawal, lock, dispute and staff action. It shows if any
  entry was changed or removed (Art. 17.2, Art. 17.5).
- The test log records key decisions, changes to the plan, incidents and corrective actions (Art. 17.4).
- Signed consent forms are kept by [Lead applicant name].
- The National Bank gets access to records and systems on request (Art. 17.3, Art. 19.3).

## 10.1.8 Reporting to the National Bank

| Report | When | Format | Content |
| --- | --- | --- | --- |
| Monthly progress report | Within [10] working days after each month ends | [Format the National Bank prefers: PDF with CSV tables] | See list below |
| Phase review | End of month 2 | In the monthly report | Go or no-go decision and reasons |
| Quarterly risk review | Every three months | Report | Risk register changes; security test status; model review |
| Incident report | Within 24 hours of the incident (Art. 18) | Written notice, then a full report | See "Incidents" below |
| Material change | Without delay (Art. 19.6) | Written notice | Any operational change, breach, legal action or financial distress |
| On request | As the National Bank sets (Art. 19.5) | As asked | Any records or clarification |
| Real-time access | If required, at our cost (Art. 19.2) | Read-only view of the pilot measures | [To agree] |
| Assessment report | At least 30 working days before the planned end (Art. 20.1) | Report | Everything in Art. 20.2.1 to 20.2.6 |

The monthly report contains:

1. Borrowers enrolled, by group and branch, against the caps.
2. Checks made, against the monthly cap. Consents started, completed, refused and withdrawn.
3. The four pilot measures for both groups.
4. Complaints: number, kind, time to resolve, overdue, outcomes, trends.
5. Disputes and human reviews.
6. Incidents and corrective actions.
7. Audit trail check results.
8. Service availability; lender outages; Fayda check failures.
9. Model monitoring: score distribution, silent challenger comparison, drift.
10. Changes to the risk register.

## Incidents (Art. 18)

Every incident below is reported to the National Bank within 24 hours of its occurrence.

| Article | Kind | FINline examples | How we detect it |
| --- | --- | --- | --- |
| 18.1 | Breach of sandbox conditions | A cap exceeded; a feature outside scope switched on; a check outside the consent's purpose | Daily count; configuration review; audit trail |
| 18.2 | Complaints showing a systemic problem | Several borrowers report the same wrong entry or the same consent failure | Case tracker trends |
| 18.3 | Cyber incident, data breach, system failure, fraud attempt | Audit trail change; unusual access; outage during branch hours; a code-theft attempt | Hourly audit check (alarm on failure); health check; logs; staff lookup review |
| 18.4 | Financial distress or operational instability | The technology partner cannot keep the service running | Steering group |
| 18.5 | Suspected money laundering, fraud or illicit activity | Fraud-ring signals; identity fraud | Risk signals; lender's AML officer |
| 18.6 | Anything else material | | Steering group |

Process:

1. Whoever finds it tells the project manager at once, and within 2 hours at most.
2. The project manager informs the steering group and decides whether to apply a stop rule.
3. The project manager notifies the National Bank in writing within 24 hours of the occurrence.
4. A full report follows within [5] working days: cause, borrowers affected, harm, corrective action.
5. Affected borrowers are told in writing.
6. Every step is recorded in the test log (Art. 17.4).

## Data retention and deletion

| Data | Held by | During the test | After the test |
| --- | --- | --- | --- |
| Loan details | [Lead applicant name] only | FINline fetches them for one check, scores them and discards them | The lender keeps its records under its own rules |
| Keyed fingerprint of each Fayda number | FINline | Kept | Deleted at the end of the retention period; the key is destroyed |
| Consents and audit trail | FINline | Kept, never cut below 30 days | Kept for [retention period], then deleted |
| Cases and complaints | FINline | Kept | Kept for [retention period], then deleted |
| Pilot records: group, decision, first instalment | FINline | Kept | Kept for [retention period], then deleted; only totals without identities are kept |
| Device and phone fingerprints (if used) | FINline | Deleted after one year at most (product rule) | Deleted at exit |
| Sign-in sessions | FINline | Removed when they end | None left |
| Signed consent forms | [Lead applicant name] | Kept | Kept under the lender's record rules |
| Fairness sample (if used) | Kept apart from the service | Only with separate consent | Deleted at [date] |

- [Retention period]: to be set by counsel and agreed with the National Bank. It should cover at least the
  post-exit monitoring period of up to one year (Art. 24.2), the record-keeping duty (Art. 17.1) and the data
  protection law (Art. 17.6).
- Records are kept in a secure archive that prevents unauthorised deletion or change (Art. 17.5).
- **Deletion procedure.** At the end of the retention period: delete personal records from the database and
  from backups within [backup cycle]; destroy every version of the fingerprint key in the vault. Without the
  key, any remaining fingerprint cannot be matched to a Fayda number. The security lead signs a deletion
  record. [Lead applicant name] confirms it. The National Bank receives a copy.
- No data is used for anything else, during or after the test, without explicit consent (Art. 25.2).

## 10.1.9 Exit strategy

### Ways the test can end (Art. 22.1)

1. Completion of the test period (Art. 22.1.3).
2. Voluntary exit before the end. We give written notice with reasons at least 30 working days before the
   exit date (Art. 22.3).
3. Termination by the National Bank (Art. 22.1.2, Art. 22.4). All testing stops at once on receipt of the
   notice (Art. 22.5).

Conditions for our own early exit: a stop rule that cannot be fixed; the lead applicant withdraws; the
technology partner cannot keep the service running; the legal review finds the test unlawful.

### Suspension (Art. 21)

All testing stops at once on a suspension notice (Art. 21.2). A corrective action plan goes to the National
Bank within 10 working days (Art. 21.3). Testing resumes only when the National Bank is satisfied, within 30
working days, with at most 15 more on request (Art. 21.4, Art. 21.5).

### Steps on any exit

| Step | What | When |
| --- | --- | --- |
| 1 | Stop new enrolments and new checks | At once |
| 2 | End every open consent. No lender can ask through FINline after this | At once |
| 3 | Tell every borrower in writing (sample E) | Within [5] working days |
| 4 | Close open complaints and disputes; answer the rest within 10 working days | As they fall due |
| 5 | Submit the assessment report (Art. 20) | At least 30 working days before the planned end, or as the National Bank asks |
| 6 | Obtain INSA clearance or another appropriate authority's (Art. 22.2.2) | Before exit |
| 7 | Give evidence that every borrower was told and protected (Art. 22.2.3) | Before exit |
| 8 | Archive records; delete data as set out above | Per the retention plan |
| 9 | Cooperate with post-exit monitoring (Art. 24) | Up to one year |

### What happens to borrowers

- Their loans are with [Lead applicant name] and continue unchanged (Art. 15.7).
- Lending continues under the lender's normal process, without the score.
- Their rights to see what was held about them, and to complain, continue until the data is deleted.

### After a successful test

If the National Bank finds the test successful, we follow the outcome it sets: licensing or authorisation,
a conditional or phased transition, or more testing (Art. 23). FINline does not operate outside the
sandbox until that decision.

## Commitments (Art. 25)

We will not: misstate the product's status or risks; use borrowers' data beyond the test without explicit
consent; access systems without authorisation; present sandbox admission as a licence; claim guaranteed
approval; operate outside the accepted scope; change the business model without approval; continue after a
suspension or the end of the test; lend, take deposits or issue financial instruments (Art. 25.1 to 25.11).
