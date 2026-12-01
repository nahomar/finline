# Annex I: Application form to participate in a sandbox (Art. 8.2)

Draft of 28 November 2026. Every field of Annex I is listed below in the directive's order. Answers come from
this repository where it can support them. Everything in [square brackets] must be supplied by the lead
applicant or the founder.

Notes from the form itself: read the declaration before completing the form; use extra paper if the space is
not enough; submit it with the full set of documents required by Article 8.

When copying into the official form, keep the answers short and attach the longer text as an annex.

---

## 1. Details of sandbox applicant(s)

**1.1 Name of Applicant:** [Lead applicant name]

**1.2 Type of License:** [Microfinance institution / Bank] licence, number [Lead applicant licence number],
issued by the National Bank of Ethiopia.

**1.3 Address:**

| Field | Answer |
| --- | --- |
| Street | [Street] |
| Building | [Building] |
| Postal address | [P.O. Box] |
| Telephone No. | [Telephone] |
| e-mail | [E-mail] |
| Website URL | [Website] |

## 2. List of partner(s) / joint applicant(s)

**2.1 Name of Entity:** [Technology partner name]. This is the founder's company. It is not registered yet.

**2.2 Nature of Entity:**

- ☐ Financial Institution (specify license type):
- ☒ Non-Financial Institution (specify license type): [Business licence type, for example software development and technology services]

**2.3 Name of Licensing Authority:** [Authority that registers and licenses the company]

**2.4 License and/or Registration Number:** [Company registration number]; [Business licence number]

**2.5 Country of Incorporation:** [Country of incorporation. Ethiopia is advised, because borrowers' data must stay in Ethiopia]

**2.6 Address:**

| Field | Answer |
| --- | --- |
| Street | [Street] |
| Building | [Building] |
| Postal address | [P.O. Box] |
| Telephone No. | [Telephone] |
| e-mail | [E-mail] |
| Website URL | [Website] |

**2.7 Contact Person:**

| Field | Answer |
| --- | --- |
| Full Name | [Founder name] |
| Position/Title | [Founder's title] |
| Email | [E-mail] |
| Telephone | [Telephone] |

**2.8 Additional Partner(s):** None at the time of application. No other lender will join the test without
the National Bank's prior written approval (Art. 25.6, Art. 25.7). Suppliers that are not partners:
[Hosting provider in Ethiopia]; [Telecom operator or gateway for the basic-phone menu, if used].

## 3. Description of the proposed innovation

**3.1 Name / Title of the Proposed Innovation:**
FINline: a borrower's repayment record, carried to the next lender with their consent, verified with Fayda.

The name does not use the "Fayda" brand: FIN is the Fayda Identification Number, and a tradeline is one loan on a
credit report. The product was earlier called Repayment Passport, then FaydaScore.

**3.2 Type of Innovation:**

- ☐ Product Innovation
- ☒ Service Innovation
- ☐ Business Models
- ☒ Process / Technology Innovation

It also has a business-model element: loan records stay with the lenders, and a lender that answers earns a
share of each check's fee. If the National Bank treats that as a business-model innovation, tick that box too.

**3.3 Description of the Proposed Innovation:**

How it works:

1. A borrower applies for a loan at a lender. The lender asks to see the borrower's repayment record.
2. The borrower approves on their own phone: a Fayda one-time code, entered on a basic-phone menu or on their
   own signed-in page. The message names the lender and the purpose. A lender's system cannot send the code.
3. FINline asks the lenders that hold the borrower's loans. It asks only lenders whose customer list names
   the borrower.
4. It returns a score from 0 to 100, up to three reasons, and the loans open elsewhere.
5. The lender's own staff decide. The score only advises. It never refuses anyone.

How it differs from what exists:

- **No central loan database.** Loan details are fetched for one check, scored and discarded. The service
  keeps no copy of anyone's loan history (tested in the code).
- **Consent for each check, through Fayda, on the borrower's own phone.** A consent names one lender and one
  purpose and lasts at most 30 days. The borrower can withdraw it.
- **The borrower sees everything, free.** Their own score and reasons, who has looked, every lender allowed
  to look, with a withdraw button. They can dispute an entry, lock their record, or set a fraud alert.
- **A refused borrower is told why** and can ask for a person at the lender to review the decision.
- **Fair facts only.** The score uses repayment facts only: no gender, ethnicity, religion, contacts or location.
- **Sees across lenders.** It warns when someone opens several loans at once at different lenders, which no
  single lender can see.

**3.4 Problem Statement and Expected Impact:**

The problem:

- A borrower's good record stays with the lender that holds it. The next lender cannot see it, so the
  borrower starts from zero. The FaydaVerse brief reports that 5.65 million people borrowed on telebirr without
  collateral in 2025/26, and that record stays there (as cited in `docs/ETHIOPIA.md`).
- Lenders cannot see loans a person holds at other lenders. People borrow from several apps at once.
- The national credit bureau cannot yet be checked for digital loans (Digital Frontiers, February 2026, as
  cited in `docs/ETHIOPIA.md`).
- Fraudsters phone people and ask for their codes. The Federal Police reported 658 victims and more than
  200 million birr lost (Capital, 17 October 2026, as cited in `docs/ETHIOPIA.md`).

Expected impact, to be measured in the test against a control group:

- More applicants with no bureau record receive a usable score.
- Approval rates and first-instalment repayment, compared with the control group.
- Time to a lending decision, and the share of consents completed.
- Borrowers use their rights: self-view, disputes, refusal reasons, human review.

These are hypotheses. Nothing has been measured on Ethiopian borrowers yet.

**3.5 Key Technologies Involved:**

- ☐ Artificial Intelligence. Not ticked. The score shown to lenders is a hand-written points table. A
  statistical scorecard (logistic regression fitted on past loans) runs silently beside it for comparison.
  A gradient-boosted machine-learning model exists in the code but is off and is not part of this test.
  FINline uses no generative AI.
- ☒ API Integration. Lenders connect by a secure live link (HTTPS) or a daily file. Fayda is reached through
  its published partner interface.
- ☐ Cloud Computing. [Tick if the chosen hosting in Ethiopia is a cloud service]
- ☒ Data Analytics. The score and its reasons; risk signals across lenders; the pilot measures.
- Other: digital identity (Fayda one-time code); signed and encrypted requests to Fayda; keyed fingerprints
  instead of stored Fayda numbers, with the key held in a vault; a tamper-evident audit trail; a basic-phone
  menu (USSD).

## 4. Eligibility criteria

**4.1 Regulatory relevance and supervisory scope (Art. 5.1.1):**

The directive does not mention credit information, credit scoring or national ID. FINline falls, or is
likely to fall, within the National Bank's supervisory scope for these reasons:

- It serves credit, which the directive lists as a digital financial service (Art. 2.4).
- It is used by licensed financial institutions (Art. 2.5) in their credit decisions and credit risk management.
- It moves customers' repayment records between licensed lenders, with consent. That raises questions of
  customer confidentiality and consumer protection, which continue to apply in the sandbox (Art. 11.3.3).
- Its function is close to a credit bureau's, though it keeps no loan database. Whether existing
  credit-information rules apply, and which licence or authorisation would follow the test, is for the
  National Bank to decide (Art. 4.4, Art. 23).

Implications for oversight: a score used by many lenders could lead them to make the same mistake at once.
Forbearance during a crisis, audits of lenders' data, and appeals from borrowers need rules that should come
from the National Bank (`docs/AT_SCALE.md`).

**4.2 Consumer benefit and market impact (Art. 5.1.2):**

- **Access:** a borrower's record at one lender can help them at the next. The fitted scorecard can score a
  person with one payment on record, so people with thin records are not shut out.
- **Affordability:** the borrower pays nothing. The lender pays per check; prices are placeholders until
  lenders are asked.
- **Quality:** every score carries its reasons. A refused borrower is told what lowered the score.
- **Protection:** the code is entered only on the borrower's own phone. A lock, a fraud alert and a 24-hour
  wait on unlocking slow down a thief with a swapped SIM.
- **Less over-borrowing:** a warning when someone opens three or more loans in 90 days. On a public
  international dataset of 263,491 applicants, those people defaulted 2.9 times as often as average
  (`docs/MODEL_CARD.md`). Not yet measured in Ethiopia.

How it will be measured: the four pilot measures in `04-test-plan.md`, section 10.1.2, each for the
FINline group and a randomly assigned control group.

**4.3 Novelty of proposed idea (Art. 5.1.3):**

- Consent for each check through the national ID, on the borrower's own phone.
- Records stay with the lenders. Nothing is copied into a central file.
- A lender may ask only if it also answers.
- The borrower's rights are built in from the start: free self-view, disputes with a clock, lock, fraud
  alert, refusal reasons, human review.

To our knowledge no service in Ethiopia today does this. [Founder to confirm against current market offerings.]

**4.4 Readiness and capacity of applicant (Art. 5.2.2, Art. 5.2.3):**

Governance: [Lead applicant name]'s board authorises the test and names the project manager and test team
(Art. 6.1). A steering group of both parties oversees it (section 6.2 below).

Technical expertise and product readiness:

- A working prototype (version 0.23, 30 November 2026) with 250 automated tests, a load test (about 100 full
  checks a second on one server process) and a hosting pack with backups and a restore drill.
- Four demo screens: one check from start to finish, the lender's screen, the borrower's own record, and a
  lender connecting itself.
- Score checked on two public datasets: 4,368 customers of a Nigerian digital lender, and 263,491 applicants
  in a public international dataset (`docs/MODEL_CARD.md`).
- Three rounds of safety and security fixes, each with a test (`docs/HANDOFF.md`).

Gaps, stated plainly:

- The real Fayda connection is tested only against a fake Fayda.
- All lender data in the demo is made up. No lender has signed up yet.
- The score has not been tested on Ethiopian loans.
- No legal review has been done.
- Hosting in Ethiopia, the vault for the key and a managed database are not set up.

Financial and operational capacity: [Lead applicant's resources for the test]; [Technology partner's funding
and staff]; [Budget for the test period].

**4.5 Need for sandbox (Art. 5.2.1):**

- **Regulatory uncertainty.** FINline is not a listed kind of financial institution (Art. 2.5). It is
  unclear whether a consent-based exchange of repayment records between lenders needs a licence or approval,
  and which one.
- **Customer confidentiality.** A lender sharing a customer's repayment record with another lender, on the
  customer's consent, needs the National Bank's view.
- **Other authorities.** Fayda belongs to the National ID Program. The data protection law is overseen by
  another body. The sandbox offers guidance and coordination with them (Art. 11.2.2).
- **Model risk.** The score's evidence comes from outside Ethiopia. Lenders should not rely on it until it has
  been checked on Ethiopian loans under supervision.
- **Consumer protection.** Consent, disclosures and complaint handling must be proven with real borrowers
  before any wider use.

**4.6 Technical design and commercialization plan (Art. 5.2.4, Art. 5.2.5):**

Technical design:

- A web service (Python, FastAPI) run as a container, to be hosted in Ethiopia.
- Lenders answer by live HTTPS link or by daily file in one common record format.
- Fayda check: the real connection is written to Fayda's published partner steps (client sign-in, a code
  sent by Fayda to the phone on the person's Fayda record, then a signed and encrypted check). Tested only
  against a fake Fayda.
- Fayda numbers are never stored, only keyed fingerprints. The key can be held in HashiCorp Vault or OpenBao.
- Every event goes into an audit trail that shows if an entry was changed or removed.
- SQLite or PostgreSQL; every automated test passes on both. A managed PostgreSQL with backups is still to be set up.
- A scoring speed test exists: about 37,000 to 42,000 people a second on one processor core, on made-up
  people (`docs/MODEL_CARD.md`). The real speed will be set by the Fayda check and the lenders' answers.

Development stage and validation: see 4.4.

Built in version 0.11 and tested with stand-ins only, and not part of the first phase of the test: a signed copy of the person's
record for their Fayda wallet (SD-JWT verifiable credential, OpenID4VCI); "Sign in with Fayda" through
Fayda's eSignet; group loans and guarantors for microfinance; a cash-flow view from wallet or bank
statements, kept separate from the score; a default rate per score and a suggested loan limit, advice only;
PostgreSQL support and a fuller speed test.

Commercialization after a successful test: add lenders one at a time, each passing a conformance check; a fee
per check paid by the asking lender, part of it earned by the lenders that answer; a licence or authorisation
as the National Bank decides (Art. 23.1). Details in `05-business-plan.md`.

## 5. Testing objectives and parameters

**5.1 Specific Objectives of Sandbox Participation:**

1. Show that consent through Fayda works for real borrowers at a real lender.
2. Check the score on Ethiopian loans: first on [Lead applicant name]'s past loans with names removed, then
   on first-instalment repayment in the test.
3. Measure the four pilot measures against a randomly assigned control group.
4. Show that borrowers can use their rights, and that complaints are resolved within 10 working days
   (Art. 16.2).
5. Show that the controls hold: no check without consent, no loan history stored, every incident reported
   within 24 hours (Art. 18).
6. Give the National Bank evidence to decide which licence or authorisation, if any, should follow (Art. 23).

**5.2 Testing Scope and Parameters:**

Proposed, to be agreed with the lead applicant and the National Bank (full detail in `04-test-plan.md`):

| Boundary | Proposed limit |
| --- | --- |
| Lenders | One: [Lead applicant name], asking and answering |
| Branches | At most three: [Branch names] |
| Borrowers | At most 1,000 consenting adults in total (both groups); at most 200 in the first two months |
| Checks | At most 300 a month |
| Loans | Made only by [Lead applicant name], under its own products: [Loan products]; largest loan [Birr amount] |
| Aggregate exposure of loans decided in the FINline group | [Birr amount set by the lead applicant] |
| FINline's own exposure | None. It makes no loans and holds no money |
| Duration | Nine months, within the 12-month limit (Art. 12.1) |

What will be tested: consent, the Fayda check, the record and score, the borrower's own page, disputes,
lock, fraud alert, refusal notice, human review, case tracking, and the pilot measures.

Expected metrics: listed in `04-test-plan.md`, section 10.1.2.

**5.3 Consumer Group / Target Market:**

Adults who apply for [Loan products] at [Branch names] of [Lead applicant name], and who have a Fayda number.
They are approached by the loan officer when they apply. Each is given a plain-language information sheet and
signs a written consent (Art. 15.1). Taking part is voluntary. A person who says no is served under the
lender's normal process, with no effect on their application. Those who agree are placed by chance in the
FINline group or the control group.

**5.4 Risk Identification and Mitigation Strategies:**

| Risk | Main mitigation |
| --- | --- |
| Operational: the service is down | The score only advises. The lender decides as usual without it. Lenders that were down are retried |
| Operational: the score is wrong for Ethiopian borrowers | Checked on the lead lender's past loans before the test. Advice only. Control group. Silent challenger model |
| Consumer protection: fraud using the person's code | Only the person can enter the code, on their own phone. Warnings in every message. Lock and fraud alert |
| Consumer protection: unfair refusal | Reasons for every score, refusal notice, human review, disputes, repayment facts only |
| Consumer protection: pressure to take part | Voluntary; a "no" has no effect on the application |
| Cybersecurity and data protection | No Fayda numbers or loan histories stored; key in a vault; hosting in Ethiopia; tamper-evident audit trail; independent security test before the test starts |
| AML/CFT | FINline moves no money. KYC and AML stay with the lead lender's existing process. Suspicions reported within 24 hours (Art. 18.5) |

Full register: `04-test-plan.md`, section 10.1.5.

**5.5 Exit or Transition Plan (Post-Sandbox):**

Borrowers' loans stay with [Lead applicant name] throughout, so ending the test does not disturb them. On exit:
stop new checks; withdraw open consents; tell every borrower in writing; close open complaints and disputes;
submit the assessment report (Art. 20) and the INSA clearance (Art. 22.2.2); keep records as the law
requires, then delete personal data and destroy the fingerprint key. If the test succeeds, move to the
licence or authorisation the National Bank decides (Art. 23). Full plan: `04-test-plan.md`, section 10.1.9.

## 6. Collaboration and governance arrangements

**6.1 Roles and Responsibilities:**

| [Lead applicant name] (lead applicant) | [Technology partner name] (joint applicant) |
| --- | --- |
| Accountable participant before the National Bank | Builds, hosts and runs FINline in Ethiopia |
| Makes every lending decision under its own credit policy | Security, the audit trail and the vault-held key |
| KYC, AML/CFT and fraud reporting | Connecting the lender's records; the score and its reasons |
| Recruits borrowers, explains the test, collects written consent | Case tracking, the pilot measures and data for reports |
| Front-line complaints at branches and its call centre | Technical incident detection and first response |
| Sends refusal notices and complaint outcomes to borrowers | Data retention and deletion on the service |
| Provides past loans with names removed for the back-test | The back-test and the model report |

The project manager [Project manager] is the National Bank's main contact (Art. 2.11).

**6.2 Governance / Oversight Structure During Testing:**

- Steering group: [Lead applicant's senior credit or risk officer], [Lead applicant's compliance officer],
  [Founder name], and the project manager. It meets monthly, and within 24 hours of any incident.
- The steering group approves moving from the first phase to the second, and any request to change the test
  plan before it goes to the National Bank.
- The project manager sends the monthly report and every incident report to the National Bank.

**6.3 Legal or Contractual Arrangement Between Parties:**

- ☐ Memorandum of Understanding (MoU)
- ☐ Service Agreement
- ☒ Other: a joint sandbox agreement under Art. 9.2, authenticated by [authenticating body], covering roles,
  responsibilities, governance, dispute resolution, liability (Art. 11.4) and data protection.
  Status: [not yet drafted / under negotiation / signed on (date)].

## Declaration by project manager

i. I am aware that it is an offense to knowingly or recklessly provide any information, which is false or
misleading in connection with an application for the National Bank. I am also aware that omitting material
information intentionally or unintentionally shall be construed to be an offense and may lead to rejection
of my application.

ii. I certify that the information given above is complete and accurate to the best of my knowledge, and
that there are no other facts relevant to this application of which the National Bank should be aware.

iii. I undertake to inform the National Bank of any changes material to the applications which arise while
the application is under consideration.

| | |
| --- | --- |
| Authorized Signatory | [Signature] |
| Date | [Date] |
| Name | [Project manager] |
| Designation | [Designation] |
| Official Stamp/Seal | [Stamp] |
