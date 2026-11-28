# Business plan for FaydaScore (Art. 9.9)

Draft of 28 November 2026. Submitted with the admission documents (Art. 9). It covers the ten headings the
directive requires (Art. 9.9.1 to 9.9.10).

- Everything in [square brackets] must be supplied by the lead applicant or the founder.
- **Every financial projection is a placeholder.** No figure has been estimated. None should be added until
  lenders have been asked what they would pay and costs have been quoted.
- The name "FaydaScore" uses the National ID Program's "Fayda" brand. Permission from the programme is still
  needed.

## 9.9.1 Executive summary

FaydaScore lets a borrower carry their repayment record from one lender to the next, with consent given
through a Fayda code on their own phone. It asks the lenders that hold the record, returns a score from 0 to
100 with reasons, and keeps no copy of anyone's loan history. The lender's staff decide; the score only advises.

The borrower pays nothing. The lender that asks pays per check, and lenders that answer earn part of the fee.
That is what gives a lender a reason to share.

Today FaydaScore is a working prototype with 174 automated tests. It has not been used with real borrowers.
The Fayda connection is tested only against a fake Fayda. All lender data in the demo is made up. The score's
evidence comes from public Nigerian and international data, not Ethiopian loans. No lender has signed up and
no legal review has been done.

We propose a small, nine-month test with one lender, [Lead applicant name], at most 1,000 consenting borrowers
and at most 300 checks a month. The test would show whether consent through Fayda works, whether the score
holds on Ethiopian loans, and whether borrowers are protected. It would give the National Bank the evidence to
decide what licence or authorisation, if any, should follow.

## 9.9.2 Applicant profile

| | Lead applicant | Joint applicant (technology partner) |
| --- | --- | --- |
| Institution name | [Lead applicant name] | [Technology partner name] |
| Type | [Microfinance institution / bank] | [Legal form of the company] |
| Licence or registration | Licence [Lead applicant licence number], National Bank of Ethiopia | Registration [Company registration number], [Registering authority]. Not yet registered |
| Date of establishment | [Date] | [Date] |
| Ownership | [Ownership] | [Ownership] |
| Head office | [Address] | [Address] |
| Contact person | [Name], [title], [telephone], [e-mail] | [Founder name], [title], [telephone], [e-mail] |
| Website | [Website] | [Website] |
| Project manager for the test | [Project manager] | |

## 9.9.3 Product or service description

### How it works

1. A borrower applies for a loan. The lender asks to see their repayment record.
2. The borrower approves with a Fayda one-time code on their own phone: on a basic-phone menu or their own
   signed-in page. The message names the lender and the purpose. A lender's system cannot send the code.
3. FaydaScore asks the lenders that hold the borrower's loans. A lender is asked only if its customer list
   names the borrower.
4. It returns a score from 0 to 100, up to three reasons, and the loans open elsewhere.
5. The lender's staff decide.

### The technology

| Part | What it does | Stage |
| --- | --- | --- |
| Consent and audit trail | Consent names one lender, one purpose, at most 30 days; every event in a tamper-evident trail | Working and tested |
| Fayda check | Client sign-in, a code Fayda sends to the phone on the person's record, then a signed and encrypted check | Written to Fayda's published steps; tested only against a fake Fayda |
| Keyed fingerprints | The Fayda number is never stored; the key can sit in HashiCorp Vault or OpenBao | Working; vault not set up |
| Lender connections | A daily file or a live HTTPS link, in one record format; a lender connects itself after a conformance check | Working with made-up lenders |
| Score | A points table (shown) and a scorecard fitted on real loans (silent challenger), each with reasons | Working; evidence from outside Ethiopia |
| Risk signals | Several new loans at once, loans open elsewhere, shared phones, a recent unlock | Working; thresholds untested on real data |
| Borrower's rights | Self-view, who looked, consents with withdraw, disputes, lock, fraud alert, refusal notice, human review | Working and tested |
| Case tracker | One case number across menu, app, counter and call centre | Working and tested |
| Pilot tools | Random groups and the four measures | Working and tested |
| Languages | English complete; Amharic a draft; Afaan Oromoo, Tigrinya and Somali not written | Partial |
| Database | SQLite or PostgreSQL | A managed PostgreSQL with backups, in Ethiopia |

Built in version 0.11, tested with stand-ins only: a signed copy of the person's record for their Fayda wallet (SD-JWT
verifiable credential, OpenID4VCI); "Sign in with Fayda" through Fayda's eSignet; group loans and guarantors
for microfinance; a cash-flow view from wallet or bank statements, kept separate from the score; a default
rate per score and a suggested loan limit, advice only; PostgreSQL support and a fuller speed test. None of
these is in the first phase of the test.

### Evidence so far

- 4,368 customers of a Nigerian digital lender (public data): the fitted scorecard's top third repaid their
  next loan 89.1% of the time, the bottom third 60.9% (`docs/MODEL_CARD.md`).
- 263,491 applicants in a public international dataset (Home Credit, 2018): the riskiest tenth defaulted
  18.3%, the safest 3.1%, with a 28-fact model. Three or more loans opened in 90 days marked people who
  defaulted 2.9 times as often as average.
- Scoring speed: about 37,000 to 42,000 people a second on one processor core, on made-up people.
- None of this is Ethiopian. The AUC of about 0.7 is useful but modest. The score supports a decision; it does
  not replace one.

## 9.9.4 Market and feasibility analysis

### Target consumers and market size

| Fact | Source, as cited in the repository |
| --- | --- |
| 32 banks and 59 microfinance institutions | NBE (2026), cited in the application deck (`docs/deck/slides/market.html`) |
| Dashen Bank through telebirr: over 13 million loan contracts in four years, over 3 million borrowers | stockmarket.et (June 2026) or Birr Metrics (July 2026), cited in the deck |
| Michu: 3.2 million loan accounts and over 60 billion birr lent | Same |
| 5.65 million people borrowed on telebirr without collateral in 2025/26 | FaydaVerse brief, cited in `docs/ETHIOPIA.md` |
| 52.4 million people have Fayda | Capital, October 2026, cited in `docs/ETHIOPIA.md` |
| Fewer than one in four people has a smartphone | Cited in `docs/ETHIOPIA.md` |

Customers: licensed lenders that pay per check. Users: their borrowers, who pay nothing.
[Founder to verify each figure against its source before submission.]

### Competitive landscape

- The national credit bureau. It cannot yet be checked for digital loans (Digital Frontiers, February 2026,
  as cited in `docs/ETHIOPIA.md`). FaydaScore would work beside it, not replace it.
- Each lender's own records. They cover only that lender's customers.
- Abroad: credit bureaus in the United States; Singapore's SGFinDex, which uses the national digital ID for
  consent and stores no data (`docs/ABROAD.md`).
- [Founder to list other Ethiopian credit-scoring or data-sharing services known to the applicants.]

### Potential demand and use cases

- A borrower with a good record at one lender applies to another.
- A repeat borrower asks for a larger loan.
- A lender checks whether an applicant has several new loans at once elsewhere.
- Later, under the same consent rules: portfolio alerts, and scores for insurers and pay-later sellers
  (`docs/ROADMAP.md`, deck). Not part of this test.

### SWOT

| Strengths | Weaknesses |
| --- | --- |
| No central loan database to breach | No Ethiopian evidence yet |
| Consent through the national ID, on the borrower's own phone | Fayda connection untested against the real service |
| Borrower rights built in from the start | No lender signed; no legal review |
| Working, tested code; honest about its stand-ins | Founder is an individual; no company yet |
| Cross-lender view no single lender has | Amharic is a draft; three languages missing |

| Opportunities | Threats |
| --- | --- |
| Millions of digital borrowers whose records stay with one lender | Large lenders may not share their records |
| 52.4 million people already have Fayda | Every holder learns its customer is applying elsewhere |
| A new sandbox gives a supervised path | Fayda checks now cost money (5 to 10 cents each since August 2026, per Capital) |
| Same consent link could later serve savings and insurance | Use of the "Fayda" name not yet permitted |
| | Legal path unclear |

### Financial projections and sustainability

**Placeholders only. No figure below has been estimated.**

How it would earn, per the product design:

- A fee per check, paid by the lender that asks, set by the size of loan considered. The code supports
  prices by loan size and a share for answering lenders. Today's prices in the code are placeholders.
- A monthly platform fee per connected lender (from the application deck).
- Borrowers never pay.

| Item | Test period | Year 1 after the test | Year 2 | Year 3 |
| --- | --- | --- | --- | --- |
| Lenders connected | 1 | [ ] | [ ] | [ ] |
| Checks | At most 300 a month | [ ] | [ ] | [ ] |
| Price per check (average) | [Charged during the test or not] | [ ] | [ ] | [ ] |
| Revenue from checks | [ ] | [ ] | [ ] | [ ] |
| Share paid to answering lenders | [ ] | [ ] | [ ] | [ ] |
| Platform fees | [ ] | [ ] | [ ] | [ ] |
| Fayda authentication costs | [ ] | [ ] | [ ] | [ ] |
| Hosting in Ethiopia, backups, vault | [ ] | [ ] | [ ] | [ ] |
| Staff | [ ] | [ ] | [ ] | [ ] |
| Security testing and INSA clearance | [ ] | [ ] | [ ] | [ ] |
| Legal, data protection registration | [ ] | [ ] | [ ] | [ ] |
| Sandbox processing fee (Art. 29) | Birr [50,000 / 100,000] | | | |
| Compensation reserve or insurance | [ ] | [ ] | [ ] | [ ] |
| Net | [ ] | [ ] | [ ] | [ ] |

Funding for the test period: [Source and amount of funding for the technology partner]; [Lead applicant's
budget for the test]. Both parties must keep enough resources to finish the test and cover liabilities
(Art. 27.7).

## 9.9.5 Value proposition

**For borrowers**

- A good record at one lender helps at the next.
- People with one payment on record can be scored by the fitted scorecard.
- Free self-view, reasons, disputes, lock and fraud alert.
- A refused borrower is told why and can ask for a person to look again.
- Their code is entered only on their own phone, which closes the "read me your code" fraud route.

**For lenders and the market**

- Sight of loans open elsewhere, which no single lender has.
- A score with reasons a credit officer can explain.
- One record format; a daily file works where a live link is not possible.
- One Fayda check per consent, which keeps authentication costs down.

**For the public interest**

- Credit access built on a person's own behaviour, with their consent.
- A design that stores no central file, so there is no single target to breach.
- Evidence for the National Bank on how consent-based record sharing should be governed.

## 9.9.6 Regulatory context

**Applicable rules and licences** [to be confirmed by the legal review]:

- National Bank of Ethiopia Proclamation No. 1359/2025 and Banking Business Proclamation No. 1360/2025, under
  which the sandbox directive was issued (directive, preamble).
- Regulatory Sandbox Directive No. FS/01/2026.
- The lead applicant's licence and the directives that govern it.
- The data protection law, Proclamation 1321/2024 (as cited in `docs/ETHIOPIA.md`), and registration with
  the Ethiopian Communications Authority.
- The National ID Program's partner terms for Fayda, and permission to use its brand.
- [Any credit-information rules counsel identifies.]

**Challenges and barriers to full deployment**

- No listed licence category fits (Art. 2.5). The path after the test is for the National Bank to decide.
- Customer confidentiality when one lender's records serve another's check.
- Fayda partner access is outside the National Bank's mandate.
- At national scale, someone must decide who declares forbearance, who audits lenders' data and who hears
  appeals (`docs/AT_SCALE.md`). Those rules should come from the National Bank.

## 9.9.7 Risk identification and mitigation

| Kind | Key risk | Mitigation |
| --- | --- | --- |
| Operational | Service outage; the real Fayda connection fails | The score only advises, so lending continues; Fayda tested in its test area before the start |
| Operational | The score is wrong for Ethiopian borrowers | Back-test on past loans; advice only; control group; silent challenger |
| Financial | The technology partner runs out of money during the test | [Funding committed for the full test period]; exit plan protects borrowers |
| Financial | Fayda and hosting costs exceed fees | Costs to be quoted before pricing; [mitigation] |
| Legal | The activity needs a licence not yet held | Legal review before the start; guidance under Art. 11.2.2 |
| Legal | Data protection breach | Registration; consent per lender and purpose; no loan histories stored |
| Reputational | Use of the "Fayda" name without permission | Ask the programme first; rename if refused |
| Reputational | A data incident or an unfair refusal becomes public | Security test; reasons and human review; incident reporting within 24 hours |

The full register, by scenario and with owners, is in `04-test-plan.md`, section 10.1.5.

## 9.9.8 Consumer protection and data security

**Approach to consumer safety**

- Written information and written consent before taking part (Art. 15.1). Saying no changes nothing.
- A fresh code on the borrower's own phone for each consent.
- Advice only. A person at the lender decides.
- Free complaints with a case number, resolved within 10 working days (Art. 16).

**Data handling**

- Fayda numbers are never stored, only keyed fingerprints. The key goes in a vault.
- Loan details are fetched, scored and discarded.
- Phone and device links, if used, are kept only as keyed fingerprints and deleted after a year at most.
- Data hosted in Ethiopia.
- Every event in an audit trail that shows any change or removal.
- Repayment facts only: no gender, ethnicity, religion, contacts or location.

**Transparency and responsible testing**

- Every message says this is a sandbox test, not a licensed product (Art. 25.4).
- Risks are shown next to benefits (Art. 15.5).
- The stand-ins listed in this plan are stated to the National Bank and to the lender.

## 9.9.9 Governance and reporting

- A steering group of both parties: [Lead applicant's senior credit or risk officer], [Lead applicant's
  compliance officer], [Founder name] and [Project manager]. Monthly, and within 24 hours of any incident.
- The project manager runs the test and reports to the National Bank (Art. 2.11).
- Roles of key staff, reports and incident handling: `04-test-plan.md`, sections 10.1.7 and 10.1.8.

**The joint agreement (Art. 9.2) must cover at least:**

1. Roles and responsibilities of each party.
2. Governance: the steering group, decision rights, who speaks to the National Bank.
3. Dispute resolution between the parties.
4. Liability to borrowers and to each other (Art. 11.4), and the compensation arrangement (Art. 15.8).
5. Data protection: who is controller and who is processor; hosting in Ethiopia; deletion.
6. Who pays the processing fee (Art. 29) and test costs.
7. Confidentiality.
8. Ownership of the software and of the test results.
9. Exit and termination, matching the exit plan.
10. Authentication by a legally recognised body (Art. 9.2).

## 9.9.10 Exit and transition plan

**After a successful test.** Follow the outcome the National Bank sets (Art. 23): licensing or authorisation,
a conditional or phased transition, or more testing. Then add lenders one at a time, each passing the
conformance check; add the version 0.11 features to the test only with approval; set prices with lenders.

**After an unsuccessful test, or an early exit.** Stop all checks; tell every borrower in writing; finish open
complaints; submit the assessment report and the INSA clearance (Art. 20, Art. 22.2); wind down the service.

**Consumer funds.** FaydaScore holds no consumer funds at any time. Loans and repayments stay with
[Lead applicant name].

**Consumer data.** Kept for [retention period] as the law and the National Bank require, then deleted from
the database and backups. The fingerprint key is destroyed, so no remaining fingerprint can be matched to a
Fayda number. Details: `04-test-plan.md`, "Data retention and deletion" and section 10.1.9.
