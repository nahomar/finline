# Summary of the applicants and the proposed innovation (Art. 8.3)

Draft of 28 November 2026. Submitted with the application letter and the Annex I form (Art. 8.1, Art. 8.2).
Everything in [square brackets] must be supplied by the lead applicant or the founder.

The name "FINline" does not use the "Fayda" brand. FIN is the Fayda Identification Number.

---

## 8.3.1 What the innovation is, and what problem it solves

**What it is.** FINline lets a borrower carry their repayment record from one lender to the next, with
their consent. The borrower approves each check with a Fayda one-time code on their own phone. FINline then
asks the lenders that hold the borrower's loans and returns a score from 0 to 100 with up to three reasons,
plus the loans open elsewhere. The lender's staff decide. The score only advises.

**The problem.**

- A borrower's good record stays with the lender that holds it. At the next lender they start from zero.
- Lenders cannot see loans a person holds elsewhere, so people can borrow from several lenders at once.
- The national credit bureau cannot yet be checked for digital loans (as cited in `docs/ETHIOPIA.md`).
- Fraudsters phone people to get their codes. The Federal Police reported 658 victims and more than
  200 million birr lost (Capital, 17 October 2026, as cited in `docs/ETHIOPIA.md`).

## 8.3.2 Individual or joint application

This is a **joint application** (Art. 2.1).

| Party | Status | Role |
| --- | --- | --- |
| [Lead applicant name] | [Microfinance institution / bank] licensed by the National Bank, licence [Lead applicant licence number] | Lead applicant. Makes all lending decisions. KYC, AML/CFT, borrower recruitment, consent forms, front-line complaints. Accountable to the National Bank |
| [Technology partner name] | Company registered in [Country of incorporation], number [Company registration number] | Joint applicant and technology partner. Builds, hosts and runs FINline in Ethiopia. Security, audit trail, data, the score and the reports' data |

**Legal basis and status of the consortium.** A joint sandbox agreement, authenticated by [authenticating
body], as Art. 9.2 requires. It will set out roles, responsibilities, governance, dispute resolution,
liability to borrowers (Art. 11.4) and data protection duties. Status: [not yet drafted / under negotiation /
signed on (date)].

**Obligations of each party.** Both parties are bound by the accepted test plan and the directive. Each is
liable for loss or harm it causes (Art. 11.4); the agreement will say how liability is shared.
[Lead applicant name] pays the processing fee unless the agreement says otherwise (Art. 29).

## 8.3.3 Why the sandbox is needed

FINline does not fit the current framework cleanly:

- It is not a lender, a payment operator or any other listed kind of financial institution (Art. 2.5).
- Its job is close to a credit bureau's, but it keeps no loan database. Records stay with lenders and are
  asked for, with consent, each time.
- It is unclear whether this needs a licence or approval, and which one. No legal review has been done yet.
- Sharing a customer's repayment record between lenders, on the customer's consent, needs the National Bank's
  view on customer confidentiality.
- It depends on Fayda and on the data protection law, both outside the National Bank's mandate. The sandbox
  offers guidance and coordination with other bodies (Art. 11.2.2).
- The score's evidence comes from outside Ethiopia. It should be checked on Ethiopian loans, under
  supervision, before lenders rely on it.

## 8.3.4 Technological readiness

A working prototype, version 0.23 (30 November 2026).

| Part | Status |
| --- | --- |
| Consent rules, audit trail, score with reasons, lender connections, pilot measures, web interface | Working; 250 automated tests |
| Borrower rights: self-view, disputes, lock, fraud alert, refusal notice, human review | Working and tested |
| Case tracking, one case number across channels | Working and tested |
| Lender connections: webhooks (signed messages the moment something happens) and platform accounts (one integrator serving several lenders, each lender keeping control) | Working and tested |
| Staff security: two-step sign-in for managers, password reset, separate keys for the audit trail and for sealed data | Working and tested |
| People's rights: erasure on request (with what must be kept and why), retention periods told to people, age check | Working; a lawyer must confirm the exceptions |
| Capacity | One server process carries about 100 full checks a second with no errors (`docs/LOAD_TEST.md`) |
| Hosting | Containers with PostgreSQL, a second site, encrypted backups with a restore drill, monitoring (`deploy/`, `docs/RUNBOOK.md`). Needs a hosting partner in Ethiopia |
| Security review | An independent code review on 30 November 2026 found 3 high and 5 medium issues; all are fixed and tested. Smaller items still open are listed with their plan (`docs/security/REVIEW-2026-11-30.md`). A human penetration test is still to come |
| Fayda check | Written to Fayda's published partner steps. **Tested only against a fake Fayda**, never the real service |
| Lender data | **Made up** in the demo. No lender has connected |
| Score evidence | Public data: a Nigerian digital lender (4,368 customers) and a public international dataset (263,491 applicants). **Not Ethiopian loans** |
| Basic-phone menu | Works against the gateway's request format. Not connected to a telecom operator |
| Text messages | Not sent. The service holds no phone numbers |
| Languages | English complete. Amharic is a draft awaiting a native speaker. Afaan Oromoo, Tigrinya and Somali are machine drafts, shown in the demo only until native speakers approve them |
| Database | SQLite or PostgreSQL; every test passes on both. A managed PostgreSQL with backups is still to be set up |
| Hosting in Ethiopia, key in a vault | Supported by the code; not set up |

Built in version 0.11, tested with stand-ins only: a signed record for the person's Fayda wallet (SD-JWT verifiable
credential, OpenID4VCI); "Sign in with Fayda" through eSignet; group loans and guarantors; a cash-flow
view kept separate from the score; a default rate per score and a suggested loan limit, advice only.

A demonstration can be given on request (Art. 9.12).

## 8.3.5 Target market, users, benefits and difference

**Users.** Lenders: [Lead applicant name] in the test; later other microfinance institutions and banks.
Borrowers: adults with a Fayda number who apply for a loan.

**Target market in the test.** Adults applying for [Loan products] at [Branch names]. At most 1,000
consenting borrowers [proposed].

**Expected benefits for borrowers.**

- A good record at one lender helps at the next.
- People with only one payment on record can still be scored by the fitted scorecard.
- Free self-view of the score and reasons; disputes; lock; fraud alert.
- A refused borrower is told why and can ask for a human review.
- The borrower never pays.

**How it differs.**

- No central copy of anyone's loans.
- Consent per lender and per purpose, through Fayda, on the borrower's own phone.
- A lender may ask only if it also answers.
- Repayment facts only: no gender, ethnicity, religion, contacts or location.

## 8.3.6 Major risks and safeguards

| Risk | Safeguard |
| --- | --- |
| A wrong score harms a borrower | Advice only; reasons; refusal notice; human review; disputes; back-test on the lead lender's past loans before the test; control group |
| Fraud with the borrower's code | Only the borrower enters the code, on their own phone; warnings in every message; lock; fraud alert; unlocking waits 24 hours |
| Data breach | No Fayda numbers or loan histories stored; keyed fingerprints with the key in a vault; hosting in Ethiopia; tamper-evident audit trail; security test before the test starts |
| Use of data beyond the test | Each consent names one lender and one purpose; no other use without explicit consent (Art. 25.2) |
| Pressure to take part | Voluntary; saying no has no effect on the application |
| Service outage | The lender decides as usual without the score |
| AML/CFT | FINline moves no money; KYC and AML stay with the lead lender; suspicions reported within 24 hours (Art. 18.5) |
| Legal uncertainty | Legal review and data protection registration before the test |

Full register in the test plan (`04-test-plan.md`, section 10.1.5).

## 8.3.7 Governance

| Function | Who | Responsibility |
| --- | --- | --- |
| Board or authorised body of [Lead applicant name] | [Names] | Authorises the test; appoints the project manager and test team (Art. 6.1) |
| Organiser or board of [Technology partner name] | [Names] | Authorises its part and its test team members (Art. 6.1) |
| Steering group | [Lead applicant's senior credit or risk officer], [Lead applicant's compliance officer], [Founder name], [Project manager] | Oversight; phase changes; approves requests to change the test plan; meets monthly and within 24 hours of any incident |
| Project manager | [Project manager] | Runs the test day to day; main contact with the National Bank (Art. 2.11); sends reports |
| Test team | [Test team members] | Design, operation and oversight of the test (Art. 2.14) |
| Compliance and AML officer | [Name, lead applicant] | KYC, AML/CFT, consumer protection compliance |
| Security lead | [Name, technology partner] | Security, incident detection, data deletion |

How this supports the test: the lender keeps every function it is licensed and supervised for. The
technology partner runs only the service. One person, the project manager, speaks for both to the National
Bank.
