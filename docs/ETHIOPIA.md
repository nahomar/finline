# Why this is harder in Ethiopia, and what the product does about it

Sources are listed at the end. "Built" means it is in the code and tested. "Not built" means it is not.

## What FaydaVerse is asking for, checked against the product

| What the brief asks | Status | Where |
| --- | --- | --- |
| A repayment record at one lender becomes visible to the next, with consent through Fayda | Built, with a stand-in for the Fayda check | `service.py`, `identity.py` |
| FaydaVerse provides identity and consent only | Followed | The service asks Fayda to confirm the person and records the consent |
| Lenders and the credit bureau keep the records | Followed | No loan record is stored; tested in `test_no_loan_details_are_stored` |
| Data stays in Ethiopia | Design follows it; hosting not yet set up | `Dockerfile` |
| Measure: applicants with no record who get a usable score | Built | Version 2 scores a single payment; `pilot.py` counts it |
| Measure: approval rate against a control group | Built | Random split in `pilot.py` |
| Measure: on-time repayment of first instalments | Built | `pilot.py` |
| Measure: time to decision and consents completed | Built | `pilot.py` |

The brief cites a study in which the best-scored borrowers defaulted 2.8 times less than the
worst. On 263,491 real applicants our scorecard reached 3 times and the larger model 6 times.

## Where the problems are (checked November 2026)

What changed in 2026, with numbers. Sources are at the end of this section.

| Problem | Evidence | Who has to fix it |
| --- | --- | --- |
| No private credit bureau is licensed. The national one mainly covers banks, not digital lenders | The National Bank's National Digital Payments Strategy 2026-2030 (launched 9 December 2025; the copy on the National Bank's site is still marked draft). Its baseline says: "No private digital credit reference bureaus licensed in Ethiopia", and the national bureau "primarily caters to banks". Action 13 widens the national bureau to digital lenders within 24 months. Action 14 sets a framework for a private bureau within 6 months | The National Bank. FINline can be ready when the framework comes |
| No law for digital lending yet | The same strategy gives the National Bank 24 months to write directives for digital lending (Action 75). A 2025 Addis Ababa University law thesis (Desalegn Nida) names the lack of rules made for digital lending, and gives "exorbitant fees like 730% APR" and unfair debt collection as risks borrowers face | The National Bank |
| Mobile loans are growing fast, and some borrowers are struggling | telebirr lent 19.51 billion birr in 2025/26 (Ethio telecom results); the FaydaVerse brief says 5.65 million people borrowed on telebirr that year. In the year reported in August 2025, 6.88 million customers borrowed 13.2 billion birr. Michu passed 60 billion birr over 3.2 million loan accounts (both counted since launch; July 2026). In July 2026 Dashen said it had begun suing borrowers who did not repay digital loans. We found no published default rate for telebirr loans or Michu | Lenders and the National Bank. FINline shows loans open elsewhere, which is the missing piece |
| Borrowers pay a price | IPA survey of 1,000 digital-finance users (published September 2026; the report says it is not representative): among mobile-loan users, 12% failed to repay a loan in the past 12 months, 10% regretted the debt, 24% cut food spending to repay. 15% had several loans at once, and they were significantly more likely to have defaulted. Only 34% fully trust mobile loan providers | Everyone. FINline can warn lenders about stacked loans and never helps collection |
| Lending is about to grow | The National Bank removed the cap on credit growth in July 2026 and raised its policy rate from 15% to 16% | Not a problem: more lending means more need for a record |
| Small businesses cannot borrow without land or buildings | 2.29 million micro, small and medium businesses; only 11% have access to finance (UNCDF). A 2026 study reported by The Reporter says only 1.9% of small businesses have formal credit, and puts the financing gap at 2.6 trillion birr counting informal businesses (1 trillion birr for registered ones) | Lenders. A repayment record is a way to lend without collateral |
| Fayda does not reach everyone yet | More than 52 million registered by November 2026 (52.4 million on 15 October). The plan is 90 million by 2027 (Biometric Update, August 2026). Over 194 million eKYC verifications by 24 August 2026. Bank customers outside 27 city administrations and Harari had until 9 November 2026 to link their accounts; after that, withdrawals and transfers are blocked until they do (deposits still arrive) | The ID programme. FINline cannot serve a person without Fayda |
| Every Fayda check costs money | FaydaVerse has charged banks and other institutions for authentication since August 2026. A FaydaVerse director put the fee at "five to 10 cents" (Capital, 18 Oct 2026). The report does not say whether these are US cents or birr cents (santim); not verified | FaydaVerse sets the price. FINline uses one check per consent. Ask FaydaVerse for the price list |
| Half of adults have no account | 49% of adults had an account in 2024, up from 46% in 2021 (Global Findex 2025, as reported by Shega) | Banks and telecoms. Regular payments (bills, rent, Equb) give the rest a record |
| Savings and credit cooperatives sit outside the National Bank | Cooperatives Proclamation No. 1416/2026, approved in May 2026; the Ethiopian Cooperative Commission is their regulator. In March 2026 Capital reported that the National Bank is studying, with the Commission, how to bring them under its oversight | Government. FINline must accept their files as they are |
| War cuts the network | On 25 September 2026 telecom and internet were reported cut in Tigray, as fighting spread to Afar and Amhara | Nobody quickly. A person must be able to approve at a branch or by fingerprint when the network is down |
| A way to test with real people now exists | The National Bank's Regulatory Sandbox Directive FS/01/2026 (read in full) came into force on 17 November 2026. A financial institution may apply alone or jointly with others; so may a firm that has applied for a licence or to be named a new kind of financial institution. A test lasts at most 12 months; one extension of at most 12 months is possible. Calls open at least twice a year. The application fee is not refundable: 100,000 birr for a bank, 75,000 for an insurer, 50,000 for a microfinance institution, 35,000 for others | FINline applies (drafts in `docs/sandbox/`). Our reading of Article 2.1: FINline is not a financial institution, so it must apply jointly with one, or after applying for a licence. A lawyer should confirm |
| Consent must be specific and informed, with evidence kept; sending data abroad is restricted | Personal Data Protection Proclamation 1321/2024, enforced by the Ethiopian Communications Authority (Legal 500 guide, March 2026). The proclamation itself, read on 30 Nov 2026 (Federal Negarit Gazette, 30th Year No. 35, 24 July 2024, from eca.et), requires storage in Ethiopia: "Every data controller or data processor shall ensure the storage, on a server or data center located in Ethiopia, of personal data collected or obtained locally" (Art. 22(1)); sending sensitive personal data abroad needs the Authority's prior approval (Art. 22(3)). The Legal 500 guide we read earlier said otherwise and was wrong | FINline: hosting in Ethiopia (required) and registration are still open |

### What we need others for, and what we can do alone

Needs others:
- Real Fayda access (FaydaVerse credentials) and the price per check.
- Lenders willing to answer: above all telebirr's partner banks, who hold the largest record.
- The National Bank: the sandbox, and a place under the private-bureau framework.
- Ethio telecom or Safaricom for the phone menu and SIM-swap alerts.
- Native speakers for Afaan Oromoo, Tigrinya and Somali.

Can do alone, now:
- Accept every lender's own file as it is (any columns, Ethiopian dates). In progress.
- A sandbox application ready for the first call, with a test plan that uses the directive's rules (explicit written consent, a notice that the product is being tested, incident report within 24 hours).
- Show lenders the loans a person has open elsewhere, and flag loan stacking. Built.
- Keep the record working when the network is down: approval at a branch, a lender's retry. Partly built.
- A record from regular payments for people with no loan. Built.
- Prove the score is fair across regions, women and men, and city and country. Partly built (`fairness.py`).

Sources for this section:
Each source below was opened and read on 29 November 2026 (the IPA and Mondaq lines in an earlier check that day).

- National Bank, National Digital Payments Strategy 2026-2030, read in full (Actions 13, 14 and 75, and the targets table). The National Bank's page (https://nbe.gov.et/ndps/) still calls it a draft and links this copy: https://nbe.gov.et/wp-content/uploads/2025/12/NATIONAL_DIGITAL_PAYMENT_STRATEGY_2026-2030_Draft_Document.pdf . A second copy without the "draft" mark has the same text: https://nbe.gov.et/wp-content/uploads/2025/12/Ethiopia_NDPS_Draft_F.pdf
- Launch on 9 December 2025: ENA, https://www.ena.et/web/eng/w/eng_7879526 ; AllAfrica (French), https://fr.allafrica.com/stories/202512090465.html
- National Bank, monetary policy committee, 13 Jul 2026 (credit cap removed, policy rate up 1 point): https://nbe.gov.et/wp-content/uploads/2026/07/PR_0713_MPC_E.pdf
- Capital, 19 Jul 2026, cap lifted, rate from 15% to 16%: https://capitalethiopia.com/2026/07/19/central-bank-replaces-lending-cap-with-targeted-reserve-policy/
- Tech Africa News, 23 Jul 2026, Ethio telecom 2025/26 results (19.51 billion birr of telebirr loans): https://techafricanews.com/2026/07/23/ethio-telecom-reports-record-revenue-growth-tops-90-million-customers/
- KAMA portal, FaydaVerse brief (5.65 million telebirr borrowers in 2025/26): https://apply.kama.et/enterprises/faydaverse-digital-solutions-enterprise
- Addis Insight, 1 Aug 2025, 6.88 million customers and 13.2 billion birr: https://addisinsight.net/2025/08/01/telebirr-lent-13-2-billion-birr-in-one-year-but-borrowers-say-theyre-paying-the-price
- Birr Metrics, 11 Jul 2026, Michu passes 60 billion birr: https://birrmetrics.com/michu-digital-loan-disbursements-top-60-billion-birr/
- Birr Metrics, 27 Jul 2026, Dashen takes digital loan defaults to court: https://birrmetrics.com/dashen-takes-the-fight-against-digital-loan-defaults-to-court/
- IPA, Ethiopia 2025 Financial Consumer Protection Survey: https://poverty-action.org/sites/default/files/2026-09/Ethiopia-2025-Financial-Consumer-Protection-Survey-FCPS.pdf
- Desalegn Nida, "Legal Protection for Mobile Money Borrowers in Ethiopia: Analyzing Predatory Lending Practice", Addis Ababa University, 2025 (abstract read; full thesis not read): https://etd.aau.edu.et/handle/123456789/6264
- UNCDF Ethiopia (2.29 million MSMEs, 11% with access to finance): https://www.uncdf.org/where-we-work/ethiopia ; The Reporter, 14 Mar 2026, 2.6 trillion birr gap: https://www.thereporterethiopia.com/49689/
- Biometric Update, 24 Aug 2026, Fayda nears 50 million (90 million plan; 194 million eKYC): https://www.biometricupdate.com/202608/fayda-digital-id-nears-50m-enrollments-as-adoption-reshapes-ethiopias-economy ; Capital, 1 Nov 2026, more than 52 million: https://capitalethiopia.com/?p=83820
- Capital, 18 Oct 2026, FaydaVerse begins charging (fee; 52.4 million on 15 October): https://capitalethiopia.com/2026/10/18/faydaverse-begins-charging-banks-for-digital-id-verification/
- Godwin Kirimi, 28 Oct 2026, bank-linking deadline extended to 9 November 2026: https://godwinkirimi.substack.com/p/ethiopia-extends-digital-id-banking
- Shega, 23 Jul 2025, Findex 2025 and Ethiopia (49% in 2024): https://shega.co/news/findex-2025-and-ethiopias-digital-financial-leap-momentum-without-maturity
- Capital, 29 Mar 2026, NBE moves to regulate SACCOs: https://capitalethiopia.com/2026/03/29/nbe-moves-to-regulate-saccos-pension-funds/ ; Capital, 25 Oct 2026, Cooperatives Proclamation 1416/2026: https://capitalethiopia.com/2026/10/25/cooperatives-prepare-to-enter-investment-sector-under-new-proclamation/
- Al Jazeera, 25 Sep 2026, fighting and blackout in the north: https://www.aljazeera.com/news/2026/9/25/fighting-in-northern-ethiopia-spurs-fears-of-blackout-and-blockade
- National Bank, Regulatory Sandbox Directive FS/01/2026, read in full (Articles 2.1, 7.1, 12, 15.1, 18, 29, 31): https://nbe.gov.et/wp-content/uploads/2026/11/FS-01-2026-Regulatory-Sandbox-Directive.pdf ; Capital, 17 Nov 2026: https://capitalethiopia.com/2026/11/17/central-bank-opens-regulatory-sandbox-for-fintechs-and-banks-to-test-new-products/ ; Ethiopia Today, 20 Nov 2026: https://ethiopiatoday.net/national-bank-of-ethiopia-implements-regulatory-sandbox-directive-for-financial-innovations/
- 5A Law Firm, data protection law guide, 30 Mar 2026 (Legal 500; also on Mondaq): https://www.legal500.com/intelligence/ethiopia/privacy/ethiopian-personal-data-protection-law-proclamation-1321-2024-business-compliance-guide

## Pain points and answers

| Pain point in Ethiopia | Evidence | What the product does | Status |
| --- | --- | --- | --- |
| The largest record sits with one lender. 5.65 million people borrowed on telebirr without collateral in 2025/26 and the record stays there | FaydaVerse brief | A lender only receives if it also answers, and the answering lender earns part of each fee | Rule built. Getting telebirr's lenders to join is the main open question |
| Fraudsters phone people and ask for their code, often saying it is "to link your account to Fayda" | Federal Police, Oct 2026: 658 victims, over 200 million birr | The person approves on their own phone menu or signed-in page. A lender's system cannot send the code at all, so a caller who gets it cannot use it through a lender. The message names the lender and purpose and says never to read the code to a caller | Built |
| Rings use many SIMs and phones under other people's names | Same case: 114 phones, 478 SIM cards, 37 suspects | Links people who share a handset or number and flags groups, without storing the number | Built; thresholds untested on real data |
| Families share one phone | Common practice; fewer than one in four people has a smartphone | Two or three people on one phone is noted as normal. Only four or more is a warning | Built |
| A stolen or swapped SIM receives the code | Known fraud method | If the operator reports a SIM change within 7 days, the lender is told to confirm the person another way | Built; needs an operator feed |
| Most phones are basic phones | Smartphones under 25% | Approval by menu code, no internet needed | Built; not yet connected to an operator |
| Many people do not read English, and some do not read | Four working languages named in the brief | Short numbered menus; wording kept simple | English, and draft Amharic for the menu, messages, reasons and the person's page. Every menu screen is checked to fit a basic phone: Ge'ez script switches the phone to two-byte text, so a screen holds about 80 characters instead of 182, and a text message 70 instead of 160. Afaan Oromoo, Tigrinya, Somali and a voice line are not built |
| Fingerprints fail for some people | FaydaVerse challenge 01 exists because checks fail: 30,000+ cases a day | Consent works by code as well as fingerprint | Built for code; fingerprint is Fayda's part |
| Not everyone is registered. 52.4 million people have Fayda | Capital, Oct 2026 | Nothing: a person without Fayda cannot use FINline | A real limit, mostly rural |
| Lender systems are old and differ | Economics Association paper, 2025 | One file format. A daily file works where a live link is not possible | Built |
| Power and internet go down | Common | One lender being unreachable does not block the answer from others; the result says who did not answer | Built, with a retry: `python -m finline.jobs` asks again the lenders that were down |
| People borrow from several apps at once and no lender can see it | Central bank strategy; Economics Association paper | Shows loans open elsewhere; flags three or more new loans in 90 days. On real data those people defaulted 2.9 times as often | Built |
| Fraud is rising. Banks lost 1.3 billion birr to fraud in 2023/24, at 28 of 31 banks | NBE report via stockmarket.et | Lenders can report fraud; anyone linked to a reported person is flagged | Built |
| Each Fayda check now costs money: 5 to 10 cents per authentication since August 2026 | Capital, Oct 2026 | One Fayda check per consent, and a consent lasts up to 30 days, so repeat checks need no new authentication | Built |
| Linking accounts to Fayda blocked salaries and savings for people who missed deadlines | Oct 2026 reporting | Nothing here blocks money. A lock is chosen by the person and they can lift it at once | Built |
| The data protection law requires consent that is specific and informed, with evidence kept, and restricts sending data abroad | Proclamation 1321/2024 | Consent names lender, purpose and period, and sits in a tamper-evident log | Built; registration with the regulator not done |
| The national credit bureau cannot yet be checked for digital loans | Digital Frontiers, Feb 2026 | Works beside the bureau and keeps reporting to it | Reporting link not built |
| Dates: people use the Ethiopian calendar | Everyday practice | Dates shown to people (menu, messages, their own page) are in the Ethiopian calendar, in Addis Ababa time | Built |
| Interest-free (Islamic) finance uses different contracts | ZamZam and others offer it | The record format holds payments and due dates only, with no interest field, so it fits | Built by design; untested with such a lender |

## The National Bank's rules this follows

Read in full on 28 November 2026: the Credit Reference Bureau Directive CRB/02/2019 and the Financial Consumer
Protection Directive FCP/01/2020 (both scanned; text read by OCR and checked against the page images).

| Rule | What it says | What the product does |
| --- | --- | --- |
| CRB 8.1 | Every lender must check the National Bank's Credit Reference System before any loan | FINline adds to that check. It never replaces it |
| CRB 7.12 | Data obtained from the national system may not be passed to anyone else | Lenders answer only from their own records; the onboarding answers and the README say so |
| CRB 7.1 | Lenders need "written and signed off" consent to share credit information | Consent through a Fayda check, logged and tamper-evident. Whether it counts as "written and signed off" is a question for a lawyer |
| CRB 9.1-9.2 | A lender must answer a borrower's dispute within 5 working days | Disputes carry a 5-working-day answer date; the entry is left out of scores meanwhile |
| FCP 5.5.3 | Complaints: a tracking number, and a written outcome within 10 business days | Complaints and human reviews: a case number and a 10-working-day answer date |
| FCP 5.4.7 | Data used only for its original purpose, or with explicit, informed consent | One consent per lender and purpose; alerts need their own separate consent |
| FCP 5.3.8 | No unsolicited pre-approved offers of credit | Alerts are for looking after an existing loan, never for offers |
| CRB 6.1.7 | The national system keeps positive records at least 10 years, negative ones at most 7 | A clean repayment counts for 10 years; a bad one stops counting after 5 |
| CRB 4.4.2, FCP 5.4.9 | A borrower can see their own data free of charge | The person's own view is always free |

Neither directive sets how long a consent may last, mentions private credit services, or covers alerts. Questions
for a lawyer: whether carrying credit information between lenders outside the national system needs a licence or a
designation; whether a Fayda-verified consent counts as "written and signed off"; banking secrecy; whether a daily
alert is a permitted "periodic portfolio review" (CRB 7.14.2); and whether both directives still stand under the
2025 proclamations that replaced the laws they were made under.

## What I found wrong in my own earlier build

1. The first demo had the applicant read a code aloud to the loan officer. That is exactly the
   habit fraudsters exploit. Approval on the person's own phone is now the main route, and since 0.10 the
   only one: a lender's system cannot send the code in real use.
2. The first score needed three payments on record, which would have failed the brief's first
   measure for many people. Version 2 scores a single payment.
3. A "sudden jump in loan size" warning sounded sensible but showed no extra risk on real data. Removed.
4. Device and phone links are new personal data. Only keyed fingerprints are kept, but the consent
   wording must tell people, and a lawyer should confirm it before the pilot.

## Sources

- KAMA portal, FaydaVerse challenges: https://apply.kama.et/enterprises/faydaverse-digital-solutions-enterprise
- Capital, 17 Oct 2026, 658 defrauded of more than 200 million birr: https://capitalethiopia.com/2026/10/17/658-ethiopians-defrauded-of-more-than-200-million-birr-in-banking-scams/
- Capital, 18 Oct 2026, FaydaVerse begins charging banks: https://capitalethiopia.com/2026/10/18/faydaverse-begins-charging-banks-for-digital-id-verification/
- stockmarket.et, 25 Apr 2025, 28 banks report 1.3 billion birr fraud losses: https://www.stockmarket.et/28-banks-in-ethiopia-report-losses-of-1-3-billion-birr-due-to-fraud/
- Godwin Kirimi, 28 Oct 2026, digital ID banking deadline extended: https://godwinkirimi.substack.com/p/ethiopia-extends-digital-id-banking

## The National Bank's draft digital payments strategy, read in full (30 November 2026)

National Bank of Ethiopia, "National Digital Payments Strategy 2026-2030", marked DRAFT, © 2025, 133 pages
(nbe.gov.et/wp-content/uploads/2025/12/NATIONAL_DIGITAL_PAYMENT_STRATEGY_2026-2030_Draft_Document.pdf). It names no company.

| Action | What it plans | Timeline | Where FINline stands |
| --- | --- | --- | --- |
| 11 | A data exchange framework: data protection, exchange protocols, security standards, consent management, dispute resolution. "valuable financial data is largely siloed within individual institutions" | 12 months | Built to it: signed consent records, disputes on a clock |
| 12 | Shared infrastructure for "safe and secure consent management and data exchange"; consent "secure, transparent, and auditable"; data shared only "with their explicit and revocable permission" | 12 months | This is FINline's core |
| 13 | Expand the NBE credit reference bureau, which today "mainly covers banks; digital lenders/MFIs not integrated", with alternative data | 24 months | FINline adds to the bureau check, never replaces it |
| 14 | A framework for a private-sector-led credit reference bureau ("Quick Win"); baseline "No private digital credit reference bureaus licensed in Ethiopia"; target "1 licensed private credit reference bureau operational under the framework"; at minimum "right of access, right to dispute/correct, and protection of consumer data/consent" | 6 months | The licence FINline would seek after the pilot |
| 15 | A Fayda authentication service for private firms, for steps from opening an account to "consenting to share financial data" | not read here | FINline's consent runs on Fayda |

Timelines count from the strategy's adoption, which this draft does not date.
