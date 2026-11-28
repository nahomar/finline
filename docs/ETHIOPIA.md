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
| The data protection law requires consent that is specific and provable, and data kept in Ethiopia | Proclamation 1321/2024 | Consent names lender, purpose and period, and sits in a tamper-evident log | Built; registration with the regulator not done |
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
