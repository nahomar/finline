# How the United States, Europe, Singapore, India, Brazil and Kenya handle this, and what we took

Checked on 28 November 2026. Where a fact comes from memory and not from a page read that day, it
says so. `docs/ROADMAP.md` has the longer story of how US credit reporting grew.

## The short answer

All three carry a person's repayment record between lenders, and all three learned the same
lessons: the person must see the record, fix it, stop it, and be told why a lender said no. FINline
already had most of these. What each place added, and we lacked, was protection for the
moments things go wrong: a stolen identity, a refusal, a forgotten consent, a biased model.

## United States: credit bureaus, the Fair Credit Reporting Act, and permissioned data

| What they do | In FINline |
| --- | --- |
| Three national bureaus hold files on most adults, fed monthly by lenders in one format (Metro 2) | Records stay with lenders and are asked for each time. One record format, with statuses since 0.9 |
| Consumer rights under the Fair Credit Reporting Act: a free copy of the file, disputes answered in 30 days, a freeze | Built: free self-view, 30-day disputes, lock |
| Initial fraud alert: lenders must take extra steps to confirm the person for a year (from memory) | **Taken in 0.9.** A fraud alert from the app or the phone menu. Every check then warns the lender |
| Identity theft block: a claim of identity theft keeps that information out (from memory) | **Taken in 0.9.** A dispute marked `identity_theft` leaves the loan out while open, and sets a fraud alert |
| Disputes travel between bureaus and lenders with standard reason codes (the e-OSCAR system, from memory) | **Taken in 0.9.** Seven standard dispute reasons, shown to the lender |
| Adverse action notice: a refused person is told the main reasons and may get a free report (from memory) | Built in 0.9: the refusal notice, in Amharic and English |
| Section 1033 "personal financial data rights": people direct banks to share their data with apps through standard interfaces | Similar idea, already built: a fresh consent per lender. The US rule itself is stayed by a court since October 2025 and being rewritten ([CFPB](https://www.consumerfinance.gov/compliance/compliance-resources/other-applicable-requirements/personal-financial-data-rights/), [Cozen O'Connor](https://www.cozen.com/news-resources/publications/2026/section-1033-compliance-date-open-banking-rule-enjoined-and-under-reconsideration), [Consumer Finance Monitor, Aug 2026](https://www.consumerfinancemonitor.com/2026/08/06/cfpb-sends-new-section-1033-open-banking-proposal-to-oira-for-review/)) |

## European Union: GDPR, the new consumer credit rules, and the AI Act

| What they do | In FINline |
| --- | --- |
| The second Consumer Credit Directive applies from 20 November 2026. When a decision is automated, the person may ask for a human to step in, have the assessment explained, and contest it ([European Commission](https://commission.europa.eu/topics/consumers/consumer-rights-and-complaints/consumer-financial-products-and-services/consumer-protection-financial-services_en), [EUR-Lex](https://eur-lex.europa.eu/eli/dir/2023/2225)) | **Taken in 0.9.** A refused person can ask for a person at the lender to review the decision. It becomes a case in that lender's queue, to answer in 30 days. The refusal notice says so |
| GDPR limits decisions made by machines alone, and the EU's top court has treated a bureau's score as such a decision when lenders lean on it (CJEU, SCHUFA case, December 2023, from memory) | Built: the score only advises, and every score carries its reasons |
| The AI Act counts credit scoring as high-risk AI: bias checks, records, human oversight. Its high-risk rules were moved to December 2027 ([Pinsent Masons](https://www.pinsentmasons.com/en-gb/out-law/news/rules-high-risk-ai-delayed-under-eu-omnibus-deal), [Euronews](https://www.euronews.com/2025/11/19/european-commission-delays-full-implementation-of-ai-act-to-2027)) | Built: logs, a silent challenger, drift alarms. **Taken in 0.9:** a fairness check (below) |
| Open finance law (FiDA) would have let people share any financial data by consent. It appears to be on the way out ([Open Banking Tracker](https://www.openbankingtracker.com/blog/state-of-fida-financial-data-access-regulation), [HSF Kramer](https://www.hsfkramer.com/notes/fsrandcorpcrime/2025-posts/eu-data-access-reg)) | A warning: a consent law with no working system behind it stalls. Ethiopia can start from a working system |

## Singapore: SGFinDex, licensed credit bureaus and the Veritas fairness method

| What they do | In FINline |
| --- | --- |
| SGFinDex: people use their national digital ID (Singpass) to consent to banks, insurers and government sharing their data. The exchange stores none of it; it only passes it on. Consent can be withdrawn at any time ([MAS](https://www.mas.gov.sg/development/fintech/sgfindex), [MAS FAQ](https://www.mas.gov.sg/-/media/mas-media-library/development/fintech/sgfindex/sgfindex---frequently-asked-questions-v9-_-20251218.pdf)) | The same design: Fayda for identity, records stay where they are. **Taken in 0.9:** a consent dashboard listing every lender allowed to look, with a withdraw for each, and a list of lenders that hold the person's loans |
| SGFinDex consent lasts a year and renews with use ([OCBC](https://www.ocbc.com/personal-banking/digital-banking/financialoneview-faqs)) | Ours lasts at most 30 days. Stricter; a longer consent would be needed for portfolio alerts (roadmap) |
| Since 2016, anyone who applies for credit may get a free bureau report within 30 days, approved or not, signing in with Singpass ([Association of Banks in Singapore](https://www.abs.org.sg/docs/library/abs-media-release_201603217653a29f299c69658b7dff00006ed795.pdf)) | Built: the self-view is always free. The refusal notice points to it |
| Credit bureaus are licensed by the central bank under the Credit Bureau Act, in force since 31 May 2021 ([Singapore Statutes](https://sso.agc.gov.sg/Act/CBA2016), [Allen & Gledhill](https://www.allenandgledhill.com/sg/publication/articles/18866/credit-bureau-act-2016-in-operation-from-31-may-2021-mas-issues-notices-for-licensed-credit-bureaus)) | The National Bank question in README is the same question |
| Veritas: an industry method, led by the central bank, to test credit scores for unfair treatment of groups ([MAS Veritas](https://www.mas.gov.sg/schemes-and-initiatives/veritas), [Veritas methodology](https://www.mas.gov.sg/-/media/MAS/News/Media-Releases/2021/%20Veritas-Document-1-FEAT-Fairness-Principles-Assessment-Methodology.pdf)) | **Taken in 0.9:** `python -m finline.fairness`, run on a consented research sample with group labels kept apart from the service |

## India: Account Aggregators and the Unified Lending Interface

Checked on 29 November 2026.

| What they do | In FINline |
| --- | --- |
| Account Aggregators: 17 licensed companies (Finvu, OneMoney, PhonePe and others) carry a person's bank and investment data from the bank to a lender, encrypted, without reading or keeping it. Since June 2026 Sahamati is their self-regulating body ([Sahamati](https://sahamati.org.in/), [Department of Financial Services](https://financialservices.gov.in/account-aggregator-framework)) | The same design: records stay with the lenders and are fetched once per consent. FINline also scores them, which India's system leaves to the lender |
| Scale: about 500 million consents fulfilled by September 2026; 2.88 billion accounts able to share; 8.4% of retail and small-business lending by value ([Sahamati newsletter](https://sahamati.org.in/varta-the-sahamati-newsletter-january-2026/), [Business Standard](https://www.business-standard.com/finance/news/nbfcs-lead-account-aggregator-consents-in-fy25-with-60-share-125100600872_1.html)) | A prototype with made-up lenders |
| The consent artefact: one standard signed record with the purpose, the data, the date range, how often, and until when | **Taken in 0.17:** the consent record (`docs/CONSENT.md`), with the date range and the number of checks enforced |
| Open technical standards, so many companies can build and compete | Not yet: FINline's API is its own. Publishing it as an open specification is the next step |
| The Unified Lending Interface: the central bank's own platform connecting lenders, by consent, to land records, tax filings and the KYC registry; 1.4 million loans by April 2025 ([IIM Bangalore](https://www.iimb.ac.in/sites/default/files/2025-09/digitalisation-bank-credit.pdf)) | Wider data is on the roadmap (`docs/ROADMAP.md`) |

## Singapore: forms filled from the national ID (Myinfo)

| What they do | In FINline |
| --- | --- |
| A bank's form has a "Retrieve Myinfo with Singpass" button. The Singpass app shows the person what will be shared; they approve with face or fingerprint, and the form comes back filled with government-verified details ([DBS](https://www.dbs.com.sg/personal/deposits/bank-with-ease/dbs-myinfo), [Singpass Myinfo FAQ](https://docs.developer.singpass.gov.sg/docs/products/singpass-myinfo/faq)) | **Taken in 0.17:** a lender names the details it wants; Fayda's own sign-in page shows them to the person, who agrees; the lender collects them once. Made-up details in the demo; the real route is untested against Fayda |

## Brazil: Open Finance, the positive register and Registrato

| What they do | In FINline |
| --- | --- |
| Open Finance: data sharing by consent, approved in the person's own bank app; 208 million active consents in July 2026. Since October 2026 each partner company that receives the data needs its own consent ([Let's Money](https://www.letsmoney.com.br/noticias/open-finance-208-milhoes-consentimentos-governanca/), [Rio Times](https://www.riotimesonline.com/brazil-open-finance-partner-consent-rules-22-october-2026/)) | Already the rule: one consent names one lender |
| Cadastro Positivo: on-time payments go to licensed bureaus automatically unless the person opts out ([Idec](https://idec.org.br/cadastro-positivo/perguntas-e-respostas)) | The opposite choice: nothing moves without the person's consent each time |
| Registrato: the central bank's free site where a person sees every loan they hold anywhere ([Serasa](https://www.serasaexperian.com.br/conteudos/registrato-saiba-como-monitorar-a-sua-vida-financeira-e-receber-valores-esquecidos-em-bancos/)) | Built: the person's own page is free |

## Kenya: three central credit bureaus

| What they do | In FINline |
| --- | --- |
| TransUnion, Metropol and Creditinfo hold central databases every lender reports to; people check by phone menu, text message or app, free once a year per bureau ([The Kenya Times](https://thekenyatimes.com/explainers/how-to-check-your-crb-status-in-kenya-and-find-out-if-you-are-blacklisted/), [Creditinfo Kenya](https://ke.creditinfo.com/?p=6249)) | No central copy, by design; the phone menu works on any phone, as Kenya's do |

## Where we were lacking, and what changed

| Lacking | Taken from | Now |
| --- | --- | --- |
| A scam victim could only lock everything | US fraud alert | `POST /v1/me/fraud-alert`, or 8 on the phone menu. Every check warns; nothing is refused |
| Disputes were free text | US standard dispute codes | Seven reasons; identity theft also sets an alert |
| A refused person could not ask for a human | EU consumer credit rules | `POST /v1/me/decisions/{consent}/review` → a case for the deciding lender |
| A person could not see or withdraw an active consent (the security review found this too) | Singapore SGFinDex | `GET /v1/me/consents` with a withdraw button; `GET /v1/me/holders` |
| No bias test of the score | Singapore Veritas, EU AI Act | `finline/fairness.py` |
| Consent was not one standard, signed record, and did not say how far back or how often | India's consent artefact, ISO/IEC TS 27560 | 0.17: `finline-consent/1`, enforced (`docs/CONSENT.md`) |
| A lender typed the applicant's details by hand | Singapore Myinfo | 0.17: filled from Fayda once, with the person's agreement |

## Not taken yet

- **A signed copy of the record the person can carry. Taken in 0.11.** The EU's digital identity wallet
  holds signed attestations a person shows anywhere. FINline now issues the record the same way
  (SD-JWT VC, delivered by OpenID4VCI) for Fayda's MOSIP-based wallets. The person shows only the facts
  they choose. A lawyer should still confirm the consent wording.
- **An independent body to hear appeals.** The US has the CFPB and Singapore has MAS supervising
  bureaus. In Ethiopia this is the National Bank's call.
- **Affordability.** Singapore caps unsecured debt by income, and EU lenders must check income and
  spending. FINline has no income data. A lender still does its own affordability check.
- **Longer consent for monitoring.** Both SGFinDex and the US rules allow about a year. Portfolio
  alerts would need it, with the person's clear agreement.
