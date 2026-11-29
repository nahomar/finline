# How other countries share credit data: a world study for FINline

Researched 29 November 2026 with web searches and the pages they found. This goes deeper than
`docs/ABROAD.md` and does not repeat its tables. Every number has a source at the end of its country
section. "Not verified" means I could not find a source I trust for it. Where a fact comes only from
a news report of a report, it says so. A few well-known launch dates were written from memory and not checked
that day; each is marked "from memory".

Words used here:

- **Bureau**: a company or central-bank office that keeps a copy of everyone's loans.
- **Full-file** or **positive data**: on-time payments are reported too, not only defaults.
- **Negative-only** or **blacklist**: only defaults and late payments are reported.
- **Opt-in**: nothing is shared unless the person says yes. **Opt-out**: shared unless the person says no.
- **Furnisher**: a lender (or utility, or telco) that sends data.

Contents: India, Singapore, Brazil, Kenya, Nigeria, Ghana, Rwanda, Philippines, Indonesia, China, United Kingdom, Australia,
South Africa, Pakistan, Thailand, Egypt, Morocco, Mexico and Colombia, other countries in short (Uganda, Tanzania, Bangladesh,
Sri Lanka, Malaysia), then the cross-country sections: what success shares, what failure shares, a summary table, what FINline
should copy and avoid, what it does that others do not, the five biggest risks, and how these systems pay for themselves
(prices, margins and funding, with lessons for FINline's business model).

---

## India

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Credit bureaus (4 licensed: TransUnion CIBIL, Experian, Equifax, CRIF High Mark) | Private companies | Law in 2005; first licence under it (Experian) in 2010 | Credit Information Companies (Regulation) Act 2005 (CICRA); Reserve Bank of India (RBI). New consolidated RBI Credit Information Companies Directions, 28 Nov 2025 |
| Aadhaar eKYC | UIDAI (government) | Aadhaar Act 2016 (from memory) | Aadhaar Act; Supreme Court limits, 2018; amendment 2019 |
| Account Aggregators (AA): consent managers that carry financial data from a bank to a lender | Licensed private companies (17), plus Sahamati, the industry body | RBI rules 2016; network went live 2 Sep 2021 with 8 banks, of which only 4 were live on day one | RBI NBFC-AA Directions (2016, replaced by new Directions dated 28 Nov 2025). Sahamati recognised as self-regulatory body in 2026 |
| OCEN (Open Credit Enablement Network): open protocol for embedding loans in apps | iSPIRT, a volunteer think tank | 2020 (from memory) | No law; a technical standard |
| ULI (Unified Lending Interface): central-bank platform connecting lenders to land records, tax and other data by consent | RBI Innovation Hub | Pilot Aug 2023 (from memory); launched Aug 2024 | RBI |

### 2. How identity is used

- Aadhaar is a 12-digit number with biometrics. eKYC sends name, address, photo to a bank after a fingerprint or one-time code.
- On 26 September 2018 the Supreme Court (Puttaswamy) upheld Aadhaar but struck down Section 57, which let private
  companies demand it. Fintech lenders lost easy eKYC overnight. Bank accounts did not need to be linked to Aadhaar.
- The Aadhaar and Other Laws (Amendment) Act 2019 (in force 24 July 2019) brought back private use, but only "voluntary",
  and only for entities UIDAI approves. Critics say "voluntary" and "informed consent" are not defined in the Act.
- Credit bureaus do **not** key on Aadhaar. They match on name, date of birth, address, phone, PAN (tax number) and other
  IDs. Account Aggregators link accounts by mobile number and the bank's own customer check, not by Aadhaar.

### 3. Consent model (Account Aggregator)

- Opt-in, one consent per lender per purpose. The consent is a signed "consent artefact" with purpose, data types,
  date range, how often (one time or periodic), how long the lender may keep data, and expiry.
- **The consent screen is shown by the Account Aggregator's own app, not by the lender.** The lender only sends a request.
- All consents are revocable. Sahamati's community guideline says no consent artefact can be "irrevocable".
  If a person revokes, what happens to data already given to the lender is between the lender and the person.
- The AA is "data-blind": it moves encrypted data and cannot read or keep it.
- Credit bureaus work the other way: lenders must report everyone (no opt-in), and a lender pulls a report
  with the borrower's consent on the loan application.

### 4. Data scope and who reports

- Bureaus are full-file. Every "credit institution" (banks, non-bank lenders, microfinance) must be a member of all
  four bureaus and report. Since 1 January 2025 they must report every 15 days, not monthly.
- AA carries bank statements, deposits, investments, insurance, pensions, tax data. Data providers are called FIPs.
- Small institutions join AA through technology service providers that sell a ready-made connection.

### 5. Money

- Bureaus: lenders pay per report. Consumers get one free full report a year from each bureau (RBI rule, not checked line by line here).
- Account Aggregator: until November 2026 the bank that supplied the data (FIP) got no share of the fee. Sahamati set up
  a committee on pricing for FIPs (terms of reference undated; published November 2023). From 1 December 2026 (moved
  from 1 November; Business Standard, 26 Oct 2026) institutions that fetch data through the AA network pay a standard
  fee, shared between the data provider, the AA and Sahamati, on one bill from the AA. For a seven-month bank statement
  the lender pays ₹5.88 to ₹6.55 per account successfully shared: ₹2.80 to the bank and 40 paise to Sahamati, the rest
  to the AA. A bank is paid only if at least 80% of its answers succeed each month (Business Standard, 13 Oct 2026;
  read on 29 Nov 2026). See "How these systems pay for themselves" below.
- Penalty for errors: since an RBI circular of 26 October 2023 (in force after six months), a lender or bureau
  that leaves a complaint unresolved for more than 30 days pays the person ₹100 per day. The lender gets 21 of the
  30 days, the bureau 9. Payment is due even if the record turns out to be correct.

### 6. Scale and speed

| Measure | Number | Date |
| --- | --- | --- |
| AA consents fulfilled, total | 450.7 million → 627.6 million | Apr 2026 → Oct 2026 (Sahamati dashboard) |
| AA consents fulfilled, per month | 19.3 to 44.8 million; 32.5 million in Oct 2026 | Apr-Oct 2026 |
| Accounts linked, total | 372.6 million | 31 Oct 2026 |
| Data deliveries per month | 406.6 million | Oct 2026 |
| Lending enabled through AA | ₹3.82 lakh crore in financial year 2025/26 | Sahamati, 2 Sep 2026 |
| Cumulative consents | 100 million | Aug 2024 (Business Standard) |
| ULI lenders | 36 (Dec 2024) → 64 (12 Dec 2025: 41 banks, 23 non-banks) | Business Standard |
| ULI loans | over 600,000 loans, ₹27,000 crore (Dec 2024); over 1.4 million loans, ₹65,000 crore (Apr 2025) | RBI via Business Standard / Financial Express |

Speed: AA took about three years (Sept 2021 to Aug 2024) to reach 100 million consents, then about two more years
to pass 600 million. The rules were written in 2016, so from law to scale took about eight years.

### 7. What worked

- One standard consent record, signed, used by every company. It let 17 competing AAs and hundreds of lenders
  work together.
- Data-blind design: the middle company cannot read the data, which made banks and the public more willing.
- Full-file bureaus with mandatory reporting by all regulated lenders. MFIN (the microfinance industry body) uses
  bureau data to enforce its limits on how many lenders one borrower may have (see 8).
- A money penalty for slow dispute handling (₹100 a day). It gives both lender and bureau a reason to fix errors fast.

### 8. What failed or backfired

- **Free-rider data providers.** Banks that supplied data got no share of the fee until November 2026. Industry presentations blame
  bank (FIP) downtime and legacy systems for failed fetches. A Sahamati deck notes that only 8 lenders, covering
  about 62% of consents, even report success rates. One vendor says about 60% success is "reasonably good" (no
  source given; not verified). The paid standard fee came only in November 2026, five years after launch.
- **Disputes grow with scale.** Complaints to the RBI Ombudsman about credit bureaus went from 1,039 (2022/23) to
  3,847 (2023/24) to 4,585 (2024/25), over 84% about wrong reporting or score mismatch (news report of the
  RBI annual report; table not checked in the PDF).
- **Over-indebtedness from multiple lenders.** In Andhra Pradesh in 2010 many microfinance lenders lent to the
  same women. The state government cited about 50 suicides (other reports say over 120; the cause is disputed).
  An ordinance on 15 October 2010 stopped collections and the state's microfinance sector collapsed.
  In July 2024 MFIN set a ₹2 lakh debt cap and at most 4 lenders per borrower; later reports say 3.
  Business Standard, reporting an RBI report, put the share of borrowers with three or more lenders at 11.7% in 2025.
- **Illegal loan apps.** The RBI's working group (report 18 Nov 2021) found about 600 of 1,100 lending apps were
  illegal. It reported harassment, data theft and abusive collection. Rules for digital lending followed in 2022.
- **Biometric exclusion.** A randomised study in Jharkhand (Muralidharan, Niehaus, Sukhtankar, NBER 26744, 2020,
  15.1 million people) found that requiring Aadhaar fingerprint checks for food rations caused a "non-trivial"
  rise in people excluded and in their costs, with little drop in theft in the first phase.
- **Rule reversal.** The 2018 court ruling cut off private eKYC overnight; lenders had built on it. It took a law
  change (2019) to restore a narrower, "voluntary" path.
- **Slow uptake of the optional platforms.** OCEN stayed small (an iSPIRT post claims 5,641 loans in Q1 2025;
  not independently verified). ULI adoption was "slower than expected"; bankers blame weak digital land records
  and slow large banks (Business Standard, 27 Aug 2025).

### 9. Lesson for FINline

Pay the lenders that answer from day one: India's data providers were unpaid for five years and fetches failed.
Copy the signed consent record and the per-day penalty for slow disputes, and measure the share of requests that
actually return data.

### Sources (India)

- Sahamati ecosystem dashboard (figures as on 31 Oct 2026): https://sahamati.org.in/?p=2028
- Sahamati home page (SRO recognition): https://sahamati.org.in/
- Business Standard, 6 Oct 2025, NBFCs lead AA consents: https://www.business-standard.com/finance/news/nbfcs-lead-account-aggregator-consents-in-fy25-with-60-share-125100600872_1.html
- Business Standard, 20 Aug 2024, 100 million consents: https://business-standard.com/finance/news/account-aggregator-ecosystem-clocks-100-million-consents-on-framework-124082000869_1.html
- PIB, Ministry of Finance, 2021 launch: https://pib.gov.in/PressReleasePage.aspx?PRID=1753713
- YourStory, Sept 2021, eight banks join: https://yourstory.com/2021/09/new-open-digital-financial-platform-account-aggregator
- RBI NBFC-AA Directions: https://www.rbi.org.in/scripts/BS_ViewMasDirections.aspx?id=12936
- Sahamati consent request guideline CR001 (revocable): https://sahamati.org.in/aa-community-guidelines-v1/consent-request-management
- Sahamati Pragati session on success rates, 10 Sep 2025: https://sahamati.org.in/wp-content/uploads/2025/10/Pragati-Session-__-Strategies-to-boost-AA-success-rates-__-10th-Sept-2025-__-Website-Update-1.pdf
- Perfios blog on AA failures (vendor): https://perfios.ai/resources/blogs/the-hidden-cost-of-account-aggregator-failures-why-lenders-need-smart-routing-solutions/
- Sahamati FIP pricing committee terms, 2023: https://sahamati.org.in/wp-content/uploads/2023/11/Pricing-FIPs-Committee-ToR.pdf
- CA Alley (citing Business Standard), 14 Oct 2026, standard fee from 1 Nov 2026: https://caalley.com/news-updates/indian-news/explained-what-is-account-aggregator-framework-and-how-does-it-work
- B2B lending guide (vendor price estimate): https://javajack.github.io/b2b-lending-india/04-integrations/account-aggregator/
- RBI circular RBI/2023-24/72, compensation for delayed correction: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12554&Mode=0
- CIBIL, compensation framework: https://www.cibil.com/framework-for-compensation
- KNN India, RBI Ombudsman report FY25, CIC complaints: https://knnindia.co.in/news/newsdetails/sectors/financefintech/rbi-ombudsman-complaints-jump-1355-in-fy25-cic-grievances-hit-3-year-high-rbi-report
- RBI Annual Report of Ombudsman Scheme 2024-25: https://rbi.org.in/Scripts/PublicationsView.aspx?id=23441
- RBI Credit Information Companies Directions 2025: https://website.rbi.org.in/documents/87730/134834930/Reserve+Bank+of+India+%28Credit+Information+Companies%29+Directions%2C+2025.pdf/47109aaa-7045-a4ea-bd37-385e6d9bb41e
- Tally Solutions, bureaus and fortnightly reporting: https://tallysolutions.com/business-guides/credit-bureaus-india-business-guide/
- BiometricUpdate, Sept 2018, Supreme Court strikes private use: https://www.biometricupdate.com/201809/supreme-court-upholds-aadhaar-but-strikes-down-required-use-by-private-sector
- Vinod Kothari, 2019 Aadhaar ordinance and voluntary use: https://vinodkothari.com/2019/03/aadhaar-ordinance-paving-way-for-use-of-voluntary-aadhaar-by-private-companies/
- Muralidharan, Niehaus, Sukhtankar, NBER WP 26744 (2020): https://www.nber.org/papers/w26744.pdf
- Ideas for India, Drèze rejoinder: https://www.ideasforindia.in/topics/poverty-inequality/balancing-corruption-and-exclusion-a-rejoinder.html
- RBI Working Group on Digital Lending report, 18 Nov 2021: https://rbi.org.in/Scripts/PublicationReportDetails.aspx?ID=1189
- Jurist, Nov 2021, 600 of 1,100 apps illegal: https://www.jurist.org/news/2021/11/india-central-bank-working-group-recommends-new-law-to-prevent-illegal-digital-lending/
- Moneylife, MFIN guardrails (₹2 lakh, 4 lenders): https://moneylife.in/article/microfinance-indebtedness-should-be-limited-to-rs2-lakh-per-borrower-with-maximum-4-lenders-mfin/74606.html
- Business Standard, 30 Jun 2025, indebtedness 11.7%: https://www.business-standard.com/finance/news/microfinance-borrower-indebtedness-declines-despite-rise-in-stressed-assets-125063001128_1.html
- CGD, Andhra Pradesh crisis: https://cgdev.org/blog/when-indian-elephants-fight
- Taylor and Francis / Enterprise Development and Microfinance, AP crisis causes: https://doi.org/10.3362/1755-1986.2012.020
- Business Standard, ULI lenders 64: https://www.business-standard.com/finance/news/lenders-onboarded-on-uli-rises-to-64-from-36-last-year-125122900906_1.html
- Business Standard, 27 Aug 2025, ULI slow adoption: https://www.business-standard.com/industry/news/big-banks-slow-adoption-weak-land-records-stall-uli-scale-up-bankers-125082700907_1.html
- Business Standard, Dec 2024, 600k ULI loans: https://business-standard.com/amp/economy/news/over-600k-loans-worth-rs-27-000-cr-disbursed-on-uli-platform-rbi-report-124122600872_1.html
- Financial Express via Magzter, ULI 1.4 million loans: https://www.magzter.com/en/stories/newspaper/Financial-Express-Lucknow/ULI-FACILITATED-OVER-14-MN-LOANS-WORTH-65K-CR-SAYS-RBI
- iSPIRT on OCEN (promotional): https://pn.ispirt.in/tag/indiastack-apis/
- Business Standard, Jul 2024, OCEN awaits its UPI moment: https://www.business-standard.com/companies/start-ups/credit-on-ondc-and-ocen-awaits-their-upi-moment-as-deployment-begins-124072400964_1.html

---

## Singapore

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Credit Bureau Singapore (CBS) | Owned by the Association of Banks in Singapore (ABS) and Infocredit Holdings | 2002, after the Asian financial crisis | Credit Bureau Act 2016, in force 31 May 2021; licensed by the Monetary Authority of Singapore (MAS). Licence: S$4,000 application fee and S$60,000 a year |
| Myinfo: forms filled from government records, by consent through Singpass | GovTech (government) | Opened to private companies in 2017 | Government service; no special law found |
| SGFinDex: a person sees all their bank, insurance, stock and government data in one place | MAS, GovTech, ABS, Life Insurance Association | Launched 7 December 2020 | Government infrastructure; no new law |
| Debt limits | MAS | 2015 to 2019 | MAS rules on unsecured credit |

### 2. How identity is used

- Everyone has one national number (NRIC). Singpass is the national digital ID: about 5 million users and more than
  41 million personal and corporate transactions a month (GovTech factsheet, 30 June 2026).
- Myinfo: more than 15 million transactions a month and more than 1,600 digital services (GovTech developer
  portal, March 2025). In 2021 it was about 200,000 a day and close to 600 services, so use grew about 2.5 times in four years.
- The bureau keys on NRIC, so matching is exact.

### 3. Consent model

- Myinfo: the Singpass app shows the person exactly which fields will be shared; they approve with face or fingerprint.
  The consent screen belongs to the government, not to the bank.
- SGFinDex: opt-in through Singpass; the person picks which banks and insurers may send data. SGFinDex "cannot read
  and does not store" the data (MAS). Consent duration is about a year and renews with use (from bank FAQs; see ABROAD.md).
- Bureau: banks report all customers' credit data without asking each time; lenders pull a report when a person applies.

### 4. Data scope

- CBS is full-file. It receives full uploads from all retail banks and major financial institutions and holds about
  4 million unique entities (CBS media release, 2023).
- Licensed moneylenders report to a separate Moneylenders Credit Bureau. (Its start date, 2016, is not verified.)
- SGFinDex shares 4 months of balances and card statements from 7 banks, holdings from the central depository,
  7 insurers, and government data from CPF (pensions), IRAS (tax) and HDB (housing).

### 5. Money

- Consumers can buy a CBS report. Price sources disagree: S$6 or S$8.72 with tax (consumer guides; not checked on CBS).
- Free report within 30 days after any credit application (since 2016; see ABROAD.md).
- SGFinDex is free to the person. Costs to banks are not published (not verified).

### 6. Scale and speed

| Measure | Number | Date |
| --- | --- | --- |
| SGFinDex users since launch | 150,000 users, 290,000 bank accounts linked, 620,000 data retrievals | 2021 (MAS) |
| SGFinDex monthly active users | more than 30,000 | Nov 2022 (MDDI) |
| Population | about 5.9 million (Singapore Department of Statistics; not checked here) | |
| Myinfo use | more than 15 million transactions a month | Mar 2025 |

SGFinDex is used by a small share of adults. Myinfo, which saves people from typing forms, is used by almost everyone.

### 7. What worked

- Myinfo: a clear, immediate benefit (no typing, no documents) at the moment of a bank or loan application. Banks use it
  for know-your-customer checks.
- Debt limits backed by bureau data. MAS phased in a cap on unsecured debt: 24 times monthly income from June 2015,
  18 times from 2017, 12 times from June 2019. Anyone over the cap for 3 months in a row loses new credit and has
  cards suspended. MAS said in 2017 that the cap reduced the number of people above 12 times income.
- A bureau with exact national-ID matching and full uploads from every bank.

### 8. What failed or backfired

- **Low use of SGFinDex.** About 30,000 monthly users two years after launch, in a country of about 6 million with
  near-universal digital ID. It offered a dashboard, not a loan. People do not share data for its own sake.
- **Debt creep continued.** Even after the cap, about 4,000 borrowers a month pushed their unsecured debt above
  12 times income in 2017. MAS added a second rule: no credit limit increases once debt passes 6 times income.
- **Digital ID sold to criminals.** Police cases every year since 2021: in April 2024, 78 people were investigated for
  giving away Singpass logins, some sold for S$10,000 each. In August 2026 police found Singpass accounts of work
  permit holders used, without their knowledge, to open more than 30 payment accounts and more than 1,200 phone lines;
  171 more people were linked later. Strong ID does not stop people from selling or being tricked out of it.

### 9. Lesson for FINline

A consent system gets used when it saves the person effort at the moment they want a loan (Myinfo), not when it
only shows them their data (SGFinDex). And a Fayda login can be sold or coerced, so FINline's fraud alerts and
phone-sharing checks are needed even with perfect identity.

### Sources (Singapore)

- MAS, SGFinDex page: https://www.mas.gov.sg/development/fintech/sgfindex
- MAS, 2021 release with first user figures: https://www.mas.gov.sg/news/media-releases/2021/investment-holdings-data-included-in-sgfindex
- MDDI, 2 Nov 2022, insurance data on SGFinDex (30,000 monthly users): https://www.mddi.gov.sg/newsroom/20221102/
- GovTech, SGFinDex page (150,000 users): https://www.tech.gov.sg/products-and-services/for-citizens/digital-services/sgfindex/
- GovTech, Singpass factsheet 30 June 2026: https://isomer-user-content.by.gov.sg/85/16f1b7a4-1da4-4c51-aabe-5334d635ba45/Annex D - Singpass Factsheet (30 June 2026).pdf
- GovTech developer portal, Myinfo overview: https://www.developer.tech.gov.sg/products/categories/digital-identity/myinfo/overview
- Smart Nation, 2021 Singpass factsheet: https://www.smartnation.gov.sg/files/press-releases/2021/factsheet-singpass-national-digital-identity.pdf
- MAS, licensing for credit bureaus: https://www.mas.gov.sg/regulation/payments/licensing-for-credit-bureaus
- CBS media release, 2023 (via SGX): https://links.sgx.com/1.0.0/corporate-announcements/0CYSWWENU5B9QCYS/748377_CBS%20and%20CBC%20Media%20Release_FINAL.pdf
- MTI, 2012 speech, CBS 10th anniversary: https://www.mti.gov.sg/newsroom/mr-teo-ser-luck-at-the-credit-bureau-singapore-s-10th-anniversary-seminar/
- SingSaver, credit bureaus in Singapore (report prices): https://www.singsaver.com.sg/credit-card/blog/credit-bureaus-in-singapore
- MAS, 2015, phase-in of borrowing limit: https://www.mas.gov.sg/news/media-releases/2015/mas-will-phase-in-borrowing-limit-on-unsecured-credit
- MAS, 2017, new measure (4,000 a month above 12x): https://www.mas.gov.sg/news/media-releases/2017/new-measure-to-help-individuals-manage-unsecured-debts
- MAS, borrowing limit explainer: https://www.mas.gov.sg/regulation/explainers/ongoing-credit-checks-and-requirements/borrowing-limit-on-unsecured-credit
- Singapore Police Force, 18 Apr 2024, 78 investigated: https://www.police.gov.sg/media-hub/news/2024/20240418_78_investigated_in_joint_operation_with_govtech_for_suspected_involvement
- Yahoo News, S$10,000 per Singpass login: https://ca.news.yahoo.com/police-investigating-78-people-for-allegedly-giving-away-singpass-credentials-to-scammers-055947865.html
- Singapore Police Force, 7 Aug 2026 and 26 Aug 2026, Singpass compromise scheme: https://www.police.gov.sg/media-hub/news/2026/08/20260807_swift_police_govtech_intervention_disrupts_singpass_compromise_scheme and https://www.police.gov.sg/media-hub/news/2026/08/20260826_police_and_govtech_intervention_dismantles_singpass_compromise_scheme

---

## Brazil

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| SCR: central bank's own credit register of loans by regulated lenders | Banco Central do Brasil (BCB) | Since the 1990s (exact year not verified here) | BCB rules; now Resolução BCB 413 (19 Sep 2024) and Instrução Normativa BCB 530 (9 Oct 2024) |
| Registrato: free site where a person sees their own SCR loans, accounts and Pix keys | BCB | 2014 | BCB |
| Cadastro Positivo: positive data at private bureaus (Serasa Experian, Boa Vista/Equifax, SPC Brasil, Quod) | Private bureaus, called "gestores", registered with the BCB | Law 12.414 of 2011, **opt-in**. Complementary Law 166 of 8 April 2019 made it **opt-out** | Law 12.414/2011 as amended; BCB registers bureaus |
| Open Finance: consent-based data sharing between institutions | BCB, with industry governance | Phase 1 February 2021 | Resolução Conjunta 1/2020 (BCB and National Monetary Council) |
| Pix: instant payments | BCB | November 2020 | BCB |

### 2. How identity is used

- Everyone uses one tax number, the CPF, for every bank account, loan, phone line and bureau file. Matching is exact
  without biometrics. This single number is what made automatic (opt-out) inclusion possible.
- Open Finance sign-in happens in the person's own bank app (the bank that holds the data), after a redirect.

### 3. Consent model

**Cadastro Positivo, 2011 to 2019 (opt-in).** A person had to sign up at a bureau before their good payments could be used.
A BCB note on the 2017 reform bill says this gave "a little over five million" people ("pouco mais de cinco milhões") in about
six years, against a potential of more than 100 million.

**Cadastro Positivo since 2019 (opt-out).** Under the amended Law 12.414:
- A bureau may open a file, receive data and sell a **score** without asking. The **full history** may go to a lender
  only with the person's "prior specific authorisation" (Art. 4).
- The bureau must tell the person within 30 days of opening the file, free, and explain how to leave. Data may be shown
  to lenders only 60 days after opening.
- A person may leave (or come back) for free by phone, in person or online. The bureau must act in 2 business days and pass
  the request to every other bureau. Wrong data must be fixed within 10 days (Art. 5).

**Open Finance.** Opt-in per institution. The consent is started at the receiving company and confirmed in the person's
bank. At first a consent could last at most 12 months; Resolução Conjunta 7/2023 removed that cap. The person can revoke at
any time. Since October 2026 each partner company that receives the data needs its own consent (see ABROAD.md).

### 4. Data scope and who reports

- Every financial institution authorised by the BCB **must** send credit data to the registered bureaus (Art. 12).
- Telecom operators passed the payment history of about 100 million customers to the bureaus by May 2022. More than 11 million
  of these people had no bank account. Electricity, gas and water data had no start date in 2021.
- Freshness: since 26 August 2026 a credit event must appear in bureau checks within 7 business days, down from up to 45 days.
  Lenders must send events to the SCR within 5 business days (BCB Resolution 413 and Normative Instruction 530). Registrato did not yet have the fresher data.

### 5. Money

- Lenders pay bureaus per query. Prices not verified.
- A person's own view (Registrato) is free. Leaving the Cadastro Positivo is free.
- Open Finance: data sharing between institutions is mandatory for the large banks and free between participants (rule not
  checked line by line here; not verified).

### 6. Scale and speed

| Measure | Number | Date |
| --- | --- | --- |
| Positive register under opt-in | a little over 5 million people in about 6 years | BCB note on the 2017 reform bill |
| After opt-out | about 15 times more people than at the end of opt-in; the jump came in November and December 2019 | BCB study, May 2021 |
| Share of Brazilians in the positive register | 62% | April 2022 (TI Inside, citing ANBC) |
| Registrato reports issued | more than 100 million since 2014; 45.5 million of them loan (SCR) reports | Feb 2026 |
| Open Finance active consents | about 143 million (Nov 2025); 208.8 million (31 July 2026) | Open Finance dashboard via Contábeis and Let's Money |
| Open Finance data API calls | 7.14 billion (cumulative, to 3 Aug 2026) | Let's Money |
| Open Finance participants | more than 900 institutions | Contábeis, Feb 2026 |
| Pix | 5.4 billion transactions in September 2025 (BCB); about 178 million active users (secondary source) | 2025 |

Sources disagree on Open Finance consents: an industry opinion piece says 239.8 million in July 2026, and Finsiders reports close
to 290 million later in 2026. The numbers above are from the official dashboard as quoted.

### 7. What worked

- **Switching to opt-out.** The BCB's 2021 analysis found that new borrowers in the register paid spreads about 10.4% lower on
  unsecured personal loans (about 31 percentage points on an average 299% a year rate). Using the positive data in scores
  moved 41% of people to a lower-risk band, 26% to a higher one; 33% stayed (December 2020 bureau data).
- **Exact matching on one number (CPF)** let telecom data bring more than 11 million unbanked people into the register.
- **A free self-view (Registrato)** used more than 100 million times.
- **Fresher data**: shortening the delay from 45 days to 7 business days closes the gap that lets a person take several loans
  in the same month before any lender sees the others.

### 8. What failed or backfired

- **Opt-in failed.** About six years of opt-in produced a little over 5 million files out of more than 100 million possible. People did not
  sign up for something whose benefit came later and was invisible.
- **Opt-out raised privacy objections.** Consumer group Proteste said in 2018 the opt-out plan was not compatible with the
  consumer code and the data protection law; Idec also opposed it.
- **Mass data leak.** In January 2021 data on about 223 million CPF numbers leaked. Serasa Experian denied being the source.
  Prosecutors (MPF) asked a court in December 2023 to fine Serasa at least R$200 million; the data protection agency (ANPD)
  was itself sued for weak supervision. No final penalty found (not verified).
- **Debt still grew.** Better data did not stop mass default. The Desenrola debt renegotiation programme reached 15.06 million
  people and R$53.07 billion of debt by May 2024. After it ended, Serasa counted people in default rising from 72.5 million
  (May 2024) to 81.7 million (2026), the highest since 2012; another Serasa figure is 82.8 million, about half of adults.
- **Open Finance: consent without a reason.** In a December 2025 survey of 1,000 people, 76.8% knew about Open Finance but only
  37.1% had shared data; 56.3% named fear of scams as their main worry. Fewer than 10% of consents come from businesses.

### 9. Lesson for FINline

Opt-in by itself grew too slowly in Brazil. FINline avoids that problem because it asks for consent at the moment of a
loan application, when the person wants something. Copy Brazil's free self-view, its 2-business-day cancellation that
reaches every data holder, and its 7-business-day freshness rule. A score is only as good as the data is recent.

### Sources (Brazil)

- Law 12.414/2011 as amended (Planalto): https://www.planalto.gov.br/ccivil_03/_Ato2011-2014/2011/Lei/L12414.htm
- Complementary Law 166/2019 (Planalto): https://www.planalto.gov.br/ccivil_03/LEIS/LCP/Lcp166.HTM
- BCB, Análise dos efeitos do Cadastro Positivo, May 2021 (the original link returns 404; read through the archive.org copy): https://www.bcb.gov.br/content/publicacoes/Documents/outras_pub_alfa/analise_dos_efeitos_do_cadastro_positivo.pdf ; archive: http://web.archive.org/web/20260820183450id_/https://www.bcb.gov.br/content/publicacoes/Documents/outras_pub_alfa/analise_dos_efeitos_do_cadastro_positivo.pdf
- BCB, note on the 2017 reform bill (opt-in to opt-out): https://www.bcb.gov.br/nor/relcidfin/docs/art11_cadastro_positivo.pdf
- Forbes Brasil, 3 May 2021, spread 10.4% lower: https://forbes.com.br/forbes-money/2021/05/credito-para-inscritos-em-cadastro-positivo-tem-spread-104-menor-diz-banco-central/
- TI Inside, 13 Apr 2022, 62% registered: https://tiinside.com.br/en/13/04/2022/cadastro-positivo-chega-a-62-de-brasileiros-cadastrados/
- Teletime, 3 May 2022, operators pass 100 million customers: https://teletime.com.br/03/05/2022/operadoras-concluem-repasse-de-dados-de-100-milhoes-de-clientes-para-cadastro-positivo/
- Mobile Time, 11 million unbanked via telcos: https://www.mobiletime.com.br/tag/cadastro-positivo/
- TI Inside, 15 Oct 2018, Proteste objection: https://tiinside.com.br/en/15/10/2018/cadastro-positivo-nao-e-compativel-com-o-codigo-de-defesa-do-consumidor-e-lei-geral-de-protecao-de-dados-diz-proteste/
- Let's Money, 11 Mar 2026, Registrato passes 100 million reports: https://www.letsmoney.com.br/noticias/registrato-ultrapassa-100-milhoes-relatorios/
- Let's Money, 27 Aug 2026, 7 business days: https://www.letsmoney.com.br/noticias/bc-biro-credito-dado-sete-dias-uteis/
- Let's Money, Open Finance 208 million consents: https://www.letsmoney.com.br/noticias/open-finance-208-milhoes-consentimentos-governanca/
- Startupi (Teros opinion), 239.8 million consents: https://startupi.com.br/?p=261551
- Finsiders Brasil, near 290 million consents: https://finsidersbrasil.com.br/?p=376890
- Contábeis, 20 Feb 2026, slow adoption survey: https://contabeis.com.br/noticias/75235/open-finance-no-brasil-adocao-lenta-apesar-dos-beneficios
- Finsiders, BCB ends 12-month limit: https://finsidersbrasil.com.br/regulamentacao/bc-acaba-com-limite-de-12-meses-para-compartilhamento-de-dados-no-open-finance
- Agência Gov, Oct 2023, consent renewal simplified: https://agenciagov.ebc.com.br/noticias/202310/bc-simplifica-renovacao-de-consentimentos-no-open-finance-e-amplia-prazo-de-validade-do-compartilhamento
- BCB, Inflation Report Dec 2025, Pix box: https://liftchallenge.bcb.gov.br/content/ri/inflationreport/202512/rpm202512b3i.pdf
- EBANX, Nov 2025, Pix five years: https://business.ebanx.com/en/press-room/press-releases/pix-to-approach-8-billion-monthly-transactions-as-it-marks-five-year-milestone-ebanx-study-finds
- WeLiveSecurity, 29 Jan 2021, Serasa notified on 223 million leak: https://www.welivesecurity.com/br/2021/01/29/serasa-e-notificada-sobre-vazamento-de-dados-de-223-milhoes-de-dados-de-brasileiros/
- Migalhas, MPF asks R$200 million fine: https://www.migalhas.com.br/quentes/400585/mpf-pede-que-serasa-seja-multada-em-r-200-mi-por-vazamento-de-dados
- Folha PE, May 2024, Desenrola 15 million people: https://www.folhape.com.br/economia/desenrola-brasil-beneficiou-15-milhoes-de-pessoas-informa-fazenda/337240/
- Contábeis, default rises after Desenrola: https://www.contabeis.com.br/noticias/76070/inadimplencia-cresce-e-soma-9-milhoes-apos-fim-do-desenrola/
- Metrópoles, record 82.8 million in default: https://www.metropoles.com/brasil/endividamento-sobe-no-pais-e-bate-recorde-com-828-milhoes-de-pessoas

---

## Kenya

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Credit information sharing through three private credit reference bureaus (TransUnion, Metropol, Creditinfo) | Central Bank of Kenya (CBK) licenses the bureaus | July 2010: banks only, negative data only. 2013: microfinance banks and positive data added. 8 April 2020: new rules | Banking (Credit Reference Bureau) Regulations 2010, 2013 and 2020; Microfinance Act; Sacco rules |
| Mobile loans: M-Shwari (2012), KCB M-Pesa, Fuliza overdraft (2019) (launch years from memory) | Safaricom with banks (NCBA, KCB) | 2012 onward | Banking Act (the banks are licensed) |
| Licensing of digital lenders that are not banks ("digital credit providers", DCPs) | CBK | CBK (Amendment) Act Dec 2021; DCP Regulations March 2022 | CBK Act; Data Protection Act 2019 (Office of the Data Protection Commissioner, ODPC) |
| National digital ID attempts: Huduma Namba (2019), Maisha Namba (2023) | Government | 2019, 2023 | Registration of Persons Act; Data Protection Act 2019 |

### 2. How identity is used

- Every adult has a national ID card number. Phone SIMs and M-Pesa accounts are registered to it, so a mobile lender knows
  the borrower's ID number. Bureaus match on it.
- Huduma Namba, a new biometric register, was challenged in court. The High Court halted it because no data protection impact
  assessment was done; the Court of Appeal refused to let the government continue without one (exact dates not verified here).
- Maisha Namba, its successor, was stopped by the High Court in December 2023 for the same reason (no impact assessment,
  Section 31 of the Data Protection Act), allowed in February 2024, and stopped again in July 2024. The final outcome
  is not verified.

### 3. Consent model

- Lenders report all borrowers to the bureaus. The 2013 rules required customer consent for sharing (as described on CBK's bank supervision page), but
  in practice the loan contract carries it. There is no per-request consent screen.
- Before 2020, a person could be listed for any unpaid amount, including fees on closed accounts.
- The 2020 rules: no negative listing for amounts under KES 1,000; deposit-taking SACCOs join; the first clearance certificate
  is free. One free credit report a year per person.
- Unregulated digital lenders lost their right to send data to bureaus in 2020. Licensed DCPs report again.

### 4. Data scope and who reports

- Full-file since 2013. Commercial banks, microfinance banks, deposit-taking SACCOs, and (with CBK approval) more than
  2,000 third-party sources: utilities, trade companies, insurers, non-deposit SACCOs, development finance institutions
  (CBK, 11 Nov 2022).
- Over the 12 years to 2022, more than 160 million credit reports were requested (CBK). In 2025, 12.2 million reports were
  requested in the first quarter and 9.6 million in the second (Nation).

### 5. Money

- Lenders pay bureaus per report; people paid for reports and for "clearance certificates" that employers asked for. CBK listed
  these fees among public complaints. The first clearance certificate became free in 2020. Prices not verified.

### 6. Scale and speed

| Measure | Number | Date |
| --- | --- | --- |
| Fuliza borrowers | 17.7 million users; KES 1.47 trillion lent in the year to March 2026 (up 49%) | Safaricom FY2026 via Business Today / Capital FM |
| Licensed digital credit providers | 281, after more than 900 applications since March 2022 | Sept 2026 (CBK via Kenyans.co.ke) |
| Loans by licensed DCPs | 9,596,509 loans, KES 165.1 billion (to August 2026) | CBK via Kenyans.co.ke |
| Adults using microfinance and DCP credit | 1.7% (2021) → 8.8% (2024) | FinAccess 2024 via Business Daily |
| Borrowers who did not repay a loan at all in the past 12 months | 10.7% (2021) → 16.6% (2024). Those who paid late or missed a payment fell from 45.8% to 37.2% | FinAccess 2024 report (CBK) |
| New negative listings at one bureau (Creditinfo) | 2.2 million (2019) → 933,551 (2023) | FSD Kenya study, The Star, 11 Sep 2024 |
| Licensing backlog | over 700 applications by Sept 2025, of which more than 547 (78%) still waiting | Business Daily, 11 Sep 2025 |

### 7. What worked

- **Mass mobile credit**: 17.7 million Fuliza users (population about 55 million; not checked).
- **Listing as a repayment incentive.** After the KES 1,000 floor, some lenders raised minimum loans above KES 1,000 so that
  listing would still apply (Business Daily, 2025). The threat of being reported changes behaviour.
- **People recover.** In the FSD Kenya study of Creditinfo data, 69% of borrowers with negative records repaid and were later
  approved for new credit.
- **CBK's warning on every report**: by November 2022 CBK had required every bureau report to say at the top that a credit score
  should not be the sole reason to deny a loan.

### 8. What failed or backfired

- **"Blacklisting" of millions for tiny amounts.** The CBK's own list of public complaints (2022): bureaus seen as a punishment
  tool; listings for "nuisance" amounts under KES 1,000, some from fees on closed accounts; little use of scores; fees for reports;
  clearance certificates as a barrier to jobs; unregulated digital lenders using listing to harass people. Reports in 2018 said
  about 2.7 million people were listed in 2017 (all loans, not only mobile; not verified in a primary source).
- **The fix created a gap.** With no listing allowed below KES 1,000, 83.1% of digital loans under KES 1,000 were not repaid,
  against 69.4% for KES 1,000-5,000 and 16.4% for KES 50,001-100,000 (CBK data, Business Daily, 11 Sep 2025). The newspaper says
  borrowers "may be exploiting the rule".
- **Lenders do not check.** Many digital lenders do not query bureaus, which "opens a back door" for people already listed by
  banks and SACCOs (same article).
- **Over-indebtedness.** The share of borrowers who did not repay a loan at all rose from 10.7% to 16.6% between 2021 and 2024
  (FinAccess); late or missed payments fell over the same years. An industry body (DFSAK) says up
  to 40% of about KES 180 billion lent digitally in 2024 was written off (AllAfrica, July 2025).
- **Shaming and data abuse.** Apps read phone contacts and messaged them. In September 2023 the Data Protection Commissioner fined
  Mulla Pride (KeCredit and FairCash apps) KES 2,975,000 for taking contacts from a third party without consent; three fines that day
  totalled about KES 9.4 million. Mulla Pride had no DCP licence.
- **Licensing backlog.** By September 2025, 78% of DCP applications filed since 2022 were still waiting, so many apps worked in a grey zone.
- **Identity schemes stopped by courts** for skipping data protection impact assessments, twice (Huduma Namba, Maisha Namba).
- **The 2020 moratorium** on listing loans that went bad from 1 April 2020 lasted six months (to 30 September 2020). It protected
  borrowers during COVID but left lenders blind to new defaults for that period.

### 9. Lesson for FINline

A listing threshold and a blanket pause both help people, but each opens a hole that borrowers learn to use. FINline's choice to show
facts and reasons, never a "blacklist", and to keep a debt still owed always visible, is the right one. Do a data protection impact
assessment before launch: Kenya's courts stopped two national ID projects for skipping it.

### Sources (Kenya)

- CBK press release, 11 Nov 2022, Update on the Credit Information Sharing Framework (read in full): https://www.centralbank.go.ke/uploads/press_releases/1307549356_Press%20Release%20-%20Update%20on%20the%20Credit%20Information%20Sharing%20Framework.pdf
- CBK press release on expiry of CRB listing suspension: https://www.centralbank.go.ke/uploads/press_releases/1078637446_Press%20Release%20-%20Expiry%20of%20CRB%20Listing.pdf
- Business Today, regulations and delisting under KES 1,000: https://businesstoday.co.ke/kenyans-deregistered-crbs-cbk-taming-shylocking-cis-mobile-loans
- Standard, relief as CBK orders delisting of KES 1,000 debts: https://www.standardmedia.co.ke/business/amp/news/article/2001368024/relief-for-borrowers-as-cbk-orders-crbs-to-delist-sh1000-debts
- Business Daily via Mwananchi, 11 Sep 2025, 83% of loans under KES 1,000 not repaid: https://www.mwanaspoti.co.tz/bd/economy/borrowers-fail-to-repay-83pc-of-digital-loans-below-sh1000-5189888
- The Star, 11 Sep 2024, FSD Kenya study on negative listings: https://www.the-star.co.ke/news/2024-09-12-kenyas-loan-default-blacklist-down-by-13m-since-2019-study
- CBK, bank supervision page (consent under the 2013 rules): https://www.centralbank.go.ke/bank-supervision/
- CBK, 2024 FinAccess Household Survey: https://www.centralbank.go.ke/wp-content/uploads/2024/12/2024-FINACCESS-HOUSEHOLD-SURVEY-MAIN-REPORT.pdf
- Business Daily, digital loans uptake five-fold: https://www.businessdailyafrica.com/bd/markets/capital-markets/digital-loans-uptake-up-five-fold-on-central-bank-oversight-4860940
- Business Today, mobile loan defaults surge: https://businesstoday.co.ke/kenyan-mobile-loan-defaults-surge-as-digital-borrowing-rises
- AllAfrica / Capital FM, 30 Jul 2025, one in six default; DFSAK write-offs (read through the archive.org copy): https://allafrica.com/stories/202507310036.html
- Nation, CRB queries 2025: https://www.nation.africa/kenya/business/crb-queries-up-23pc-on-rebounded-private-sector-loans-5605262
- Capital FM, May 2026, Fuliza KES 1.47 trillion: https://www.capitalfm.co.ke/business/2026/05/fuliza-loans-jump-49pc-to-sh1-47tn/
- Business Today on Safaricom results (17.7 million Fuliza users): https://businesstoday.co.ke/?p=151845
- Kenyans.co.ke, Sept 2026, 281 licensed DCPs: https://kenyans.co.ke/news/127462-cbk-approves-29-new-digital-lenders-licensed-providers-hit-281
- CBK Directory of Digital Credit Providers, Sept 2026: https://www.centralbank.go.ke/wp-content/uploads/2026/09/Directory-of-Digital-Credit-Providers-September-2026.pdf
- The Star, 26 Sep 2023, mobile lender fined: https://www.the-star.co.ke/news/2023-09-26-mobile-lender-fined-millions-for-breach-of-borrowers-privacy
- TechCabal, 26 Sep 2023, digital lenders fined: https://techcabal.com/2023/09/26/digital-lenders-fined-in-kenya/
- Nairobi News, Huduma Namba illegal: https://nairobinews.nation.africa/?p=180831
- Standard, Court of Appeal on Huduma Namba: https://standardmedia.co.ke/national/article/2001439648/court-dismisses-plea-to-roll-out-huduma-namba-over-data-safety
- BiometricUpdate, Dec 2023, Maisha Namba blocked for lack of DPIA: https://www.biometricupdate.com/202312/history-repeats-with-kenyan-high-court-blocking-maisha-namba-for-lack-of-dpia
- Standard, July 2024, court stops Maisha Namba again: https://standardmedia.co.ke/business/amp/national/article/2001499653/high-court-slams-brakes-on-maisha-namba-rollout
- Kenyans.co.ke, Feb 2024, court allows rollout: https://www.kenyans.co.ke/news/97884-court-allows-ict-ministry-roll-out-maisha-namba

---

## Nigeria

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| BVN (Bank Verification Number): one biometric number for every bank customer | Central Bank of Nigeria (CBN) and the bankers' committee, run by NIBSS | February 2014 (from memory) | CBN rules |
| NIN (National Identification Number) | National Identity Management Commission (NIMC) | 2007 law; mass enrolment from 2020 (from memory) | NIMC Act 2007 |
| Private credit bureaus (CRC, FirstCentral, CR Services) and the CBN's own Credit Risk Management System (CRMS) | Private companies licensed by the CBN; CRMS is public | Bureau guidelines 2008, revised 2013 | Credit Reporting Act, 30 May 2017 |
| National Collateral Registry | CBN | 2016 | Secured Transactions in Movable Assets Act 2017 |
| Global Standing Instruction (GSI): a lender may take money from any account a defaulter holds at any bank | CBN and banks | 1 August 2020 (guideline of 13 July 2020) | CBN guideline |
| Loan app rules | Federal Competition and Consumer Protection Commission (FCCPC) | Interim framework 2022; full Regulations in force 21 July 2025 | Digital, Electronic, Online, or Non-Traditional Consumer Lending Regulations 2025; Nigeria Data Protection Act 2023 |
| Open banking | CBN, with a registry at NIBSS | Guidelines March 2023; go-live announced for August 2025, then postponed to a phased 2026 rollout | CBN guidelines |

### 2. How identity is used

- The BVN is the key that links a person's accounts across all banks. It is also what makes the GSI work: a borrower who signs a GSI
  mandate can be debited at any bank where their BVN appears.
- BVN enrolments: 63.5 million (2024) → 67.8 million (December 2025) → 68.6 million (early 2026). More than 320 million bank accounts were
  active in March 2025, so many people have several accounts.
- NIN: 114 million issued by 2024; 121 to 127 million reported in 2025 (sources differ).
- Bureaus can match on BVN; how fully they do in practice is not verified.
- Linking SIMs to NIN: lines whose details did not match were barred. MTN alone barred 8.6 million lines by March 2024; an industry
  body said at least 40 million lines were barred around the 31 July 2024 deadline.

### 3. Consent model

- Bureaus: lenders report all borrowers; a lender needs the borrower's consent to pull a report (Credit Reporting Act; consent wording
  not checked line by line here).
- GSI: the borrower signs a mandate at loan time. It covers only principal and interest, not late fees or penalties. It is a standing
  consent that never needs renewing during the loan.
- Loan apps: before 2025 many apps took permission to read the whole phone book. The 2025 Regulations ban sending defamatory messages to
  a borrower's contacts, friends or family, ban automatic lending without a request, and require every app to register within 90 days.

### 4. Data scope

- Full-file. Banks, microfinance banks, other lenders, and since 2017 utilities, retailers, telcos and landlords may report (IFC 2023).
- Data quality is weak: the IFC found that bureau data sent to the CBN was "poor and inconsistent" and not harmonised between bureaus.

### 5. Money

- Lenders pay bureaus per report; bureaus must give each person a free report (IFC 2023, citing the Act). Prices not verified.
- Loan app fines under the 2025 Regulations: up to ₦100 million or 1% of turnover for a company, ₦50 million for an individual.

### 6. Scale and speed

| Measure | Number | Date |
| --- | --- | --- |
| Bureau coverage, share of adults | 4.9% (2014, World Bank) → 13.9% (2019, cited by IFC) | |
| Adults who borrowed from a formal institution | about 6% | Global Findex 2021, cited by IFC |
| BVN | 67.8 million | December 2025 |
| GSI first results | ₦50.32 million recovered in the first 9 days, against ₦1.66 billion of debt from 26,057 customers triggered | August 2020 |
| Registered loan apps | 322 fully approved and 42 conditionally approved (one report); over 400 listed in all categories (another) | 2025 |

### 7. What worked

- **One key for matching.** BVN gives bureaus exact matches across banks.
- **Lenders say the 2017 Act helped.** In an IFC survey of 30 lenders (Dec 2020 to Jan 2021), 81% said the Act increased the number of
  loans; 22% said bureaus enabled "very significant" recovery of loans written off as lost, and 33% "significant".
- **Strong penalties finally came.** The 2025 Regulations name the abuses (shaming contacts, automatic lending) and attach large fines.

### 8. What failed or backfired

- **Low coverage for years.** Even with BVN, bureau coverage was only 13.9% of adults in 2019, against 66.5% in South Africa (IFC).
- **Benefits went to men.** 76% of lenders in the IFC survey said men benefited more from the bureau reforms; for the collateral registry, 88%.
- **Contact shaming.** Apps sent messages to borrowers' contacts calling them thieves or debtors. In August 2021 the data regulator NITDA fined
  Soko Lending (Sokoloan) ₦10 million for privacy invasion. In March 2022 the FCCPC froze the accounts of six apps (GoCash, Okash, EasyCredit,
  Kashkash, Speedy Choice, Easy Moni); one report says Google had still not removed EasyCredit after the ban.
- **GSI recovered little at first.** ₦50.32 million out of ₦1.66 billion triggered in nine days; the CBN director called it small. A power to
  sweep any account shifts risk onto the borrower's other money, including money needed for food. No later total found (not verified).
- **ID linking cut people off.** Tens of millions of phone lines were barred during the NIN-SIM linkage; a court order of 22 February 2024
  tried to stop barring.
- **Open banking delayed.** Guidelines from 2023; still not live at the announced August 2025 date; moved to a phased 2026 rollout.

### 9. Lesson for FINline

A single strong number (BVN, Fayda) makes matching easy but does not by itself make lenders report or use data. Never give lenders access
to a person's phone contacts, and keep the rule that a lender's request cannot reach anyone but the borrower.

### Sources (Nigeria)

- IFC and FCDO, Nigerian Credit Infrastructure Reform, September 2023 (read in full): https://ifc.org/content/dam/ifc/doc/2024/nigerian-credit-infrastructure-reform-snapshot-of-progress-and-next-steps.pdf
- World Bank, 20 Aug 2015, coverage 4.9% in 2014: https://www.worldbank.org/en/news/feature/2015/08/20/putting-the-tools-in-place-for-greater-financial-inclusion-in-nigeria
- Cambridge, Journal of African Law, appraisal of the Credit Reporting Act 2017: https://www.cambridge.org/core/journals/journal-of-african-law/article/appraisal-of-the-nigerian-credit-reporting-act-2017/BA239BBC8810186E0FA9A86BA8DB7F13
- CBN, Operational Guidelines on Global Standing Instruction (Individuals), 2020: https://www.cbn.gov.ng/Out/2020/CCD/CBN - Operational Guidelines on Global Standing Instructions GSI - Individuals.pdf
- BusinessDay, banks recover ₦50.32m in first days of GSI: https://businessday.ng/lead-story/article/updated-nigerian-banks-recover-n50-32m-bad-loans-in-7-days-with-cbns-new-guideline/
- ThisDay, 19 Aug 2020, ₦1.66bn cases: https://thisdaylive.com/index.php/2020/08/19/cbn-n1-66bn-cases-treated-under-new-debt-recovery-initiative
- Nairametrics, 8 Jan 2026, BVN 67.8 million: https://nairametrics.com/2026/01/08/bvn-enrolments-hit-67-8-million-in-2025-buoyed-by-cbn-initiaves
- AllAfrica, Apr 2026, BVN 68.6 million: https://allafrica.com/stories/202604100147.html
- ThisDay, 6 Aug 2025, active accounts 320 million: https://www.thisdaylive.com/2025/08/06/bvn-enrollment-up-4-3-active-accounts-peak-at-320m
- Guardian Nigeria, NIN figures: https://guardian.ng/?p=2740975
- FCCPC, press release on the 2025 digital lending regulations: https://www.fccpc.gov.ng/media/press-releases/digital-lending-fccpc-tackles-abuses-issues-landmark-regulations/
- The Cable, ₦100m fine: https://www.thecable.ng/n100m-fine-for-noncompliance-fccpc-unveils-rules-for-digital-lenders-to-curb-harassment
- Legit.ng, 322 approved apps: https://www.legit.ng/business-economy/industry/1705903-fccpc-cracks-loan-apps-7-key-rules-reshaping-nigerias-digital-lending-market/
- Nairametrics, 19 Aug 2021, NITDA fines Sokoloan ₦10 million: https://nairametrics.com/2021/08/19/nitda-fines-online-lending-platform-sokoloan-n10-million-for-privacy-invasion/
- Nairametrics, 12 Nov 2021, NITDA and FCCPC task force; six apps frozen in 2022: https://nairametrics.com/2021/11/12/353469
- Channels TV, 4 Mar 2024, why linked SIMs were barred: https://www.channelstv.com/2024/03/04/why-some-sim-cards-previously-linked-to-nin-were-barred-ncc/
- Nairametrics, 29 Jul 2024, millions of lines barred: https://nairametrics.com/2024/07/29/nin-sim-linkage-telcos-bar-millions-of-mobile-lines-ahead-of-july-31-deadline
- CBN, Operational Guidelines for Open Banking, 2023: https://www.cbn.gov.ng/Out/2023/CCD/Operational Guidelines for Open Banking in Nigeria.pdf
- TechCabal, 16 Oct 2025, open banking still in the works: https://techcabal.com/2025/10/16/nigerias-open-banking-still-in-the-works/
- Mondaq, 2025 developments and 2026 outlook: https://webiis08.mondaq.com/nigeria/fin-tech/1740656/nigerias-fintech-regulatory-framework-key-2025-developments-and-outlook-for-2026

---

## Ghana

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Three licensed private credit bureaus: XDS Data Ghana, Dun & Bradstreet Credit Bureau, and MyCredit Score (earlier also Hudson Price) | Bank of Ghana (BoG) licenses them | Credit Reporting Act 2007 (Act 726) | Act 726; Credit Reporting Regulations 2020 (L.I. 2394), which let BoG "designate" non-financial data providers |
| Ghana Card: biometric national ID | National Identification Authority (NIA) | Mass registration from 2017 (date not verified here) | National Identity Register Act; L.I. 2111 lists mandatory uses |
| Ghana Card required for all transactions at BoG-regulated institutions | BoG | 1 July 2022; reinforced by a guidance note of Oct 2025, published Jan 2026 | BoG notice BG/GOV/SEC/2022/01 |
| Planned: a central "Data Hub" through which all lenders send data once, via BoG, to all bureaus | BoG | Planned for 2026 | |

### 2. How identity is used

- More than 18 million people registered and 17,534,360 cards issued by mid-2025 (NIA). A backlog of unissued cards built up from
  March 2023 to January 2025; the NIA says it was cleared in 2025 and cards are now issued on the spot.
- 95 institutions were connected to the NIA's verification platform by September 2025. NIA says biometric or digital verification is
  the only lawful check, not photocopies.
- **Matching was the bottleneck.** At the end of 2023 only 35% of about 11.07 million active loan customers in XDS Data's files carried
  a Ghana Card number. XDS said it could not produce reliable individual scores without a unique identifier, and would wait for
  about 90% (GhanaWeb, Dec 2023).

### 3. Consent model

- Mandatory reporting: every BoG-licensed institution must send data to all bureaus monthly and must check a bureau before approving
  or refusing a loan (Act 726, as described by BoG). No per-request consent from the borrower is described in the BoG report.
- One free report a year for each person (Act 726).

### 4. Data scope and who reports

- Full-file, including digital (mobile-money) loans and dud (bounced) cheques. 36 non-financial "designated data providers" approved
  under L.I. 2394 by end-2025; in 2025 BoG got two new applications and approved one.
- **The multi-bureau rule causes errors.** Lenders must send the same file to every bureau at the same time; BoG says this leads to late or
  missing submissions to some bureaus "and ultimately" poor-quality data. Hence the planned Data Hub.

### 5. Money

- Lenders pay per report. In 2025, 1,019 of the 1,324 people who looked at their own report paid for it, though one a year is free.
  Prices not verified.

### 6. Scale (Bank of Ghana, Credit Reporting Activities Annual Report 2025, published Sept 2026)

| Measure | 2024 | 2025 |
| --- | --- | --- |
| Credit enquiries by lenders | 29,496,440 | 25,921,066 (down 12.1%) |
| Share of enquiries about digital loan customers | not given | 76.94% |
| Searches that found the person ("hit") | not given | 77.4% |
| Loan records sent to bureaus per month | 61,139,397 | 65,200,481 |
| Enquiries by banks going to one bureau (XDS) | | 97% |
| People who looked at their own report | 1,372 | 1,324 |
| Complaints and disputes | 1,617 | 3,085 (up 90.8%); 6,467 in 2021 |

Four rural community banks were sanctioned in 2025 for not sending data; some banks were warned for late or uneven submission.

### 7. What worked

- Mandatory reporting plus a mandatory check before every loan: 65 million records a month and 26 million checks a year (population about
  34 million; not checked).
- Digital loans now dominate bureau use (77% of checks), so small mobile loans do build a record.
- Bounced cheques fell from 53,522 (2023) to 37,828 (2025); BoG credits sanctions and the cheques showing on credit reports.

### 8. What failed or backfired

- **No unique ID for years**, so bureaus could not build reliable individual scores (35% Ghana Card coverage in end-2023 data).
- **People do not look at their own record.** 1,324 self-checks in a whole year, against 26 million checks by lenders and other users. A free right that
  nobody uses protects nobody.
- **Errors are rising**: complaints nearly doubled in 2025, about late updates and wrong data.
- **One bureau has almost all bank checks** (97%), so "competition between bureaus" did not happen.
- **ID card shortage**: two years of backlog (2023-2025) while the card was made mandatory for banking.

### 9. Lesson for FINline

Ghana spent 15 years with mandatory reporting but no reliable key and no people checking their own data. FINline starts with the key
(Fayda) and puts the person's own view inside the approval flow, so people see their record every time a lender asks. Ghana's move to one
central hub for submissions supports FINline's "send once, read by consent" design over "send to every bureau".

### Sources (Ghana)

- Bank of Ghana, 2025 Credit Reporting Activities Annual Report (read in full): https://www.bog.gov.gh/wp-content/uploads/2026/09/2025-Credit-Reporting-Activities-Annual-Report-Final-Report.pdf
- Bank of Ghana, use of Ghana Card for all financial transactions: https://www.bog.gov.gh/news/use-of-ghana-card-for-all-financial-transactions/
- MyJoyOnline, only Ghana Card from 1 July 2022: https://myjoyonline.com/only-ghana-card-will-be-accepted-for-financial-transactions-from-july-1-bog
- GNA, Jan 2026, BoG strict Ghana Card rule: https://gna.org.gh/2026/01/bog-sets-strict-ghana-card-rule-for-financial-transactions/
- GhanaWeb, 6 Dec 2023, XDS Data on scoring and 35% Ghana Card coverage: https://www.ghanaweb.com/GhanaHomePage/business/We-don-t-do-credit-scoring-in-Ghana-XDS-Data-1893236
- GhanaWeb, 1 Dec 2023, BoG report says no individual scores: https://www.ghanaweb.com/GhanaHomePage/NewsArchive/Bank-of-Ghana-report-reveals-Ghana-has-no-Individual-Credit-Scores-1891097
- GNA, Nov 2024, new individual credit scoring system: https://gna.org.gh/2024/11/veep-launches-new-individual-credit-scoring-system/
- GNA, July 2025, NIA registers 190,000 in first half of 2025 (18 million total): https://gna.org.gh/2025/07/nia-registers-190000-persons-within-first-half-of-2025/
- Graphic, 2025, backlog cleared, cards issued instantly: https://www.graphic.com.gh/news/general-news/ghana-news-ghana-cards-now-issued-instantly-2023-2025-backlog-cleared-nia.html
- GhanaWeb, 13 Sep 2025, 95 institutions on NIA platform: https://www.ghanaweb.com/GhanaHomePage/NewsArchive/Ghanaians-can-now-get-Ghana-Cards-instantly-NIA-2000463

---

## Rwanda

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Credit reference bureau, full-file (now TransUnion Rwanda) plus the central bank's own credit registry | National Bank of Rwanda (BNR) licenses and supervises | First credit information law in force 14 May 2010 | Law No. 73/2018 on the credit reporting system; BNR Regulation No. 27/2019 (Article 32: right to consent); BNR Directive 43/2025 on digital credit (from a secondary guide; not verified) |
| Umurenge SACCOs: one savings and credit cooperative per sector (416 in all), set up by government | Government and BNR | 2009 onward (date not verified here) | Cooperative and microfinance law |
| Single Digital ID (biometric) | National Identification Agency (NIDA) | Enrolment from 28 October 2025; old ID cards phased out by June 2027 | Data protection law 2021 (Law 058/2021, not checked here) |

### 2. How identity is used

- Everyone has a national ID number, used by banks, SACCOs and the bureau.
- The new digital ID: 5.8 million people biometrically enrolled and 6.6 million pre-enrolled by July 2026 (New Times). Cost reported as
  US$57 million or US$70 million (sources differ). Whether it runs on MOSIP is not verified in what I found.

### 3. Consent model

- The 2010 law: a lender may send a borrower's history to the bureau only with consent, signed with the loan application, and must get
  consent before pulling a report. **But if the borrower refuses, the bureau writes the refusal on the borrower's report** (New Times, 26 May
  2010). So refusing was visible to every lender, which makes the consent hard to refuse in practice.
- The 2019 BNR regulation lists rights to consent, access and correction.

### 4. Data scope

- Full-file from the start. TransUnion says its clients include 17 banks, 14 insurers, and all microfinance institutions and SACCOs
  (undated statement in New Times). By mid-2013, 57% of Umurenge SACCOs had already searched the bureau.
- All 416 Umurenge SACCOs were put on one digital system between January 2020 and June 2024. Before automation the sector had lost an estimated
  RWF 10 billion (to 2018); staff embezzlement of RWF 2 billion was later recovered. The SACCOs are being merged into district SACCOs (7 by
  August 2025) as a step toward a cooperative bank.

### 5. Money

- Not verified. Lenders pay the bureau per report.

### 6. Scale and coverage

| Measure | Number | Date and source |
| --- | --- | --- |
| Private bureau coverage, % of adults (World Bank method) | 15.8% | 2019, World Bank via IndexMundi |
| Adults with a formal credit history | about 38% (TransUnion Africa CEO; no source named) | New Times, 12 Mar 2026 |
| Adults using banking, mobile money or other formal services | more than 92% (no source named) | same |
| Umurenge SACCO interest rates | 24% now; minister expects 2% to 14% after merger | July 2025 |

Sources measure coverage differently, so 15.8% and 38% cannot be compared directly.

### 7. What worked

- Full-file reporting and inclusion of SACCOs early, so small rural loans build a record.
- Digitising all 416 SACCOs on one system (four and a half years). This is what lets small cooperatives report at all.

### 8. What failed or backfired

- **A gap between access and credit history**: over 92% of adults use some formal service but only about 38% have a credit history.
- **Paper-based SACCOs lost money to fraud and could not report** until they were automated. Some still have bad-loan ratios above BNR's 5% benchmark (July 2025).
- **Consent that marks a refusal** on the report is consent in name only.

### 9. Lesson for FINline

Small cooperatives (Ethiopia's SACCOs and Equbs) cannot report until they have a basic digital ledger; FINline's daily-file connector is the
right entry point, but some will need a hosted ledger first. Never mark a refusal of consent on anyone's record.

### Sources (Rwanda)

- New Times, 26 May 2010, overview of the credit information law: https://www.newtimes.co.rw/article/38551/an-overview-of-the-law-governing-credit-information-systems-in-rwanda/amp
- RegAlert, Rwanda lending and credit regulation (Law 73/2018, Regulation 27/2019): https://regalert.today/guides/lending/RW
- New Times, 12 Mar 2026, TransUnion Africa CEO interview (38%): https://www.newtimes.co.rw/article/34007/news/finance/what-will-shape-rwandas-next-phase-of-financial-inclusion/amp
- IndexMundi (World Bank data), private bureau coverage: https://www.indexmundi.com/facts/rwanda/private-credit-bureau-coverage
- The EastAfrican, 2013, credit bureau to issue scores (SACCO searches): https://www.theeastafrican.co.ke/tea/business/rwanda-credit-bureau-to-start-issuing-scores--1318976
- TransUnion newsroom, more credit solutions for Rwandans: https://newsroom.transunion.co.za/transunion-to-deliver-more-credit-solutions-to-rwandans/
- MINECOFIN, automation of 416 Umurenge SACCOs completed: https://minecofin.gov.rw/news-detail/automation-of-416-umurenge-saccos-completed
- AllAfrica, 17 Jul 2025, SACCO interest rates and consolidation: https://allafrica.com/stories/202507170406.html
- New Times, SACCOs recover RWF 2bn embezzled: https://www.newtimes.co.rw/article/27943/news/finance/umurenge-saccos-recover-rwf2bn-embezzled-by-staff
- BiometricUpdate, Mar 2026, Rwanda races to meet 2027 deadline: https://www.biometricupdate.com/202603/rwanda-races-to-meet-2027-deadline-for-digital-id-rollout
- New Times, over 4.4 million enrolled: https://www.newtimes.co.rw/article/36260/news/technology/over-44-million-enrolled-as-digital-id-rollout-expands-across-eastern-province

---

## Philippines

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Credit Information Corporation (CIC): a state-owned central credit registry that collects from all lenders and passes data to accredited private bureaus | Government corporation | Republic Act 9510, the Credit Information System Act, 2008 | RA 9510; CIC rules. A House bill filed in July 2025 (HB 1152) would abolish CIC and move it into the central bank (BSP); outcome not verified |
| PhilSys: national ID, built on MOSIP | Philippine Statistics Authority (PSA) | Law 2018 (RA 11055); mass registration from 2021 (from memory) | RA 11055 |
| Online lending app rules | Securities and Exchange Commission (SEC), National Privacy Commission (NPC) | 2019 onward | Lending Company Regulation Act (RA 9474); Data Privacy Act 2012 |

### 2. How identity is used

- **Matching was the main problem.** Before PhilSys there was no single number. The CIC matched on tax numbers (TIN) and other IDs; many
  microfinance borrowers had no TIN, and CIC had to change its ID rules to load them (CIC press release titles: "CIC resolves lack of TIN IDs
  among microfinance borrowers; database now covers 18.2M Filipinos"; "Borrowers' list expands as CIC tweaks ID system").
- CIC announced it would make its database "compatible with" the PhilSys number as a key (press release title; details not read).
- PhilSys: over 90 million registered and 90.29 million permanent numbers generated by late 2025. Only about 55 million plastic cards and
  48.3 million paper IDs had been delivered (BiometricUpdate, Feb 2026). The card printer's contract was ended for delays (under arbitration).
  Some banks refused to accept the ID until the central bank told them they must. 36 million people still had no card in April 2024.
- Authentication by biometric liveness check now works without the physical card (PSA workshop report, 2026).

### 3. Consent model

- **Mandatory submission without consent.** Every lender (banks, quasi-banks, cooperatives that lend, lending and financing companies,
  credit card issuers) must send all borrowers' basic credit data to CIC. Accredited bureaus then sell reports to lenders.

### 4. Data scope

- Full-file: positive and negative data, loan by loan. CIC says instalment (retail) transactions are more than half its data (BusinessWorld).
- Small institutions join through a registration, testing and validation process; one CIC-linked article says 606 entities submit and over a
  thousand more are "in various stages of onboarding" (undated). Earlier: 1,715 registered and 444 submitting (BusinessWorld, year not shown).

### 5. Money

- Lenders pay accredited bureaus; CIC charges bureaus. Prices not verified. CIC asked government for a ₱90 million subsidy to build the database
  and ₱35 million to upgrade its security (CIC press clippings, dates not verified).

### 6. Scale and speed

| Measure | Number | Date |
| --- | --- | --- |
| Unique borrowers in the CIC database | 13.4 million (at the 500th submitting entity) → 18.2 million → 30.7 million (about 45% of adults), with over 100 million contracts | dates of the first two not verified; 30.7 million in Jan 2022 |
| Credit reports generated | about 5 million (2023) → 10 million (2024) | Philstar, 15 Mar 2025 |
| Estimated market | about 70 million borrowers, 300 million outstanding contracts | CIC via Philstar, 2025 |

From the law (2008) to covering 45% of adults (2022) took about 14 years.

### 7. What worked

- One public registry that every lender must feed, shared with several private bureaus. This avoids Ghana's problem of each lender sending files to
  each bureau.
- Reports doubled in one year (2024) as fintech lenders began using the data.

### 8. What failed or backfired

- **Slow onboarding.** Thousands of lenders were registered but only hundreds submitted for years; small lenders struggled to produce clean files.
- **No single ID for matching** until PhilSys, and PhilSys itself had a card delivery backlog of tens of millions.
- **Abusive loan apps.** In 2019 the NPC charged three app companies for using contacts without consent and "publicly shaming" borrowers; the SEC
  ordered 19 apps to stop. The SEC later revoked licences of firms such as Super Cash Lending (Dec 2020) for shaming and threats. The government's
  anti-organised-crime commission (PAOCC) received 47,446 complaints about online lending apps between August 2024 and January 2026. Some apps used
  forged court orders to scare borrowers (Philstar, June 2025).
- **Institutional doubt.** A bill to abolish CIC (2025) shows the public registry model is still not settled after 17 years.

### 9. Lesson for FINline

The Philippines shows the cost of building the credit registry before the ID: years were lost matching people without a common number. Ethiopia
can do it the other way round, with Fayda as the key from day one, but must plan for people whose Fayda card or code is not yet working.

### Sources (Philippines)

- RA 9510 (Senate copy): https://ldr.senate.gov.ph/sites/default/files/2023-02/ra%25209510.pdf
- CIC, submission of data to the CIC: https://creditinfo.gov.ph/submission-data-cic
- CIC, list of submitting entities (as of 20 Dec 2024): https://creditinfo.gov.ph/AElist
- CIC press release, lack of TIN among microfinance borrowers (18.2M): https://creditinfo.gov.ph/node/682
- CIC press release, 500th submitting entity, 13.4M borrowers: https://creditinfo.gov.ph/node/649
- CIC clipping, borrowers' list expands as CIC tweaks ID system: https://creditinfo.gov.ph/node/692
- CIC clipping, ₱90M subsidy request: https://creditinfo.gov.ph/node/722 ; ₱35M security upgrade: https://creditinfo.gov.ph/node/723
- BusinessWorld, 2 Feb 2022, 30.7M borrowers in CIC database: https://www.bworldonline.com/banking-finance/2022/02/02/427190/records-of-30-7m-borrowers-now-in-cic-database
- BusinessWorld, instalment transactions more than half of CIC data: https://www.bworldonline.com/?p=270763
- Philstar, 15 Mar 2025, CIC generated 10 million reports in 2024: https://philstar.com/world/2025/03/15/2428401/cic-generates-10-million-credit-reports-2024
- House Bill 1152 (20th Congress): https://docs.congress.hrep.online/legisdocs/basic_20/HB01152.pdf
- PSA, 50 million Filipinos receive national ID: https://www.psa.gov.ph/content/50-million-filipinos-receive-national-id
- BiometricUpdate, Feb 2026, PhilSys authentication and delivery numbers: https://www.biometricupdate.com/202602/philippines-national-id-authentication-services-improve-social-protection-g2p-transactions
- Manila Bulletin, 26 Apr 2024, 36 million without cards: https://mb.com.ph/2024/4/26/36-million-filipinos-remain-without-national-id-cards
- Inquirer, BSP told banks to accept the ID: https://newsinfo.inquirer.net/1628241/psa-bsp-urged-speed-up-implementation-of-natl-id-program
- MOSIP Rewind 2025 (Philippines and Ethiopia as MOSIP deployments): https://www.mosip.io/pdf/MOSIP-Rewind-2025.pdf
- Inquirer, 2019, SEC orders 19 apps to stop; NPC charges: https://business.inquirer.net/?p=279116
- Philstar, 28 Dec 2020, Super Cash Lending licence revoked: https://www.philstar.com/business/2020/12/28/2066754/sec-revokes-super-cash-lendings-license
- Inquirer, PAOCC 47,446 complaints: https://newsinfo.inquirer.net/2196715/
- Philstar, 16 Jun 2025, crackdown on abusive apps: https://www.philstar.com/headlines/2025/06/16/2450995/crackdown-abusive-online-lending-apps-launched

---

## Indonesia

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| SLIK (Sistem Layanan Informasi Keuangan): public credit registry, replacing Bank Indonesia's SID ("BI checking") | Financial Services Authority (OJK) | Launched 27 April 2017; in full from 1 January 2018 | OJK regulations |
| Private credit bureaus (PEFINDO Biro Kredit, CLIK and others) | Private, licensed by OJK | 2015 onward (not verified here) | OJK |
| Fintech Data Center (FDC): shared loan history of P2P lenders | AFPI, the P2P lenders' association | 2020 (date not verified) | Industry rule under OJK |
| P2P lending ("pinjol") rules | OJK | 2016 onward; circular SEOJK 19/2023, replaced by SEOJK 19/2025 on 31 July 2025 | OJK |
| Anti-illegal-finance task force (Satgas PASTI, earlier Satgas Waspada Investasi) | OJK with police and ministries | 2017 onward | |

### 2. How identity is used

- Every resident has a NIK (population number) on the e-KTP card. SLIK and banks use it. Details of SLIK matching rules not verified.

### 3. Consent model

- SLIK: all regulated lenders must report; a person can see their own report (iDeb) from OJK, free according to consumer guides (not checked on OJK).
- P2P apps: the 2025 circular limited a borrower to at most three P2P platforms. In September 2026 OJK dropped the cap for platforms that keep bad
  loans (TWP90) at or below 5% and meet other conditions (Kontan, 18 Sep 2026).

### 4. Data scope

- SLIK covers banks, multifinance companies, cooperatives and licensed P2P lenders (consumer guides). P2P lenders also share through AFPI's FDC,
  which is used to spot people applying to several apps at once.

### 5. Money

- Not verified.

### 6. Scale

| Measure | Number | Date |
| --- | --- | --- |
| P2P loans outstanding | Rp 80.07 trillion (Feb 2025) → Rp 90.99 trillion (Sept 2025) → Rp 105.63 trillion (July 2026, up 24.76% in a year) | Bisnis, Kontan |
| P2P bad loans (90+ days late, TWP90) | 3.19% (May 2025), 2.82% (Sept 2025; 22 platforms, 22.9% of licensed ones, above 5%), 4.32% (July 2026) | Bisnis, Kontan |
| Illegal lending entities shut down | 14,005 illegal financial entities from 2017 to 12 Nov 2025, of which 11,873 illegal online or private lenders; 2,263 illegal online lenders in 2025 alone | OJK via Bisnis (15 Nov 2025; 12 Jan 2026) |
| Complaints about illegal lending | 19,711 (2019-2021), 9,270 of them "severe"; 21,249 about illegal apps in 2025 | OJK |
| Complaints about debt collectors | 13,540 (1 Jan 2024 to 30 Jan 2025), 7,993 about online lenders | OJK via VOI |

### 7. What worked

- One public registry (SLIK) that took over from the central bank and widened to non-banks and P2P lenders.
- An industry data center (FDC) so that P2P lenders can see each other's loans: this is the "loans open elsewhere" signal FINline shows.

### 8. What failed or backfired

- **Illegal apps faster than enforcement.** Almost 12,000 illegal online or private lenders stopped from 2017 to November 2025, and new ones keep appearing (951 more in the first
  half of 2026).
- **Contact terror.** OJK listed collection by messaging all phone contacts, intimidation and sexual harassment among complaint types. Press reports
  link some suicides to this; there are no official counts.
- **Debt collectors outside supervision.** A 2025 law study found collection agents are not under OJK's direct control.
- **Caps that do not hold.** The three-platform cap was dropped about a year after it was set. Bad loans rose from 2.8% to 4.3% in under a year.

### 9. Lesson for FINline

The worst harm in Indonesia came from unlicensed apps that read phone contacts, not from the credit registry. FINline should only serve licensed
lenders, and its "loans open elsewhere" warning is the tool Indonesia's lenders built for themselves (FDC) after the fact.

### Sources (Indonesia)

- OJK, press release on SLIK launch (27 Apr 2017): https://ojk.go.id:443/en/berita-dan-kegiatan/siaran-pers/Pages/Press-Release-OJK-Launches-Financial-Information-Services-System-(SLIK)-to-Enhance-Debtor-Information-System.aspx
- OJK, SLIK in full from 1 January 2018: https://ojk.go.id/en/berita-dan-kegiatan/info-terkini/Pages/OJK-to-Run-SLIK-in-Full-on-1-January-2018.aspx
- OJK, public starts using SLIK (2018): https://ojk.go.id/en/berita-dan-kegiatan/siaran-pers/Pages/Press-Release-Public-Starts-Using-OJK-s-SLIK.aspx
- Bisnis, 15 Nov 2025, 14,005 entities and 11,873 illegal lenders stopped since 2017 (read through the archive.org copy): https://finansial.bisnis.com/read/20251115/89/1929049/daftar-226-pinjol-ilegal-yang-diblokir-ojk-2025-raja-uang-hingga-dana-kita
- Bisnis, 12 Jan 2026, 2,263 illegal online lenders stopped in 2025 (read through the archive.org copy): https://finansial.bisnis.com/read/20260112/563/1943665/ojk-hentikan-2263-pinjaman-online-pinjol-ilegal-pada-2025
- Bisnis, 16 Sep 2026, 951 illegal apps in first half 2026: https://finansial.bisnis.com/read/20260916/563/2004591/waspada-satgas-pasti-ojk-basmi-951-pinjol-ilegal-di-semester-i2026
- Bisnis, 18 Jul 2025, TWP90 3.19%: https://finansial.bisnis.com/read/20250718/563/1894491/twp90-p2p-lending-319-per-mei-2025-23-pinjol-punya-kredit-macet-di-atas-5
- Bisnis, 11 Nov 2025, 22 platforms above 5%: https://finansial.bisnis.com/read/20251111/563/1927806/22-pinjol-punya-kredit-macet-twp90-tinggi-di-atas-5-per-september-2025
- Bisnis, 11 Apr 2025, outstanding Rp 80.07 trillion: https://finansial.bisnis.com/read/20250411/563/1868457/ojk-catat-outstanding-fintech-p2p-lending-tembus-rp8007-triliun-tumbuh-3106
- Kontan, Sept 2025 outstanding Rp 90.99 trillion: https://keuangan.kontan.co.id/news/tumbuh-2216-pembiayaan-fintech-lending-capai-rp-9099-triliun-per-september-2025
- Kontan, 18 Sep 2026, three-platform cap dropped; TWP90 4.32%: https://keuangan.kontan.co.id/news/batas-pinjaman-3-fintech-lending-tak-berlaku-risiko-kredit-jadi-sorotan
- Rajah & Tann, SEOJK 19/2025 replaces 19/2023: https://www.rajahtannasia.com/viewpoints/whats-changing-in-p2p-lending-a-look-at-the-latest-ojk-circular-letter/
- VOI, OJK complaints 2019-2021 and harassment types: https://voi.id/en/amp/95274
- VOI, 13,540 debt collection complaints: https://voi.id/en/amp/462102
- Jakarta Post, 21 Sep 2021, the pinjol trap: https://www.thejakartapost.com/paper/2021/09/21/the-pinjol-trap-the-horrors-of-payday-loans-in-pandemic-stricken-indonesia.html
- Jakarta Post, 7 Oct 2023, "one death is just too many": https://www.thejakartapost.com/opinion/2023/10/07/debt-collection-practices-one-death-is-just-too-many
- Universitas Negeri Semarang law journal (debt collectors outside OJK control): https://journal.unnes.ac.id/journals/ipmhi/article/download/44880/9172/155869

---

## China

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Credit Reference Center (CRC): state credit register of every bank loan | People's Bank of China (PBOC) | 2006 (from memory); second-generation system January 2020 | Regulation on the Credit Reporting Industry (2013); PBOC |
| Trial private scoring by 8 firms, including Ant's Sesame Credit and Tencent Credit | Firms named by PBOC | January 2015 (from memory) | None was ever licensed; PBOC withdrew the trial in 2018 |
| Baihang Credit: one licensed private bureau for internet lenders | National Internet Finance Association of China 36%; the 8 trial firms 8% each | Licensed January 2018; opened May 2018 | PBOC |
| Pudao Credit: second licensed personal bureau (shareholders include JD.com and Xiaomi) | Beijing state-backed group with tech firms | Licensed late 2020/2021 (date not verified) | PBOC |
| Measures for the Administration of Credit Reporting Business | PBOC | Released 30 Sept 2021; in force 1 Jan 2022; 18-month transition | PBOC; Personal Information Protection Law (in force 1 Nov 2021) |

### 2. How identity is used

- Everyone has an 18-digit resident identity number; banks and the CRC use it, so matching is exact.

### 3. Consent model

- The 2021 Measures require "minimum and necessary" collection and "inform and seek consent". Before them, platforms shared scoring data with
  lenders directly, often without clear consent.
- Since 2022, banks may not obtain credit data from unlicensed firms. A platform that wants to share data must own part of a licensed bureau or
  work through one (Caixin, 5 Nov 2021).

### 4. Data scope

- CRC: full-file data from all banks and many non-bank lenders. Utility bill data has been hard to add (Caixin, April 2019).
- Baihang: data from online lenders; Baihang had no access to the PBOC database (chinabankingnews).

### 5. Money

- Not verified.

### 6. Scale

| Measure | Number | Date |
| --- | --- | --- |
| People in the CRC | 1.02 billion individuals and over 28 million companies | end of 2019 (Global Times / SCMP) |
| P2P lending platforms | about 5,000 at the peak → 3 (Nov 2020) → 0 | Caixin; SCMP |
| Unpaid P2P debt to investors | more than 800 billion yuan (about US$115 billion) | August 2020 (CBIRC chairman) |
| Credit reporting firms in China (all kinds) | estimated more than 1,000, many unsupervised | Caixin, Nov 2021 |

### 7. What worked

- A single state register with exact ID matching reached about 1 billion people.
- Clear licensing: since 2022 only licensed bureaus may sell credit data to banks.

### 8. What failed or backfired

- **Private scores without data sharing.** The 8 trial firms each kept their own data. Reports say Alibaba and Tencent refused to share loan
  data with Baihang. Without shared data, lenders could not see a person's loans at other platforms.
- **P2P collapse.** About 5,000 platforms collapsed or were closed between 2018 and 2020, leaving more than 800 billion yuan unpaid.
- **Unlicensed scoring.** The PBOC fined Pengyuan Credit nearly 20 million yuan in December 2020 for personal credit checks without a licence.
- **Big-platform risk.** Regulators halted Ant Group's US$37 billion IPO on 3 November 2020; its online lending (Huabei, Jiebei) earned 34.7% of
  revenue and came under new microlending rules.

### 9. Lesson for FINline

Scores built by each platform on its own data, with no duty to share, gave lenders a partial view and ended in a crackdown. FINline's rule
"a lender can ask only if it also answers" is the fix China imposed by law in 2021. Keep FINline licensed and supervised before it scores at scale.

### Sources (China)

- Caixin, 5 Nov 2021, regulatory wave hits credit reporting: https://www.caixinglobal.com/2021-11-05/in-depth-chinas-regulatory-wave-hits-the-credit-reporting-industry-101801141.html
- Caixin, 28 May 2018, unified platform boots private firms: https://www.caixinglobal.com/2018-05-28/launch-of-unified-platform-boots-private-firms-from-personal-credit-business-101258187.html
- China Daily, 23 May 2018, Baihang starts operation: https://global.chinadaily.com.cn/a/201805/23/WS5b0584e8a3103f6866eea313.html
- BIIA, the Baihang story: https://www.biia.com/chinas-private-sector-credit-information-services-the-baihang-story
- Kapronasia, Baihang receives its licence: https://www.kapronasia.com/china-banking-research-category/baihang-credit-finally-receives-its-license-although-the-future-remains-bleak.html
- Business & Human Rights Resource Centre, Alibaba and Tencent refuse to share loan data: https://business-humanrights.org/en/china-alibaba-and-tencent-refuse-to-share-loans-data-with-government-backed-credit-scoring-company
- SCMP, Pudao Credit on track for second licence: https://scmp.com/tech/policy/article/3113198/xiaomi-jdcom-backed-firm-track-become-chinas-second-personal-credit
- Caixin, 7 Nov 2020, three P2P lenders left: https://www.caixinglobal.com/2020-11-07/chinas-3-year-crackdown-leaves-just-3-p2p-lenders-standing-101624086.html
- SCMP, P2P purge leaves millions of victims: https://www.scmp.com/economy/china-economy/article/3115580/chinas-p2p-purge-leaves-millions-victims-out-cold-losses
- TechNode, 14 Nov 2020, Ant IPO that wasn't: https://technode.com/2020/11/14/ant-group-the-biggest-ipo-that-wasnt/
- Al Jazeera, 3 Nov 2020, Ant IPO suspended: https://www.aljazeera.com/amp/economy/2020/11/3/listing-interrupted-ant-group-ipo-suspended-by-shanghai-exchange
- SCMP, CRC covers 1 billion people and 28 million firms: https://www.scmp.com/economy/china-economy/article/3046739/chinas-financial-credit-database-1-billion-people-28-million
- PBOC, Measures for the Administration of Credit Reporting Services: https://camlmac.pbc.gov.cn/en/3688241/3688687/3688693/2025092319420269630/index.html
- Caixin, April 2019, utility bills challenge: https://www.caixinglobal.com/2019-04-23/utility-bills-challenge-central-bank-efforts-to-revamp-credit-reporting-system-101412570.html

---

## United Kingdom

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Three private credit reference agencies (Experian, Equifax, TransUnion) sharing under the "Principles of Reciprocity" | Industry; reciprocity overseen by SCOR (Steering Committee on Reciprocity) | Decades old | Consumer Credit Act; FCA; UK GDPR |
| Open Banking: the 9 largest banks ("CMA9") forced to build common APIs | Competition and Markets Authority (CMA) order; Open Banking Implementation Entity (now Open Banking Limited) | CMA Retail Banking Order 2017; live 13 January 2018 (both from memory) | CMA order; Payment Services Regulations 2017 (PSD2); FCA |
| Review of credit information | Financial Conduct Authority (FCA) | Credit Information Market Study, final report 5 Dec 2023; industry working group from Jan 2024 | FCA |

### 2. How identity is used

- No national ID. Bureaus match on name, address history, date of birth, and electoral roll; open banking relies on the bank's own login.

### 3. Consent model

- Open banking is opt-in. The third-party app shows the consent screen; the person then logs in at their own bank (redirect).
- From 26 March 2022 people no longer had to log in again at the bank every 90 days. Instead the third party must ask the person to
  reconfirm consent at least every 90 days, with a simple yes or no, and must stop if there is no answer (FCA PS21/19, published 29 Nov 2021).
- Bureaus: reciprocity means a lender receives only the kind of data it supplies (positive for positive). A lender that shares only defaults
  sees only defaults. This is the same rule as FINline's "ask only if you answer" (SCOR principles; text not read here).

### 4. Data scope

- Bureaus: full-file, monthly, from banks, card issuers, utilities, telecoms and others.
- Open banking: current account and card transactions and payments; used by lenders for income and affordability checks.

### 5. Money

- Bureau checks are paid by lenders; a person's statutory credit file is free.
- Open banking data access is free to third parties by law; the CMA9 paid to build it. Total cost not verified (industry estimates exist but
  I did not find an official one).

### 6. Scale and speed

| Measure | Number | Date |
| --- | --- | --- |
| Open banking users | 7 million (FF News; date not checked) → 13.3 million (March 2025) → 15 million (July 2025) → over 18 million (2026) | Open Banking Limited |
| Payments | first month above 40 million (May 2026); 40.16 million in June 2026 | OBL |
| API calls | 2 billion in one month (2025); 100 billion cumulative | OBL |

OBL counts user connections, not unique people, so one person using two apps counts twice. From launch (2018) to about a quarter of adults
took roughly seven years.

### 7. What worked

- A legal order forced the largest banks to build one standard. By June 2026 payments, not only data sharing, passed 40 million a month.
- Replacing the 90-day bank re-login with a simple reconfirmation in the app removed a step the FCA saw as a barrier.
- Reciprocity keeps bureaus fed: lenders must give to get.

### 8. What failed or backfired

- **Slow uptake.** 13.3 million user connections in March 2025, seven years after launch, and these are connections, not unique people.
- **Bureau data differ.** The FCA found significant differences in data between the three bureaus, and found consumers had little awareness of
  how to see and dispute their file (interim report 2022). It called the SCOR governance arrangements inadequate and proposed a common data
  format and a new Credit Reporting Governance Body (final report, Dec 2023).

### 9. Lesson for FINline

The UK treated sending people back to their bank every 90 days as a barrier, and replaced it with a simple yes/no in the app. FINline's consent
lasts 30 days per application, which is fine for one loan, but monitoring needs a light reconfirmation, not a full Fayda check each time.

### Sources (United Kingdom)

- Open Banking Limited, about us (user numbers): https://www.openbanking.org.uk/about-us/
- Open Banking Limited, 2 Sep 2025, 2 billion API calls and 15 million users: https://www.openbanking.org.uk/insights/2-billion-api-calls-and-15-million-users-a-landmark-month-for-open-banking-in-the-uk/
- TechRepublic, 16 million users at 8th anniversary: https://www.techrepublic.com/article/news-uk-open-banking-eighth-anniversary/
- FF News, 7 million users milestone: https://ffnews.com/newsarticle/uk-reaches-7-million-open-banking-users-milestone/
- FCA, open banking: a year of progress (2025): https://www.fca.org.uk/news/news-stories/open-banking-2025-progress
- Open Banking Limited, FCA publishes changes to 90-day reauthentication: https://www.openbanking.org.uk/news/fca-publishes-changes-to-90-day-reauthentication-rules/
- Finextra, FCA removes 3-month re-authentication: https://finextra.com/newsarticle/39307/fca-boosts-open-banking-by-removing-3-month-re-authentication-requirement
- FCA, MS19/1 Credit Information Market Study: https://www.fca.org.uk/publications/market-studies/ms19-1-credit-information-market-study
- FCA, final report MS19/1.3: https://www.fca.org.uk/publication/market-studies/ms-19-1-3.pdf
- Hogan Lovells, remedies package summary: https://hoganlovells.com/en/publications/credit-information-uk-fca-publishes-final-report-with-remedies-package-for-improving-the-market
- FCA feedback to the Interim Working Group, July 2025: https://www.fca.org.uk/publication/corporate/iwg-final-report-fca-feedback.pdf

---

## Australia

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Comprehensive credit reporting (positive data) at private bureaus (Equifax, Experian, illion) | Industry; mandated by government | Allowed from March 2014 (Privacy Act reforms); mandatory for the four largest banks from July 2018 | Privacy Act Part IIIA; National Consumer Credit Protection Act amendments (mandatory regime); OAIC and ASIC |
| Financial hardship information on credit files | Government | 1 July 2022 | Credit reporting amendments (Bills Digest No. 83, 2019-20) |
| Consumer Data Right (CDR): consent-based data sharing, starting with banking | Treasury; ACCC; Data Standards Body | Banking from July 2020 (major banks; from memory); energy later; telecoms paused in 2024 | Competition and Consumer Act Part IVD |

### 2. How identity is used

- No national ID number for credit. Bureaus match on name, date of birth, address and licence numbers. CDR uses the bank's own login.

### 3. Consent model

- CDR: opt-in per data recipient, with detailed consent screens shown by the accredited recipient, then authentication at the bank. Each
  use needed its own consent; the 2024 reset proposed letting several consents be bundled into one action.
- Comprehensive credit reporting: lenders report without per-request consent; a person can get a free report.
- Hardship arrangements appear on the file but the reason is left out, and bureaus may not use hardship information in the score.

### 4. Data scope

- Bureaus: repayment history (on time or months late), credit limits, account open and close dates, defaults, hardship flags.
- CDR: account and transaction data from banks; energy data.

### 5. Money

- CDR data holders paid to build it. A Treasury-commissioned review (Dec 2023) put implementation costs per institution between under A$1 million
  and "well over" A$100 million; it said costs "massively exceeded original estimates" (as reported by Pinsent Masons). No industry total found.

### 6. Scale

| Measure | Number | Date |
| --- | --- | --- |
| Bank customers with an active CDR data-sharing arrangement | 0.31% | End of 2023 (Australian Banking Association review, July 2024; quoted by Pinsent Masons, Nov 2024) |
| Businesses sharing data at some banks | "fewer than 10" in total (Australian Banking Association) | 2024 |
| Positive credit reporting | voluntary 2014-2018 with low uptake; mandatory for big four from 2018 | |

### 7. What worked

- Making positive reporting mandatory for the largest banks after four years of voluntary low take-up. Treasury's 2025 review says later
  changes "promoted strong uptake" of credit reporting.
- Hardship flags kept out of the score: people can ask for help without being punished in the score.

### 8. What failed or backfired

- **CDR cost far more than expected and few people used it**: 0.31% of bank customers had an active data-sharing arrangement
  at the end of 2023 (Australian Banking Association). Treasury's cost review speaks only of "the very low level of usage". The government announced a
  "reset" in August 2024: bundle consents, add non-bank lending and buy-now-pay-later (target mid-2026), pause telecoms, study a ban on screen scraping.
- **Too much consent friction.** Separate consents for each action were one of the problems the reset named.
- **Benefits of positive data questioned.** Consumer groups said in 2024 there was no compelling evidence that comprehensive reporting lowered
  rates or improved inclusion for people with good records (Financial Rights Legal Centre, joint submission).

### 9. Lesson for FINline

An expensive, general-purpose consent system with heavy consent screens can reach almost nobody (0.31%). Build one narrow use, the loan
application, make it fast, and keep the cost low for each lender. Keep hardship and forbearance out of the score, as FINline already does.

### Sources (Australia)

- Australian Banking Association, CDR Strategic Review (Accenture), July 2024 (0.31%): https://www.ausbanking.org.au/wp-content/uploads/2024/07/CDR-Strategic-Review_July-2024.pdf
- Pinsent Masons, 4 Nov 2024, Australia plans reset of CDR: https://www.pinsentmasons.com/out-law/analysis/australia-plans-reset-consumer-data-right-regime
- Treasury, CDR compliance costs review report (2024): https://treasury.gov.au/publication/p2024-512569
- Minister's media release, 9 Aug 2024, reset of CDR: https://ministers.treasury.gov.au/ministers/stephen-jones-2022/media-releases/albanese-government-reset-consumer-data-right
- FinTech Futures, ABA says CDR "isn't delivering": https://fintechfutures.com/?p=15357302
- Treasury, 2025, review of Australia's credit reporting framework: https://treasury.gov.au/sites/default/files/2025-08/review-of-australias-credit-reporting-framewor.pdf
- Parliament of Australia, Bills Digest No. 83 2019-20 (mandatory CCR, hardship information): https://www.aph.gov.au/Parliamentary_Business/Bills_Legislation/bd/bd1920a/20bd083
- Westpac, 2018, CCR mandatory from July 2018: https://westpac.com.au/news/money-matters/2018/04/ccr-and-a-peek-inside-my-credit-check-up
- HSBC Australia, hardship information since 1 July 2022: https://www.hsbc.com.au/legal/credit-reporting/
- Financial Rights Legal Centre, joint consumer submission, 11 Jun 2024: https://financialrights.org.au/wp-content/uploads/2024/06/240611_Joint-Consumer-Submission_AGD-Review-of-CR-Framework_FINAL.pdf

---

## South Africa

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| Private credit bureaus (TransUnion, Experian, XDS, Compuscan and others), full-file | Private, registered with the National Credit Regulator (NCR) | National Credit Act 2005 (in force 2007) | National Credit Act; NCR; Protection of Personal Information Act (Information Regulator) |
| Credit "amnesties": removal of adverse data | Department of Trade and Industry | 2007 and 1 April 2014 | Regulations under the National Credit Act |
| Reckless lending and affordability rules | NCR | Act of 2005; affordability assessment regulations (2015; details not verified here) | National Credit Act |

### 2. How identity is used

- A 13-digit national ID number for every citizen; bureaus and lenders match on it.

### 3. Consent model

- Lenders report all accounts to bureaus without per-request consent. Consumers get a free report each year (not checked line by line).

### 4. Data scope

- Full-file: banks, retailers (store cards), microlenders, telecoms, judgments and debt review flags.

### 5. Money

- Lenders pay per enquiry. Prices not verified.

### 6. Scale (NCR Credit Bureau Monitor)

| Measure | Number | Date |
| --- | --- | --- |
| Credit-active consumers | 29.24 million | June 2025 |
| Consumers with impaired records | 10.22 million (35.71%, Dec 2024) → 10.54 million (June 2025) | NCR |
| Bureau coverage of adults (World Bank method) | 66.5% | 2019, cited by IFC |

### 7. What worked

- Very wide coverage: about 29 million credit-active people (population about 63 million; not checked), with exact ID matching.
- A regulator that publishes the state of the credit market every quarter (the Credit Bureau Monitor since 2007).

### 8. What failed or backfired

- **Over-indebtedness despite full data.** More than a third of credit-active consumers have impaired records. Full data does not stop
  lenders from lending too much if they profit anyway.
- **Amnesties did not hold.** The Minister said about 48% of those who benefited from the 2007 amnesty were soon listed negatively again.
  After the 1 April 2014 amnesty, one bureau (Compuscan) counted 2.01 million consumers back at adverse status by the end of 2014 and said removing
  data made risk harder to judge. A legal study (Kelly-Louw, 2015) argued the amnesty undermined accurate credit information.
- **Bureaus are a target.** August 2020: Experian handed data on about 24 million people and 793,749 businesses to a fraudster posing as a client
  (The Register; SABRIC put it at up to 24 million people and 800,000 businesses). March 2022: hackers entered a TransUnion server using an authorised client's login and demanded US$15 million; TransUnion confirmed at
  least 3 million people affected. The Information Regulator later issued an enforcement notice against TransUnion.

### 9. Lesson for FINline

A central copy of everyone's data is a prize for criminals, and the biggest breaches came through fake or stolen client logins, not clever
hacking. FINline's "no central copy" design and per-staff console logins address this; client vetting at onboarding matters as much as encryption.
Erasing bad records by decree (amnesty) does not fix over-borrowing; FINline's time-limited forgetting and forbearance rules are a narrower tool.

### Sources (South Africa)

- NCR, Credit Bureau Monitor Q2 2025: https://www.ncr.org.za/documents/CBM/CBM Q2 2025.pdf
- NCR, Credit Bureau Monitor Q4 2024: https://www.ncr.org.za/documents/CBM/CBM%20Q4%202024.pdf
- Government of South Africa, Minister Rob Davies on removal of adverse information (2007 amnesty relisting): https://www.gov.za/news/media-statements/minister-rob-davies-removal-adverse-credit-information-and-information-paid
- Government of South Africa, consumers still responsible for debts despite amnesty: https://www.gov.za/news/media-statements/consumers-will-still-be-responsible-their-debts-despite-credit-amnesty-27-nov
- Mail & Guardian, Compuscan on adverse status after amnesty: https://mg.co.za/?p=217300
- Kelly-Louw, De Jure Law Journal vol 48(1), 2015: https://www.dejure.up.ac.za/articles-vol-48-1/kelly-louw-m
- The Register, 20 Aug 2020, Experian 24 million South Africans: https://www.theregister.com/2020/08/20/experian_24m_south_africans_data_breach/
- TimesLIVE, 20 Aug 2020, how Experian was duped: https://www.timeslive.co.za/amp/news/south-africa/2020-08-20-how-experian-was-duped-into-handing-over-data-on-24-million-south-africans/
- TimesLIVE, 27 Mar 2022, TransUnion says at least 3 million affected: https://www.timeslive.co.za/news/south-africa/2022-03-27-transunion-says-at-least-three-million-people-affected-by-data-breach/
- BusinessTech, TransUnion ransom R225 million: https://businesstech.co.za/news/cloud-hosting/569658/transunion-cyber-attack-hackers-demand-r225-million-ransom/
- The Citizen, Information Regulator enforcement notice against TransUnion: https://citizen.co.za/business/regulator-issues-enforcement-notice-against-transunion-for-hack-in-2022
- IFC 2023 (66.5% coverage comparison), see Nigeria sources.

---

## Pakistan

### 1. What was built, by whom, when, under which law

| Part | Who | Started | Law and regulator |
| --- | --- | --- | --- |
| eCIB: the central bank's credit register | State Bank of Pakistan (SBP) | Established December 1992; online since April 2003 | SBP rules; eCIB Master Circular |
| Private credit bureaus | Licensed by SBP | Credit Bureaus Act 2015 | SBP |
| NADRA: national biometric ID (CNIC) and Biometric Verification System used by banks and phone companies | National Database and Registration Authority | 2000 | NADRA Ordinance 2000 |
| Digital nano-lending apps (run by licensed non-bank finance companies) | Securities and Exchange Commission of Pakistan (SECP) | SECP Circular 15 (2022); stricter rules January and August 2023 | SECP |

### 2. How identity is used

- The 13-digit CNIC is the key for eCIB, bank accounts and SIMs. In 2015, after a terror attack, 103 million prepaid SIMs had to be re-verified by
  fingerprint within about 90 days; reports of SIMs blocked range from 16.7 million to 27.5 million (Dawn, Express Tribune).
- **Breach of the ID database.** A government joint investigation team found that data of as many as 2.7 million people were compromised
  between 2019 and 2023, with NADRA offices in Karachi, Multan and Peshawar allegedly involved (Dawn, 27 Mar 2024). Pakistan Today reported
  that the data went through Dubai and was sold in Argentina and Romania (27 Mar 2024), and that eight officials were suspended (28 Mar 2024).

### 3. Consent model

- eCIB: all banks, development finance institutions, non-bank finance companies and microfinance banks are members and must report
  "irrespective of any limit" (SBP FAQ). Early on, only borrowers of Rs 500,000 and above were reported (Dawn, 2003). No per-request consent described.
- From July 2021, eCIB reports show two years of negative history for individuals, up from one (SBP press release, 9 Apr 2021).

### 4. Data scope

- Full-file for all regulated lenders. Digital nano-lenders are non-bank finance companies, so they are inside the reporting perimeter if licensed.

### 5. Money

- Not verified.

### 6. Scale

- eCIB coverage numbers not found (not verified).
- Loan apps: Google removed 58 unauthorised lending apps after SECP talks (Jan 2023), 84 by July 2023 and 115 by August 2023. From 31 May 2023 Google
  allowed only SECP-approved loan apps in Pakistan. SECP blocked 142 more unauthorised apps (Nov 2024) and 141 (May 2025).

### 7. What worked

- Reporting with no minimum loan size: small loans count.
- Working with the app store: Google's rule (31 May 2023) that only licensed loan apps may be listed cut the number of illegal apps quickly.

### 8. What failed or backfired

- **Loan app blackmail.** A Rawalpindi man, Muhammad Masood, killed himself on 11 July 2023 after an illegal lender blackmailed him (one source,
  ProPakistani); the crackdown followed. SECP's August 2023 measures targeted "predatory lending" in nano-lending.
- **Insider theft of ID data** at the national ID authority itself, for four years before discovery.

### 9. Lesson for FINline

The ID authority's own staff were the leak. FINline never stores the Fayda number, logs every staff look-up, and lists staff who keep trying: keep
it that way, and ask Fayda's operator for the same audit on its side.

### Sources (Pakistan)

- SBP, eCIB about and FAQ: https://www.sbp.org.pk/ecib/about.htm and https://www.sbp.org.pk/ecib/faq.htm
- SBP press release, 9 Apr 2021, two years of negative history: https://www.sbp.org.pk/press/2021/Pr-09-Apr-21.pdf
- Dawn, SBP to retain defaulters' history for two years: https://www.dawn.com/news/1617385
- Dawn, SBP launches electronic credit information bureau (2003): https://www.dawn.com/news/202916/sbp-launches-electronic-credit-information-bureau
- SECP press release, 7 Aug 2023, predatory lending in digital nano lending: https://www.secp.gov.pk/wp-content/uploads/2023/08/Press-Release-Aug-7-SECP-strengthens-measures-to-prevent-predatory-lending-in-Digital-Nano-Lending.pdf
- SECP press release, 8 Aug 2023, SECP and FIA (115 apps removed): https://www.secp.gov.pk/wp-content/uploads/2023/08/Press-Release-Aug-8-SECP-FIA-to-collaborate-for-a-secure-digital-financial-system.pdf
- ProPakistani, 19 Jul 2023, actions against illegal apps (Masood case): https://propakistani.pk/2023/07/19/secp-highlights-actions-against-illegal-digital-lending-apps/
- Business Recorder, Google agrees to ban non-licensed apps: https://www.brecorder.com/news/amp/40228900
- Profit, 26 Nov 2024, 142 apps blocked: https://profit.pakistantoday.com.pk/2024/11/26/secp-blocks-142-unauthorized-digital-lending-apps/
- Crowdfund Insider, May 2025, 141 fake loan apps banned: https://www.crowdfundinsider.com/2025/05/239992-pakistan-bans-141-fake-loan-apps-in-digital-lending-crackdown/
- Pakistan Today, 27 Mar 2024, data of 2.7 million stolen: https://www.pakistantoday.com.pk/2024/03/27/personal-data-of-2-7-million-pakistanis-stolen-from-nadra-database
- Pakistan Today, 28 Mar 2024, eight NADRA officials suspended: https://www.pakistantoday.com.pk/2024/03/28/crackdown-eight-nadra-officials-suspended-following-data-theft-scandal
- Dawn, 2.7m citizens' data compromised over five years: https://www.dawn.com/news/1824026/27m-citizens-data-compromised-over-five-years-probe-finds
- Express Tribune, 27.5m SIMs blocked (2015): https://tribune.com.pk/story/887510/PTA chief
- Dawn, deadline for SIM verification ends: https://www.dawn.com/news/1175413/deadline-for-sim-verification-ends-today

---

## Thailand

### 1-2. What was built and how identity is used

- **National Credit Bureau (NCB)**, under the Credit Information Business Act B.E. 2545 (2002); regulated by the Bank of Thailand and the Committee for
  the Protection of Credit Information. Matching uses the 13-digit national ID.
- **NDID (National Digital ID)**: a platform owned by banks and others and backed by the Bank of Thailand. Banks act as "identity providers": a person
  already checked by their bank can prove who they are to a new company. NDID itself stores no user data, only a log of requests (blockchain-based).
  Reported use: over 9 million active users (2025); more than 30 million registered accounts and about 2 million transactions a month (2026 industry
  article). These measure different things.

### 3. Consent model

- **Per-disclosure consent by law.** The bureau must get the person's prior consent before giving their data to a member lender (Credit Information
  Business Act, as summarised in a Thai law review). In practice lenders collect it on the application form, even by fax.

### 4. Data scope and the cooperative gap

- The bureau can normally see only its members' data. Savings and credit cooperatives were often not members, so their loans were hidden. In
  November 2024 the Bank of Thailand held hearings on a rule (due January 2025) letting the bureau see cooperative members' records for people in a
  debt rehabilitation programme, so other lenders would not lend to them while they repay (The Nation, 4 Nov 2024).

### 5-8. Money, scale, results

- NCB pricing and member counts not verified. Thailand's household debt is high (about 90% of GDP is widely reported; not verified here).
- **Worked**: a bank-run identity network (NDID) lets one bank's checked customer open accounts elsewhere online.
- **Failed**: cooperatives outside the bureau let people borrow in two places unseen; the fix came only as part of a debt rescue.

### 9. Lesson for FINline

Ethiopia's SACCOs and microfinance institutions must be inside FINline from the start, or the most indebted people will be invisible. Thailand's
"banks vouch for identity" model is also a fallback for people whose Fayda fingerprint fails.

### Sources (Thailand)

- The Nation, 4 Nov 2024, credit bureau to access debtors' records (cooperatives): https://www.nationthailand.com/business/economy/40042964
- Thai law review on consent before disclosure (TCI ThaiJO): https://so05.tci-thaijo.org/index.php/lawjournal/article/view/264433
- ANU Open Research, Credit Information Business Act B.E. 2545: https://openresearch-repository.anu.edu.au/items/ef2d2ab6-0d75-4915-87cf-dc05f25aa65e
- KTC consent form referencing the Act: https://www.ktc.co.th/sites/cs/assets/support/download/document/Consent-for-Disclose-Information-via-Facsimile.pdf
- BiometricUpdate, June 2025, NDID decentralised identity (9 million users): https://www.biometricupdate.com/202506/thailand-accelerates-decentralized-digital-identity-with-ndid
- BiometricUpdate, Mar 2023, Thailand's blockchain digital ID infrastructure: https://www.biometricupdate.com/202303/thailands-blockchain-digital-id-infrastructure-an-ecosystem-in-an-id-ecosystem
- Didit, NDID guide (30 million accounts, 2 million a month; industry source): https://didit.me/id/blog/ndid-thailand

---

## Egypt

### 1-4. What was built, identity, consent, data

- **I-Score (Egyptian Credit Bureau)**: founded 5 September 2005 with central bank support, licensed by the Central Bank of Egypt's board on 22 January
  2008; the only licensed private credit bureau. Banks report to it; the Financial Regulatory Authority (FRA) requires non-bank lenders (consumer
  finance, microfinance) to report every approved credit limit as soon as it is granted, and to connect electronically within three months of the
  rule (Ahram; FRA circular). Which identifier I-Score matches on is not verified.

### 6. Scale

| Measure | Number | Date |
| --- | --- | --- |
| People in I-Score | 9.95 million individuals and 139,600 small firms | July 2015 (Daily News Egypt) |
| People in I-Score | 18.6 million individuals and 415,000 small firms | December 2020 |
| Credit facilities registered | 72 million | October 2015 |
| Institutions using I-Score | 913 banks and financial institutions | (Daily News Egypt, date not verified) |

### 7-8. Worked and failed

- **Worked**: real-time reporting rules for non-bank lenders close the gap where a person takes several consumer loans in one week.
- **Failed / backfired**: in April 2020 the central bank announced it would remove about 100,000 individuals and 8,000 companies from I-Score
  "blacklists" (Enterprise). Whatever the reason (debt settlement initiative), it shows the bureau worked as a blacklist in public perception.

### 9. Lesson for FINline

Real-time reporting by non-bank lenders is achievable in an African country once the regulator requires it. FINline's live link and daily file
should both carry a "reported within N days" promise.

### Sources (Egypt)

- Daily News Egypt, 25 Jul 2015, I-Score has 10.1 million clients: https://www.dailynewsegypt.com/2015/07/25/i-scores-database-includes-over-10-1-million-clients-managing-director/
- Daily News Egypt, 72 million credit facilities: https://www.dailynewsegypt.com/?p=402088
- Daily News Egypt, 913 institutions benefit: https://www.dailynewsegypt.com/?p=746861
- Ahram Online, real-time credit reporting mandated: https://english.ahram.org.eg/News/576524.aspx
- FRA circular on reporting to I-Score: https://fra.gov.eg/en/?p=18157468
- Enterprise, 8 Apr 2020, CBE to scrub 100k individuals from I-Score blacklists: https://enterpriseam.com/egypt/2020/04/08/central-bank-of-egypt-to-scrub-100k-individuals-8k-companies-scrubbed-from-i-score-blacklists/
- WEF, Oct 2025, AI credit scoring and inclusion (I-Score figures, December 2020): https://weforum.org/stories/2025/10/how-responsibly-deploying-ai-credit-scoring-models-can-progress-financial-inclusion

---

## Morocco (a MOSIP country)

- **Identity**: Morocco's National Population Register (RNP) is built on MOSIP; Morocco was reported as the first country to take part in building
  MOSIP and its first user. The RNP gives each person a unique digital number and is the base of the social registry (RSU) used to target benefits.
  The World Bank financed it (ID4Africa 2025 MOSIP slides; Morocco World News; World Bank project P155198).
- **Credit**: two pillars: private credit bureaus that lenders use, and a central credit registry run by Bank Al-Maghrib for supervision. A second bureau
  was authorised in 2016 to create competition. A new law on credit information bureaus (Law 01-22, promulgated by Dahir 1-24-12) requires bureaus to be
  approved by the central bank governor. Coverage figures not verified.
- **Lesson**: a MOSIP ID was used first for social benefits, not credit. Linking it to credit is a separate legal step that Morocco handled with a new
  bureau law. Ethiopia will need the same: a legal basis for using the Fayda number in credit, not just the technical link.

### Sources (Morocco)

- ID4Africa 2025, MOSIP session slides: https://www.id4africa.com/2025/files/T3-P1-S3-MOSIP-Final.pdf
- North Africa Post, Interior Ministry and IIIT Bangalore MoU on the national register: https://northafricapost.com/?p=25107
- World Bank project P155198 (identification and targeting): https://projects.worldbank.org/en/projects-operations/project-detail/P155198
- Bank Al-Maghrib, Governor's remarks on public credit registry, 2018: https://www.bkam.ma/en/Speeches/2018/Opening-remarks-by-the-governor-of-bank-al-maghrib-at-regional-seminar-on-utilization-of-public-credit-registry-data-for-the-central-bank-s-institutional-functions
- BIS review, 2019 (second credit bureau in 2016): https://www.bis.org/review/r190912j.pdf
- Dahir 1-24-12 promulgating Law 01-22 on credit information bureaus: https://adala.justice.gov.ma/api/uploads/2025/11/19/Dahir n° 1-24-12 portant promulgation de la loi n° 01-22 relative aux Bureaux d’information sur le crédit1-1763563938808.pdf

---

## Mexico and Colombia (open finance by law, slow in practice)

**Mexico.** Article 76 of the 2018 Fintech Law required standard APIs for open, aggregate and transactional data, with the customer's express
authorisation for transactional data. The central bank issued its part in 2020 (Rule 2/2020, for credit reporting companies and clearing houses), but
the banking supervisor (CNBV) was slow with the rest. As of January 2026 the only fully working rules covered open data such as ATM locations
(Chambers Fintech 2026), and CNBV reportedly faced legal action over the delay (FinTech Futures). Eight years after the law, consent-based sharing of
transaction data for lending was still not running.

**Colombia.** Decree 1297 of 25 July 2022 allowed open finance but only "in general" terms, as a voluntary option for supervised entities. Technical
standards followed in 2024-2025 circulars of the Superintendencia Financiera. Decree 0368 of 2026 replaced it and made the model mandatory for all
supervised entities, with more rules expected around October 2026 (ComputerWeekly; Deloitte; Holland & Knight).

**Lesson**: a law that says "share data with consent" achieves little until a regulator sets the exact technical standard and a deadline, and makes the
large holders take part. Voluntary open finance (Colombia 2022) did not move; Brazil, the UK and India moved only with mandates.

### Sources (Mexico, Colombia)

- Holland & Knight, 22 Jul 2020, open banking has arrived in Mexico: https://www.hklaw.com/en/insights/publications/2020/07/open-banking-has-arrived-in-mexico
- White & Case, secondary regulations on standardised APIs: https://www.whitecase.com/insight-alert/secondary-regulations-relating-standardized-application-programming-interfaces-api
- Chambers Fintech 2026, Mexico: https://gpg-pdf.chambers.com/fintech-2026/555/
- FinTech Futures, CNBV legal action over delays: https://www.fintechfutures.com/?p=15284082
- Decree 1297 of 2022 (Función Pública): https://www.funcionpublica.gov.co/eva/gestornormativo/norma_pdf.php?i=190426
- Holland & Knight, 14 Apr 2026, new decree on open finance in Colombia: https://www.hklaw.com/en/insights/publications/2026/04/nuevo-decreto-incorpora-el-sistema-de-finanzas-abiertas-en-colombia
- Deloitte, 16 Apr 2026, legal bulletin: https://www.deloitte.com/latam/es/services/legal/perspectives/co-16abril2026-boletin-legal-corporativo.html
- ComputerWeekly, Colombia accelerates open finance: https://www.computerweekly.com/es/cronica/Colombia-acelera-las-finanzas-abiertas

---

## Other countries, in short

**Uganda: matching without a national ID.** When the Bank of Uganda launched its credit reference bureau in 2008 (run by Compuscan), there was no
national ID. So the bureau issued its own biometric "Financial Card" with a chip holding the borrower's photo and fingerprints; it served as the
identity key across banks. Compuscan said it issued over one million cards. Mobile-money micro loans fell below the Shs 500,000 reporting threshold
of the card system. Once the national ID (Ndaga Muntu) existed, new Financial Card registrations stopped on 1 February 2024, and 74 financial
institutions could check the national ID register (NIRA). But a 2021 human rights report ("Chased Away and Left to Die", CHRGJ and partners) found
that "as many as one third (33%)" of adults had not yet received a national ID card. It documents women turned away from health care and
older people cut off from the senior citizens' grant. Lesson: a credit system can build its own
key when the ID is missing, but tying services to an ID that many lack excludes them.
Sources: BIS, Governor's speech at CRB launch, Dec 2008: https://www.bis.org/review/r081205c.pdf ; Monitor, new system to profile borrowers:
https://monitor.co.ug/uganda/business/technology/new-system-launched-to-profile-borrowers-1870674 ; New Vision, Compuscan:
https://www.newvision.co.ug/new_vision/news/1335849/compuscan-improves-uganda-loan ; dfcu, Financial Card registration ceased 1 Feb 2024:
https://www.dfcugroup.com/credit-reference-bureau-awareness/ ; Monitor, 74 institutions access NIRA:
https://monitor.co.ug/uganda/business/markets/74-financial-institutions-now-access-nira-database-says-bou-4790144 ; CHRGJ, 8 Jun 2021:
https://chrgj.org/2021-06-08-report-finds-uganda-national-digital-id-system-leads-to-mass-exclusion/

**Tanzania: licensing the apps.** On 27 August 2024 the Bank of Tanzania issued a Guidance Note on Digital Lenders under Tier 2 microfinance
providers (Microfinance Act 2018): existing providers needed a no-objection letter within 30 days, and the bank publishes lists of approved and
unapproved platforms. Reports say 69 apps were suspended. A bank official said it has no power over unregistered firms; harassment by unregulated
lenders was still reported in late 2025. Sources: BoT guidance note:
https://www.bot.go.tz/Publications/Acts, Regulations, Circulars, Guidelines/Guidelines/en/2024082813141188.pdf ; BoT list of unapproved platforms:
https://bot.go.tz/BankSupervision/digitalLanding ; The EastAfrican, crackdown:
https://theeastafrican.co.ke/tea/business-tech/tanzania-cracks-down-on-unlicensed-digital-lenders-4831680

**Bangladesh: microfinance outside the register.** Bangladesh Bank's CIB covers banks and non-bank financial institutions, while microfinance,
cooperatives, merchant credit and digital credit stayed largely outside (MicroSave, Dec 2025). A draft guideline set up a Microfinance CIB to curb
overlapping loans and charge fees (Financial Express; date not verified). In 2025 Bangladesh Bank gave letters of intent to five private bureaus,
including bKash Credit and City Credit. MicroSave notes updates lag by weeks or months and formats are not standard. Sources:
https://www.microsave.net/2025/12/08/bangladeshs-bureau-reform-turns-repayment-history-into-portable-assets/ ;
https://thefinancialexpress.com.bd/economy/bangladesh/mf-cib-to-check-micro-loan-applications-charge-fees-1567829640

**Sri Lanka: what happens without microfinance data.** In the North and East, rural women took loans from many microfinance companies. At least
170 debt-burdened rural people, mostly women, died by suicide in 2018 (figure from activist reporting via WSWS; others estimate about 200 by 2021).
A 2019 UN expert report described rates up to 220% with compounding and abusive collection. A 35% interest cap set in 2018 was reversed in 2022.
Activists demanded that microfinance borrowers be removed from the credit bureau (CRIB). Sources are mostly advocacy-leaning; numbers not verified
officially. Sources: https://www.wsws.org/en/articles/2019/03/28/debt-m28.pdf ; https://www.dailymirror.lk/INSIGHT/Debt-driven-suicides-continueunabated-in-Sri-Lanka/277-208493 ;
https://amp.scmp.com/week-asia/people/article/3251582/sri-lanka-climate-change-traps-women-farmers-exploitative-cycle-economic-violence

**Malaysia: consent per disclosure.** The Credit Reporting Agencies Act 2010 (in force 15 January 2014) requires a private agency to get the
person's consent before disclosing a report. Only three agencies (Credit Bureau Malaysia, CTOS, Experian Malaysia) may read the central bank's own
register (CCRIS), and only with prior consent, taken at the loan application or when the person buys a report. Ten agencies renewed registration
for 2026-2027. Penalties up to RM 1 million or three years in jail. Sources: https://www.bnm.gov.my/web/credit-bureau/credit-information ;
https://www.nst.com.my/amp/business/corporate/2024/03/1031799/ccris-access-credit-reporting-agencies-only-bank-negara-approval ;
https://mof.gov.my/portal/en/news/press-citations/10-credit-reporting-agencies-renew-registration-for-2026-2027-mof

**European Union, United States.** Covered in `docs/ABROAD.md` (PSD2 and the stalled FiDA; the US Section 1033 rule now stayed by a court).
Not repeated here.

**Not researched here** (no time to check sources): Saudi Arabia (SIMAH), Estonia (e-ID and X-Road), and the newer EU instant-payment rules.

---

# Across countries

## What the successful ones share

1. **The data side is mandatory, even when the person's side is consent.** Brazil grew 15 times when it switched to opt-out; Australia's positive
   reporting took off only when the four big banks were forced (2018); the UK's open banking exists because the CMA ordered the nine biggest banks;
   India requires every regulated lender to join all four bureaus. Voluntary schemes (Colombia 2022, Australia 2014-2018, Brazil 2011-2019) stalled.
2. **One exact identifier.** Singapore (NRIC), Brazil (CPF), China (resident ID), Nigeria (BVN) and South Africa (ID number) match people
   exactly. Ghana, the Philippines and Uganda lost years without one; Uganda even issued its own biometric card.
3. **Consent asked at the moment the person wants something.** Myinfo (15 million uses a month) fills a form when you apply. In India, non-bank lenders
   made about 60% of AA consents in 2024/25 (Business Standard). Systems that only showed people their data (SGFinDex, 30,000 monthly users) or added friction (Australia CDR, 0.31%) stayed small.
4. **A reason for data holders to answer.** Reciprocity (UK), payment (India, late), sanctions (Ghana sanctioned four rural banks in 2025), or a
   legal duty (Brazil Art. 12). Where holders were unpaid and unforced, fetches failed (India's FIP problem).
5. **Fresh data.** Brazil cut the delay to 7 business days (2026); India moved to reporting every 15 days (2025); Egypt requires non-bank lenders to
   report limits as soon as they are granted.
6. **Rights with clocks and penalties.** India pays the person ₹100 a day after 30 days; Brazil fixes errors in 10 days and cancels in 2 business
   days across all bureaus; Kenya puts "the score must not be the only reason" on every report.
7. **Small lenders brought in on purpose.** Rwanda put all 416 Umurenge SACCOs on one digital system before they could report; Thailand pulled
   cooperatives in; Bangladesh is building a microfinance bureau.

## What the failures share

1. **Lenders outside the system.** Unlicensed apps (Kenya, Nigeria, Indonesia, Philippines, Pakistan, India, Tanzania) and unreported cooperatives or
   microfinance (Thailand, Bangladesh, Sri Lanka, Andhra Pradesh 2010) let people stack loans unseen. This, not the bureaus, caused the worst harm.
2. **Harassment through phone contacts.** Every country with mass app lending saw apps read contact lists and shame borrowers. Regulators reacted
   years later with fines (Nigeria ₦10 million 2021; Kenya KES 2.975 million 2023) and new rules (Nigeria 2025, Pakistan 2023, Tanzania 2024).
3. **A record that works as a blacklist.** Kenya listed people for tiny amounts; Egypt and South Africa "scrubbed" blacklists by decree. Amnesties
   did not hold (South Africa: 48% of 2007 beneficiaries relisted). Floors and pauses opened holes (Kenya: 83% unpaid under KES 1,000).
4. **Big central copies get breached or sold.** South Africa (Experian 2020, 24 million; TransUnion 2022), Brazil (223 million CPFs, 2021), Pakistan
   (NADRA insiders, 2.7 million). Most came through fake clients, stolen client logins or insiders.
5. **Identity requirements exclude people.** Uganda (up to a third of adults without an ID card), India (Jharkhand rations), Nigeria (tens of millions of SIMs barred),
   the Philippines and Ghana (card backlogs), Kenya (two ID projects stopped by courts).
6. **Consent systems nobody uses.** Australia CDR 0.31%; SGFinDex; Brazil opt-in; UK's slow first years; Brazil's Open Finance still used by only 37% of
   people who know it.
7. **Disputes grow faster than staff.** India's bureau complaints rose four times in three years; Ghana's nearly doubled in one year. People rarely
   check their own file (Ghana: 1,324 self-checks in a year against 26 million checks by lenders and other users).
8. **Rules that change under the system.** India's court ruling ended private eKYC overnight (2018); Indonesia dropped its three-app cap within a year;
   Mexico's law waited eight years for its rules.

## Summary table

| Country | System | Year | Consent model | Positive data? | ID-linked? | Scale | Biggest failure |
| --- | --- | --- | --- | --- | --- | --- | --- |
| India | Account Aggregators; 4 bureaus; ULI | 2021 (AA live); 2005 law | AA: opt-in per lender and purpose, revocable, shown by the AA; bureaus: mandatory reporting | Yes | Bureaus: no (PAN, phone); eKYC: Aadhaar | 627.6 million AA consents (Oct 2026) | Data providers unpaid for 5 years; illegal apps; bureau complaints ×4 |
| Singapore | Myinfo; SGFinDex; Credit Bureau Singapore | 2017; 2020; 2002 | Per-use approval in Singpass; SGFinDex about a year | Yes | Yes (NRIC) | Myinfo 15 million a month; SGFinDex 30,000 monthly users (2022) | SGFinDex low use; Singpass logins sold |
| Brazil | Cadastro Positivo; Open Finance; Registrato; Pix | 2011 / 2019; 2021 | Opt-in failed → opt-out (score free, full history needs authorisation) | Yes | Yes (CPF) | 62% of Brazilians in register (2022); 208.8 million OF consents (2026) | A little over 5 million in about 6 years under opt-in; 223 million CPF leak |
| Kenya | 3 CRBs; mobile loans; DCP licensing | 2010 (negative); 2013 (positive) | Mandatory reporting; KES 1,000 floor | Yes since 2013 | Yes (ID number) | 17.7 million Fuliza users; 281 licensed DCPs | Blacklisting for tiny sums; floor gamed (83% unpaid); harassment |
| Nigeria | BVN; 3 bureaus; GSI | 2014; 2017 Act; 2020 | Mandatory reporting; GSI standing mandate | Yes | Yes (BVN) | 67.8 million BVNs; bureau coverage 13.9% (2019) | Low coverage; contact shaming by apps |
| Ghana | 3 bureaus; Ghana Card | 2007 Act | Mandatory reporting and checking | Yes | Ghana Card since 2022 | 26 million checks, 65 million records a month (2025) | No unique ID for years; 1,324 self-checks |
| Rwanda | TransUnion bureau; Umurenge SACCOs | 2010 | Consent at application; refusal noted on report | Yes | National ID | About 38% of adults with history (2026) | Refusal of consent visible to lenders |
| Philippines | Credit Information Corporation; PhilSys (MOSIP) | 2008 law | Mandatory submission | Yes | PhilSys key planned | 30.7 million borrowers (2022); 10 million reports (2024) | 14 years without a common ID; slow onboarding |
| Indonesia | SLIK; P2P lending; FDC | 2018 | Mandatory reporting | Yes | NIK | Rp 105.6 trillion P2P loans (2026) | 11,873 illegal lenders stopped; contact terror |
| China | PBOC CRC; Baihang; Pudao | 2006; 2018 | 2022 rules: inform and seek consent | Yes | Yes (resident ID) | 1.02 billion people (2019) | Platforms kept data; P2P collapse (800 billion yuan unpaid) |
| UK | Open Banking; 3 bureaus | 2018 | Opt-in; 90-day reconfirmation in app | Yes | No | Over 18 million user connections (2026) | Slow start; bureau data differ |
| Australia | Consumer Data Right; CCR | 2020; 2014/2018 | Opt-in with heavy consent screens | Yes | No | 0.31% of bank customers (end of 2023) | Cost far above estimates, almost no use |
| South Africa | Bureaus; NCR | 2007 | Mandatory reporting | Yes | Yes (ID number) | 29.24 million credit-active (2025) | 36% impaired; breaches; amnesties |
| Pakistan | eCIB; NADRA; nano-loan rules | 1992; 2003 online | Mandatory reporting | Yes | Yes (CNIC) | not verified | NADRA insider leak; loan app blackmail |
| Thailand | NCB; NDID | 2002 Act; 2020 | Consent before each disclosure | Yes | Yes | NDID about 2 million a month (2026) | Cooperatives outside the bureau |
| Egypt | I-Score | 2005 / 2008 | Mandatory reporting | Yes | not verified | 18.6 million people (2020) | Seen as a blacklist; scrubbed by decree (2020) |
| Mexico, Colombia | Open finance laws | 2018; 2022 | Opt-in by law | n/a | n/a | Little in practice | Rules years late; voluntary model stalled |

## What FINline should copy

| Copy this | From | How it applies |
| --- | --- | --- |
| Pay the data holder for every answer | India (too late), UK reciprocity | Already the rule ("ask only if you answer", share of the fee). Publish the price so lenders can plan |
| Mandatory participation of every licensed lender, including digital lenders, MFIs and SACCOs | Brazil, Ghana, India, Thailand | FINline cannot force this; the National Bank can. Ask for it in the sandbox application |
| A fixed freshness rule | Brazil (7 business days), India (15 days) | Daily file or live link; state the maximum age of data in each answer |
| Money penalty for slow disputes | India ₹100 a day | FINline has the 5-working-day clock; propose a penalty to the National Bank |
| Cancel once, applied everywhere | Brazil (2 business days, all bureaus) | FINline's lock and consent withdraw already apply to every lender |
| "The score must not be the only reason" printed on every answer | Kenya CBK (2022) | FINline already says the score only advises; print it on the lender screen and refusal notice |
| Light reconfirmation of long consents | UK (2022) | For alert consents, a yes/no on the person's page instead of a new Fayda check |
| Consent screen owned by a neutral party, not the lender | India (AA app), Singapore (Singpass) | FINline's approval happens on the person's own phone menu or page, never on the lender's screen |
| Bring cooperatives in by giving them a ledger | Rwanda (416 SACCOs digitised) | The daily-file connector, plus a hosted ledger option for SACCOs and Equbs that have none |
| Hardship never counted in the score | Australia (2022) | Already built: forbearance periods move due dates |
| Data protection impact assessment before launch | Kenya (courts stopped two ID projects) | Add to "Before any real person's data touches this" |

## What FINline should avoid

| Avoid | Seen in | FINline's position |
| --- | --- | --- |
| Reading phone contacts or messaging anyone but the borrower | Kenya, Nigeria, Indonesia, Philippines, Pakistan | The score already uses no contacts; add a written rule that lenders using FINline must not either |
| A minimum amount below which nothing is reported | Kenya (83% unpaid under KES 1,000) | Do not add one; FINline counts every loan |
| Amnesties by decree | South Africa, Egypt | Use rules: forgetting after five years, forbearance, disputes |
| A single central copy of everyone's loans | South Africa, Brazil breaches | Already avoided by design |
| Marking a refusal of consent | Rwanda 2010 | A declined request should be seen only by the person and the lender that asked, never by other lenders (check the code holds to this) |
| Consent for its own sake, with heavy screens | Australia CDR, SGFinDex | Keep consent tied to one loan application, with a short phone-menu flow |
| Requiring the ID for basic services with no fallback | Uganda, India | FINline only affects credit; keep a counter fallback for failed fingerprints |
| Serving unlicensed lenders | China, Indonesia, Kenya | Only licensed lenders that also answer |

## What FINline does that I did not find elsewhere

Checked against README.md, docs/CONSENT.md and docs/AT_SCALE.md. "Not found" means not found in the countries above, not proof that nobody does it.

1. **Asks the lenders live and keeps no copy, and also scores.** India's AA and Singapore's SGFinDex move data without keeping it, but neither
   scores. Bureaus score but keep a full copy. FINline does both: it fetches at check time under one consent and returns a score with reasons.
2. **Reciprocity enforced in code, with money.** UK reciprocity is an industry agreement; India paid data holders only from November 2026. In FINline
   a lender that does not answer cannot ask, and answering lenders earn part of each fee.
3. **Only lenders that hold the person are asked.** Lenders publish whose records they hold (as fingerprints), so a stranger's Fayda number is never
   sent to a lender that does not already know the person. No country above describes this.
4. **Per-request consent approved on a basic phone (USSD), in Ge'ez script, through the national ID.** India's AA and Singapore's Singpass are built
   for smartphones and the web.
5. **The lender's system cannot deliver the approval code.** Designed against the "read me your code" fraud reported in Ethiopia (`docs/ETHIOPIA.md`); Singapore's police cases show people coached into handing over national ID access in the same way.
6. **Lock with a 24-hour unlock delay, plus a fraud alert,** for a population where national ID logins are sold or tricked out of people.
7. **A signed consent record and a wallet credential (SD-JWT VC) for MOSIP-based wallets,** so a person can carry a verified record offline.
8. **Shared-phone ring detection with agent phones excluded,** for countries where families share phones.

## Five risks the evidence shows for a national system

1. **Stacking and over-indebtedness through lenders who are not in it** (Kenya: 16.6% of borrowers did not repay a loan at all in 2024; Indonesia; Andhra Pradesh; Sri Lanka).
2. **Abusive collection and coerced consent** by lenders, apps or family members (every mass digital-lending market studied).
3. **Breach or insider misuse of ID-linked data,** usually through client logins or staff (South Africa, Brazil, Pakistan, Singapore).
4. **ID failure and exclusion** (Uganda, India, Nigeria, Philippines, Ghana), and ID credentials sold or stolen.
5. **Bad data and dispute overload turning the record into a blacklist** (Kenya, Ghana, India, Egypt, South Africa), made worse when data
   holders have no reason to answer well (India, Nigeria).

---

## How these systems pay for themselves (checked 29 November 2026)

The "Money" parts above mostly say "Prices not verified". This section looks for the real numbers. Every number below
was read on the source named in its row: an annual report or results release, a regulator's page or rule, an official
price page, or a named newspaper. A number found only in a search summary, a vendor blog or a data aggregator is left
out and listed under "Not verified". Short quotes only.

Money conversions are rough: 164.40 birr to the US dollar (Dashen Bank selling rate, 28 Nov 2026, as in
`docs/AT_SCALE.md`) and ₹93.32 to the dollar (rupee close on 19 Nov 2026, PTI via ThePrint). So ₹1 is about 1.76 birr.

### 1. The three big bureaus, and FICO

| Number | Source | Date |
| --- | --- | --- |
| TransUnion 2025: revenue $4,576 million; adjusted EBITDA $1,646 million, a 36.0% margin; net income margin 10% | TransUnion Q4 and full-year 2025 results release | 12 Feb 2026 |
| TransUnion 2025 by customer group: U.S. Financial Services $1,684.6 million (+17.5% organic), Emerging Verticals $1,318.8 million (+8.5%), Consumer Interactive $575.3 million (-3.3%), International $1,011.0 million (+4.7%) | same release, Schedules 1-2 | 12 Feb 2026 |
| TransUnion 2025 by product: Credit Solutions about $2.5 billion (U.S. $1.8 billion, international $0.7 billion), of which "Core Credit" 84%, alternative data 11%, analytics 5%; Fraud Solutions $759 million (+8%); Marketing Solutions $493 million (+7%) | TransUnion 2026 Investor Day presentation, slides 55, 68, 82 | 10 Mar 2026 |
| Equifax 2025: revenue $6,074.5 million; adjusted EBITDA $1,935.3 million, a 31.9% margin; operating margin 18.0% | Equifax Q4 and full-year 2025 results release | 4 Feb 2026 |
| Equifax 2025 by unit: Workforce Solutions (income and job checks from payroll data) $2,582.3 million, adjusted EBITDA margin 51.5%; U.S. Information Solutions (credit files) $2,078.5 million, 35.2%; International $1,413.7 million, 28.5% | same release, segment tables | 4 Feb 2026 |
| Experian year to 31 Mar 2026: revenue $8,445 million; Benchmark EBIT $2,407 million, a 28.6% margin; statutory operating profit $2,045 million | Experian full-year results FY26 | 20 May 2026 |
| Experian FY26 by line: business customers (B2B) $6,168 million, 73%, organic growth 8%, Benchmark EBIT $1,903 million (about 31%); Consumer Services $2,257 million, 27%, organic growth 9%, Benchmark EBIT $668 million (about 30%) | same report, note 7 | 20 May 2026 |
| Experian year to 31 Mar 2025, the last year it split data from software: Data $3,869 million (52%), Decisioning $1,584 million (21%), Consumer Services $2,054 million (27%); organic growth 6%, 6% and 7% | Experian full-year results FY25 | 14 May 2025 |
| FICO year to 30 Sep 2026: Scores revenue $1,652.2 million with segment operating income $1,489.9 million (about 90%); Software $882.7 million with $249.6 million (about 28%). Deals with the three bureaus brought 60% of FICO's revenue; lenders pay the bureau "a fee for each individual score" and the bureau pays FICO | FICO annual report (10-K) | 6 Nov 2026 |

How revenue splits between (a) reports and data to lenders, (b) analytics, fraud and identity, (c) consumers:

- **Experian** (FY25, last split): (a) data 52%, (b) decisioning software and analytics 21%, (c) consumers 27%.
- **TransUnion** (2025, rough, from the Investor Day product figures): (a) credit about 55% of revenue, most of it core credit
  files; (b) fraud about 17% and marketing about 11%; (c) Consumer Interactive about 13% of gross revenue.
- **Equifax** does not split this way. Its biggest and most profitable unit (Workforce Solutions, 43% of revenue, 51.5% margin)
  sells verified income and employment data, not credit files.

Fastest growing in the latest year: TransUnion's U.S. lending customers (+17.5%; the CEO said credit, marketing and fraud each
grew "healthy double-digits" in the fourth quarter); Experian's consumer business in Latin America (+23%); Equifax's U.S.
credit files (+10%). Shrinking: TransUnion's U.S. consumer business (-3.3%) and Equifax's employer services (-2%).

### 2. Emerging-market bureaus and what lenders pay

| Number | Source | Date |
| --- | --- | --- |
| Ethiopia: a microfinance institution pays the National Bank **no fee** for credit information on loans up to 100,000 birr, 1,000 birr for loans over 100,000 and up to 1 million, and 2,000 birr above 1 million. Capital goods finance companies have the same no-fee floor | National Bank Directives MFI/34/2022 (Art. 4.6) and CGFB/13/2022; both in force 5 Oct 2022. MFI/34/2022 repealed the old fee clause in CRB/02/2019 (sub-article 10.1) | 5 Oct 2022 |
| India: TransUnion's India business (CIBIL) earned $264.2 million in 2025, +2.1% organic | TransUnion Q4 2025 release, Schedules 1-2 | 12 Feb 2026 |
| Africa: TransUnion's Africa business earned $74.1 million in 2025, +9.2% organic | same | 12 Feb 2026 |
| Kenya: a bureau may charge fees only "with the written approval of the Central Bank", must ask before any increase, and must publish its fees on its premises and website. The Central Bank may cut approved fees. The first clearance certificate is free. Each bureau pays the Central Bank a licence fee of KES 100,000 a year | Banking (Credit Reference Bureau) Regulations 2020, Legal Notice 55, regs 12, 28(4), 32 | 8 Apr 2020 |
| Kenya: banks and microfinance banks requested 47.3 million credit reports in 2025 (38.6 million in 2024); people asked for their own report 879,195 times | Central Bank of Kenya, Bank Supervision Annual Report 2025, Table 26(b) | Sep 2026 |
| Nigeria: FirstCentral sells a "Consumer Basic Report" to a person for ₦2,500 (its own payment page; no date shown) | firstcentralcreditbureau.com | read 29 Nov 2026 |
| Brazil: Experian Latin America (mostly Serasa) earned $1,297 million in FY26: business customers $974 million (+3% organic), consumers $323 million (+23%); Benchmark EBIT margin 30.8% | Experian full-year results FY26 | 20 May 2026 |
| Brazil: Serasa's Limpa Nome debt-renegotiation service handled US$19.4 billion of consumer debt and "over 30 million credit agreements" in FY26, with "strong demand from major banks" | same | 20 May 2026 |

Not verified: what any African or Indian bureau charges a lender per report. No bureau page, regulator page or reputable
report I could open gives a lender price for CIBIL, Metropol, TransUnion Kenya, Creditinfo, XDS, FirstCentral or
CreditRegistry; lender prices sit in private contracts. Kenya's rule says fees must be published, but the bureau pages that
might show them refused automated reading (403). The National Bank's credit-information fee for banks (as opposed to
microfinance institutions) was not found.

### 3. Consent networks: India's Account Aggregator

| Number | Source | Date |
| --- | --- | --- |
| The standard fee was due 1 November 2026 and was postponed to **1 December 2026**, after "requests for postponement" and the festival season | Business Standard, quoting a Sahamati circular | 26 Oct 2026 |
| For a seven-month bank statement, the lender pays ₹5.88 to ₹6.55 per bank account successfully shared (about 10 to 12 birr). Of this, ₹2.80 (about 5 birr) goes to the bank holding the data and 40 paise to Sahamati; the rest (₹2.68 to ₹3.35) to the AA. So the data holder gets 43% to 48% of the fee | Business Standard (Ajinkya Kawale), "Account aggregator network gets a rate card" | 13 Oct 2026 |
| A 13-month statement costs ₹8.64 to ₹9.60 per account before GST (about 15 to 17 birr); two or three accounts for one applicant cost about ₹23 to ₹34 with GST | Elets BFSI, citing Sahamati's CEO in Moneycontrol | 25 Nov 2026 |
| Banks are paid only if they deliver: a minimum monthly success rate "starting at 80 per cent from December 1" and rising. Participants "cannot directly charge customers". One bill goes from the AA to the lender; the AA passes on the bank's and Sahamati's shares | Business Standard | 13 Oct 2026 |
| Lenders may look at "eight to ten applications to make one loan" (Unified Fintech Forum); small-loan lenders say the fee squeezes ₹10,000 to ₹50,000 loans. Sahamati will review the rate card six months after launch | Elets BFSI | 25 Nov 2026 |
| CAMS, which owns the CAMSfinserv AA: the account aggregator business is "not yet EBITDA positive" | CAMS Q1 FY27 earnings call transcript | 4 Aug 2026 |
| Sahamati "ran itself on donations for the past seven years" | Business Standard | 13 Oct 2026 |
| Sahamati raised ₹50 crore (about US$5.4 million) from banks, fund houses, brokers, fintechs and four AAs | Sahamati press release (headline says 25+ institutions; text says "over 30") | 28 Apr 2026 |
| Sahamati yearly membership fee for regulated entities: ₹5 lakh (category A), ₹1.25 lakh (B), ₹25,000 (C), by type and size | Sahamati, "Benefits & Fees of RE members" | read 29 Nov 2026 |

Not verified: revenue or losses of Finvu (Finfactor/Cookiejar), OneMoney and Anumati. The only figures found came from
data aggregators (Inc42 company pages) or unattributed summaries.

### 4. What a national ID check costs elsewhere (the nearest thing to Fayda's fee)

| Number | Source | Date |
| --- | --- | --- |
| India 2019: ₹20 per e-KYC and ₹0.50 per yes/no check, taxes included; government entities, the Department of Posts and banks running Aadhaar enrolment were exempt | Aadhaar (Pricing of Aadhaar Authentication Services) Regulations 2019, Gazette of India | 6 Mar 2019 |
| India 2023 rule: ₹3 per e-KYC (₹1 for telecom companies) and 50 paise per yes/no check, taxes included; only the central and state governments and UIDAI are exempt; prices are revised every 24 months with consumer prices | Aadhaar (Payment of Fees for Performance of Authentication) Regulations 2023, UIDAI | in force 3 Oct 2023 |
| India now: ₹3.60 per successful e-KYC (about 6.3 birr) and ₹0.60 per failed e-KYC or per yes/no check (about 1 birr), from 1 Nov 2025 | UIDAI Circular 15 of 2025 | 8 Dec 2025 |
| Singapore: private organisations see Singpass and Myinfo prices only after logging in to the developer portal. Myinfo is priced by "the highest-value data scope retrieved"; charges "started from Apr 2022". Myinfo Business is "currently provided free of charge" | Singpass developer documentation; Corppass documentation | read 29 Nov 2026 |
| Philippines: the PhilSys Check website can be used "for free"; it was piloted in 13 banks from 8 Apr 2022 | Philippine News Agency, carried by PTV News | 23 Apr 2022 |
| Kenya (old figure): "Sh5 per search" of the population register for people and private firms; "government agencies will not pay" | Business Daily | 24 May 2016 |
| Ethiopia: Fayda handles 1.5 to 2 million authentications a day, over 78 million in total; over 39 million people registered by March 2026; more than 9 million cards | World Bank, Implementation Status and Results Report, project P179040 | 18 May 2026 |

Not verified: the current Kenya register fee (a 2023 gazette figure appeared only in search summaries); Nigeria's price per NIN check
for licensed verification partners; the actual Singpass and Myinfo amounts; whether PhilSys face-matching (eVerify) is free for
private firms.

### 5. Open banking: who paid to build it, and how data apps charge

| Number | Source | Date |
| --- | --- | --- |
| UK: the CMA's 2017 Order "required the CMA9 to create and pay for" the implementation body (OBIE) | CMA, "Update on Open Banking" | 1 Oct 2021 |
| UK: the CMA expected support for OBIE and its trustee to "not exceed £20 million"; a later report put the cost of funding it "in excess of £150 million" | CMA, Open Banking Lessons Learned Review (Kirstin Baker) | 27 May 2022 |
| UK: Lloyds wrote that OBIE's "net cost ... in cash alone is £148m up to 2020" and that the industry was "reported to have invested £1.5bn" (a bank's claim; no official total found) | Lloyds Banking Group response to a CMA consultation | about 16 Apr 2021 |
| Plaid: no unit prices published. Pay-as-you-go needs no commitment; larger plans say "Talk to our team". It bills a one-time fee per connected account for some products, a monthly fee per connected account for others (such as transactions), a flat fee per request, or a fee per payment | plaid.com/pricing; Plaid billing documentation | read 29 Nov 2026 |
| Tink (Visa): "Contact us" and "Custom pricing". TrueLayer: the pricing page returns "not found" | tink.com/pricing; truelayer.com/pricing | read 29 Nov 2026 |
| Mono (Nigeria, "a Flutterwave company"): Basic plan NGN 50,000 a month, "capped at 100 unique accounts monthly"; a free 30-day trial for 5 accounts; larger plans "Contact sales". Real-time sync N100 per call; company register lookup N60 to N500 per call | mono.co/pricing | read 29 Nov 2026 |
| Stitch (South Africa): publishes payment prices only (for example 2.95% for local cards online; payouts R2); no price for its bank-data service | stitch.money/express/pricing | read 29 Nov 2026 |
| Okra (Nigeria), once a leading African open-banking start-up, "shut down operations" in 2025 after raising about $16.5 million | Nairametrics | 11 Jul 2025 |

Not verified: an official total for what UK banks spent; TrueLayer's and Stitch's data prices; why Okra failed in its own words
beyond the shutdown statement.

### 6. What bureaus sell beyond the report

| Product | Number | Source | Date |
| --- | --- | --- | --- |
| Scores | FICO's Scores segment: $1,652.2 million revenue, about 90% segment operating margin | FICO 10-K | 6 Nov 2026 |
| Owning the score | Equifax expects "significant margin expansion" as mortgage lenders move from FICO scores (bureaus pay FICO a fee for each one, per the FICO 10-K) to "lower-priced" Vantage scores | Equifax Q4 2025 release | 4 Feb 2026 |
| Verified income and employment | Equifax Verification Services $2,179.8 million (+8%); Workforce Solutions margin 51.5%. Data comes from "over 4 million organizations"; Equifax "generally" does not charge employers to add their data; 209 million active records | Equifax Q4 2025 release; Equifax 2025 10-K | 4 Feb 2026; 19 Feb 2026 |
| Fraud and identity | TransUnion Fraud Solutions $759 million in 2025 (+8%), about 17% of its revenue | TransUnion Investor Day | 10 Mar 2026 |
| Marketing, prescreen and account review | Equifax Financial Marketing Services $257.1 million (+6%), which includes "prescreen services" and "account review services"; TransUnion Marketing Solutions $493 million | Equifax release and 10-K; TransUnion Investor Day | Feb 2026; 10 Mar 2026 |
| Decisioning software | Experian Decisioning $1,584 million, 21% of revenue (FY25); FICO Software $882.7 million at about 28% margin | Experian FY25; FICO 10-K | May 2025; Nov 2026 |
| Consumer services | Experian: "over 215 million free members"; revenue is "monthly subscriptions and one-off fees, and referral fees for financial products" | Experian FY26 | 20 May 2026 |
| Account monitoring and alerts | Equifax sells services that "alert lenders to changes in a consumer's credit status during the underwriting period" and portfolio monitoring. No separate revenue figure is published | Equifax 2025 10-K | 19 Feb 2026 |

Where these are restricted:

- **United States, prescreen lists:** a lender can get a list of people who meet its criteria only for a firm offer of credit or
  insurance; people can "opt out for five years" or "permanently" (FTC consumer page, November 2023).
- **United States, trigger leads:** the Homebuyers Privacy Protection Act, signed 5 September 2025 and in force six months
  later, stops bureaus selling "trigger leads" when someone applies for a mortgage, unless the lender has an existing
  relationship such as "an existing mortgage loan or a deposit account", or the person opts in (Senator Reed's office, 5 Sep 2025).
- **Ethiopia:** data obtained from the National Bank's system may not be passed to anyone else (CRB/02/2019, 7.12; see
  `docs/ETHIOPIA.md`).

Not verified: separate revenue for collections analytics and for trigger or monitoring products at any bureau.

### 7. Who paid to build credit and ID infrastructure

| Number | Source | Date |
| --- | --- | --- |
| IFC's Global Credit Bureau Program (now the Global Credit Reporting Program) was set up in 2001. By 2012 it had worked in more than 60 countries and set up or improved credit reporting in 20. Donors included Australia, Canada, DfID, the Netherlands, Norway, Switzerland, Omidyar and Visa; no amounts were given | IFC press release, Dakar (web archive copy) | 3 May 2012 |
| The IFC advisory project "Global Credit Bureau Program" had a total budget of $10,052,283 | IFC project disclosure 538123 | approved 1 Feb 2006 |
| Switzerland (SECO) gives IFC $20 million over six years for its Global Financial Infrastructure Program. The 2016-2021 phase "added 40.8 million individuals and firms to credit bureau coverage" and helped nearly 1.4 million small firms borrow against movable property | IFC press release | 14 Oct 2022 |
| World Bank, Ethiopia Digital ID for Inclusion and Services (Fayda): $350 million from IDA, of which $50 million is a grant; about $85 million paid out by May 2026; closes 7 Jan 2029 | World Bank press release; Implementation Status and Results Report | 13 Dec 2023; 18 May 2026 |
| World Bank, Ethiopia: SME Finance Project $200 million (2016), which funds "a centralized electronic collateral registry"; Financial Sector Capacity Building $15 million (2006), including "improving the credit information center" | World Bank projects data | 17 May 2016; 22 Jun 2006 |
| World Bank and partners, digital ID elsewhere in Africa: Nigeria $430 million (IDA $115 million, AFD $100 million, EIB $215 million, 2020); West Africa (WURI) $122.1 million (2018) and $273 million (2020) | World Bank restructuring paper; projects data | 2018 to 2020 |
| Gates Foundation: MOSIP at IIIT Bangalore $7.27 million (2018), $16 million (2021) and $24 million (2025); EthSwitch real-time payments $8.34 million (2021); FSD Uganda $749,868 for "a national central data hub for credit reference bureaus" (2024); FSD Kenya $1 million on credit risk from alternative data (2024). Ethiopia is listed as a MOSIP deployment (see the Philippines sources) | gatesfoundation.org committed-grants pages | 2018 to 2025 |
| Sahamati: "funding needs are met by membership fees and sponsorships"; no government or donor grant found | sahamati.org.in, About | read 29 Nov 2026 |

Not verified: how much each donor gave IFC's credit reporting program; any Gates grant to Fayda itself or to Sahamati.

### Lessons for FINline's business model

1. **The margin is in what is built on the data, not in the raw record.** FICO's scores earn about 90% operating margin and
   Equifax's verified income data 51.5%, against 29% to 36% for the bureaus as a whole. Equifax expects higher margins when lenders stop
   buying someone else's score. FINline owns its score and its reasons; price the score, not the record.
2. **Money comes from volume, so the fee must be cheap enough to use on every applicant.** Kenya's banks pulled 47.3 million
   reports in 2025. Indian lenders say they look at eight to ten applications for each loan they make. As arithmetic only, not a
   forecast: Kenya's 2025 volume at an average of 10 birr is 473 million birr a year in fees; FINline would keep 60%, about
   284 million birr (about US$1.7 million), before Fayda costs.
3. **FINline's 40% share for data holders is in line with India's new rate card.** In India the bank holding the data gets ₹2.80 of
   a ₹5.88 to ₹6.55 fee, 43% to 48%. India also pays the bank only if at least 80% of its answers succeed each month. FINline should
   add the same condition: no share for a lender that answers late or rarely.
4. **FINline's prices are in the right range, but the National Bank's check is free on small loans.** India's fee is about 10 to
   17 birr per bank account, and small-loan lenders already complain at that level. FINline's 1 and 5 birr tiers are below it. But a
   microfinance institution pays the National Bank nothing for credit information on loans up to 100,000 birr. FINline must sell
   what the national system lacks (digital lenders, SACCOs, Equbs, telebirr records, speed, a score), not the record itself.
5. **The Fayda fee can wipe out the small tiers.** India charges about 1 birr for a yes/no check and about 6 birr for an e-KYC that
   returns personal data. If Fayda's "five to 10 cents" are US cents (8 to 16 birr), one check costs more than FINline's 1 and
   5 birr prices. FINline needs only a yes/no check for consent. Ask FaydaVerse for a yes/no price, and show it on the lender's
   bill at cost.
6. **People can be served free and still bring in money.** Experian earns 27% of its revenue from consumers, through subscriptions,
   one-off fees and referral fees for financial products, on top of 215 million free members. Serasa's debt-renegotiation
   service drew "strong demand from major banks". But TransUnion's consumer revenue fell 3.3% in 2025. A free person's page
   could later carry lender-paid offers, only if the person opts in and the National Bank agrees. It is not a sure income.
7. **Fraud tools are a second product.** TransUnion's fraud business earned $759 million (+8%), about 17% of its revenue. FINline's
   fraud reports, shared-phone ring flags and lock alerts could be a monthly subscription for lenders, separate from the
   per-check fee.
8. **Marketing and monitoring uses are restricted, so keep them out.** The US allows prescreen lists only for firm offers and with an
   opt-out, and has limited mortgage "trigger leads" since March 2026. Ethiopia's directive forbids passing on national bureau data.
   FINline's alerts should stay tied to a consent and a loan the lender already holds; no lists for sale.
9. **The regulator approves the price.** Kenya's bureaus need the Central Bank's written approval for every fee and must publish
   them. India's fee was set by the self-regulatory body, will be reviewed after six months, and customers cannot be charged.
   Expect the National Bank to approve FINline's price list; publish it.
10. **Builders and donors paid for the build; fees pay for running it.** The UK's nine biggest banks paid for open banking (over
   £150 million for the central body alone, against a £20 million estimate). Sahamati ran on donations for about seven years,
   then raised ₹50 crore from banks and other financial firms, and takes 40 paise a fetch from 1 December. Fayda's build is
   backed by a $350 million World Bank project. CAMS says its AA business is not yet EBITDA positive. FINline's fees should be
   set to cover running costs; the build will need lenders or development partners to share the cost.

### Sources (how these systems pay for themselves)

All read on 29 November 2026.

- TransUnion Q4 and full-year 2025 results: https://investors.transunion.com/~/media/Files/T/Transunion-IR-V2/reports-and-presentations/q4-2025-earnings-release.pdf
- TransUnion 2026 Investor Day presentation: https://investors.transunion.com/~/media/Files/T/Transunion-IR-V2/reports-and-presentations/2026-investor-day-presentation.pdf
- Equifax Q4 and full-year 2025 results: https://d1io3yog0oux5.cloudfront.net/_313bc6b50dd73b36d0d5d8a1c5213fe4/equifax/news/2026-02-04_Equifax_Delivers_Fourth_Quarter_2025_Revenue_1391.pdf
- Equifax 2025 annual report (10-K): https://www.sec.gov/Archives/edgar/data/33185/000003318526000010/efx-20251231.htm
- Experian full-year results FY26: https://www.investegate.co.uk/announcement/rns/experian--expn/full-year-financial-report/9576492
- Experian full-year results FY25: https://www.investegate.co.uk/announcement/rns/experian--expn/full-year-financial-report/8877075
- FICO fiscal 2026 annual report (10-K): https://www.sec.gov/Archives/edgar/data/814547/000081454726000042/fico-20260930.htm
- National Bank of Ethiopia, Directive MFI/34/2022: https://nbe.gov.et/wp-content/uploads/2023/04/MFI.pdf ; Directive CGFB/13/2022: https://nbe.gov.et/wp-content/uploads/2023/04/CGF.pdf
- Kenya, Banking (Credit Reference Bureau) Regulations 2020: https://www.centralbank.go.ke/wp-content/uploads/2021/05/Credit-Reference-Bureau-Regulations-2020.pdf
- Central Bank of Kenya, Bank Supervision Annual Report 2025: https://www.centralbank.go.ke/uploads/banking_sector_annual_reports/1241268828_ANNUAL%20REPORT%202025.pdf
- FirstCentral consumer report payment page: https://firstcentralcreditbureau.com/request-for-consumer-basic-report/
- Business Standard, AA rate card, 13 Oct 2026: https://www.business-standard.com/industry/banking/account-aggregator-network-gets-a-rate-card-tech-middlemen-cut-out-126101201021_1.html
- Business Standard, AA pricing postponed, 26 Oct 2026: https://www.business-standard.com/amp/finance/news/account-aggregator-network-s-new-pricing-model-rollout-postponed-by-a-month-126102601261_1.html
- Elets BFSI, Sahamati defends AA fees, 25 Nov 2026: https://bfsi.eletsonline.com/sahamati-account-aggregator-fees/
- CAMS Q1 FY27 earnings call transcript, 4 Aug 2026: https://nsearchives.nseindia.com/corporate/CAMS_07082026155215_Q1_FY_2627_Earnings_Call_Transcript.pdf
- Sahamati, ₹50 crore raise, 28 Apr 2026: https://sahamati.org.in/?p=1273001 ; member fees: https://sahamati.org.in/benefits-fees-of-re-members/ ; About: https://sahamati.org.in/about/
- Rupee rate, 19 Nov 2026 (PTI via ThePrint): https://theprint.in/economy/rupee-rallies-for-4th-session-to-close-9-paise-higher-at-93-32-against-us-dollar/3103570/
- Aadhaar pricing regulations 2019 (Gazette copy on a court site): https://www.thc.nic.in/Central%20Governmental%20Regulations/Aadhaar%20(Pricing%20of%20Aadhaar%20Authentication%20Services)%20Regulations,%202019.pdf
- Aadhaar fee regulations 2023: https://uidai.gov.in/images/The_Aadhaar_payment_of_fees_for_performance_of_Authentication_Regulations_2023.pdf
- UIDAI Circular 15 of 2025: https://uidai.gov.in/images/Circular_15_of_2025_08122025revised_Pricing_wef_Nov_2025.pdf
- Singpass pricing: https://docs.developer.singpass.gov.sg/docs/pricing/pricing ; Myinfo FAQ: https://docs.developer.singpass.gov.sg/docs/products/myinfo/faq ; Myinfo Business: https://docs.corppass.gov.sg/products/myinfo-business/pricing-plan
- PhilSys Check (PNA via PTV News): https://ptvnews.ph/public-private-key-cryptography-now-available-with-philsys/
- Kenya register search fee (Business Daily): https://www.businessdailyafrica.com/bd/economy/interior-cs-sets-terms-for-accessing-details-on-individuals-2116704
- World Bank, Ethiopia digital ID project: https://www.worldbank.org/en/news/press-release/2023/12/13/world-bank-supports-afe-ethiopias-digital-id-project-to-increase-access-to-services-and-economic-opportunities ; status report, 18 May 2026: https://documents1.worldbank.org/curated/en/099051826154014658/pdf/P179040-a6dcbb64-0dbc-48cc-9c1d-eecfc41d1d44.pdf
- World Bank projects data (P148447, P094704, P161329, P169594): https://search.worldbank.org/api/v2/projects?id=P148447 (same pattern for the others) ; Nigeria ID4D restructuring paper: https://documents1.worldbank.org/curated/en/099122224101018160/pdf/P1671831cd8c810f319de214a8cb5ea4b27.pdf
- CMA, Update on Open Banking: https://www.gov.uk/government/news/update-on-open-banking ; CMA Lessons Learned Review: https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/1079166/CMA_OB_Lessons_Learned_Review.pdf ; Lloyds response: https://assets.publishing.service.gov.uk/media/6ad89a3bb63982f71c3bd38a/lloyds_banking_group.pdf
- Plaid: https://plaid.com/pricing/ and https://plaid.com/docs/account/billing/ ; Tink: https://tink.com/pricing/ ; Mono: https://mono.co/pricing ; Stitch: https://stitch.money/express/pricing
- Okra shutdown (Nairametrics): https://nairametrics.com/2025/07/11/inside-the-fall-of-okra-how-africas-most-promising-open-banking-startup-shut-down-at-its-peak/
- IFC press release, 3 May 2012 (archive copy): https://web.archive.org/web/20211128091324/https://pressroom.ifc.org/all/pages/PressDetail.aspx?ID=21719 ; project 538123: https://disclosures.ifc.org/project-detail/AS/538123/global-credit-bureau-program ; IFC and Switzerland, 14 Oct 2022: https://www.ifc.org/en/pressroom/2022/ifc-and-switzerland-expand-partnership-to-support-market-creation-and-financial-inclusion-in-emerging-markets
- Gates Foundation committed grants: https://www.gatesfoundation.org/about/committed-grants/2018/09/inv-007789 , /2021/10/inv032142 , /2025/11/inv-089260 , /2021/12/inv018156 , /2024/07/inv-075801 , /2024/07/inv-072654
- FTC, prescreened offers: https://consumer.ftc.gov/articles/prescreened-credit-insurance-offers
- Senator Reed, trigger leads law signed, 5 Sep 2025: https://www.reed.senate.gov/news/releases/trump-signs-reeds-bill-to-crack-down-on-abusive-mortgage-trigger-leads-and-stop-unwanted-spam
