# Public data for FINline: finance figures and bilingual text

Checked on 28 November 2026. Research only: nothing was bulk-downloaded or scraped.
Machine-readable list: `ethioshare-ai/tools/lang-data/sources.json` (items with type `finance-*` or `glossary-*`).
The language corpora for Tibeb are in `ethioshare-ai/tools/lang-data/SOURCES.md`.

**Ground rules for this list**

- No data about identifiable people. Loan-level data is listed only if it is anonymised or synthetic, and
  only as a method or format reference.
- Nothing behind a login or sign-up we would have to create. Those sources are marked "excluded".
- **Commercial use OK?** "Yes" means the licence allows it. For Ethiopian official figures it rests on
  Proclamation 410/2004 Art. 5 (section 11): data, numerical tables and official legal texts are not
  protected by Ethiopian copyright. This is our reading, not legal advice. It does not cover foreign
  sources (IMF, FRED, GSMA): their own terms apply.
- **How to get it:** api, direct (a file), scrape (an HTML page), manual (read and type in, or ask first).
- Anything I could not check is marked **unverified**.

## Latest public figures (for MODEL_CARD and the deck)

| Figure | Value | Date | Source |
|---|---|---|---|
| Bank non-performing loans (NPL) | 3.1%, under the NBE's 5% maximum; provisions 80% of NPLs; a few banks above 5% | June 2025 | NBE Financial Stability Report, March 2026, printed page 24 (checked against the report itself, 28 November 2026): https://nbe.gov.et/wp-content/uploads/2026/03/FInancial-Stability-Report_MARCH_2026_.pdf |
| Bank NPL, World Bank series | 5.41% (2020: 3.43%) | 2021 (latest in the series) | https://api.worldbank.org/v2/country/ETH/indicator/FB.AST.NPER.ZS?format=json |
| Microfinance NPL | 3.3%, best in five years (NBE requires under 5%); provisions 77.4%; 59 MFIs; assets ETB 81.7 bn; loans ETB 48.9 bn; deposits ETB 41.8 bn | June 2025 | NBE Financial Stability Report, March 2026, printed pages 25-26 (checked against the report itself) |
| Adults with an account (Findex) | 48.8% (2021 round: 46.5%); mobile-money account 9.5%; borrowed any money 53.7% | 2024 survey (Findex 2025) | https://api.worldbank.org/v2/country/ETH/indicator/account.t.d?source=28&format=json |
| Inflation, year on year | 14.6% (food 14.1%, non-food 15.4%) | October 2026 | ESS via Rio Times (one source): https://www.riotimesonline.com/ethiopia-inflation-october-2026/ ; World Bank annual 2025: 13.2% |
| Exchange rate, USD | buying 161.45, selling 163.07 ETB | 27 November 2026 | NBE API: https://api.nbe.gov.et/api/filter-exchange-rates?date=2026-11-27 |
| Treasury bills | 364-day cut-off yield 6.016%; weighted average across tenors 4.708% | auction 1015, 28 October 2026 | https://nbe.gov.et/treasury-bills/ |
| telebirr | 60.6 M customers; ETB 4.19 trillion moved; ETB 19.51 bn collateral-free loans to 5.65 M customers | FY 2025/26 | The Reporter, 1 Aug 2026: https://www.thereporterethiopia.com/52133/ |
| M-PESA Ethiopia | 5.2 M M-PESA customers (+119%) | year to 31 March 2026 | Safaricom Ethiopia: https://www.safaricom.et/whats-new/latest/news-and-blogs/safaricom-surpasses-15-million-subscribers-as-it-marks-five-years |

Note the gap: telebirr counts registrations (60.6 M), while Findex finds only 9.5% of adults with a
mobile-money account. Say which one we mean whenever we quote reach.

## 1. National Bank of Ethiopia (nbe.gov.et)

robots.txt (fetched 28 Nov 2026) blocks only `/wp-admin/`. There is no terms page; the footer says
"Copyright © 2025 NBE". `api.nbe.gov.et` has an empty `Disallow:` (everything allowed).

| Name | Where | What it has | Format | Size | Licence or terms | Commercial OK? | How to get | Use for FINline |
|---|---|---|---|---|---|---|---|---|
| Financial Stability Report | https://nbe.gov.et/fsr ; 3rd FSR (Mar 2026, covers Jul 2024–Jun 2025): https://nbe.gov.et/wp-content/uploads/2026/03/FInancial-Stability-Report_MARCH_2026_.pdf | Bank NPL and provisions; an MFI section with asset quality (Fig. 14, p. 26); digital payments | PDF | 12.3 MB | No terms; Art. 5 for figures | Figures yes; prose unclear | direct, then read tables by hand | Main source for bank and MFI NPL rates in `calibration.py` priors and the model card |
| Annual reports | https://nbe.gov.et/publications-statistics/statistics/annual-report/ ; 2024/25: https://nbe.gov.et/wp-content/uploads/2026/07/Annual-Report-2024-2025.pdf | Banking and MFI statistics (number of MFIs, loans, deposits), money and credit; 2016/17–2024/25 | PDF (English) | 39–51 MB each | as above | Figures yes | direct | Yearly tables |
| Quarterly bulletin | https://nbe.gov.et/publications-statistics/quarterly-bulletin/ ; Q4 2024/25: https://nbe.gov.et/wp-content/uploads/2026/05/Fourth_Quarter_Report_2024-25.pdf | Macro, money, banking and MFI tables | PDF | 26.8 MB | as above | Figures yes | direct, then PDF table extraction | Quarterly series |
| Exchange rates | https://nbe.gov.et/exchange/indicatives-rates/ ; JSON used by that page: `https://api.nbe.gov.et/api/filter-exchange-rates?date=YYYY-MM-DD` | Daily indicative buying, selling and weighted-average rates for 19 currencies | JSON | about 5 KB a day | Undocumented API; no terms | Facts yes | api (one call per date, slowly) | Converting amounts; tested with one call |
| Treasury-bill auctions | https://nbe.gov.et/treasury-bills/ | Every auction from No. 957 (7 Aug 2024) to No. 1017 (25 Nov 2026): amounts offered, bids, cut-off and weighted-average yields for 28, 91, 182 and 364 days; every two weeks | HTML tables | about 840 KB | none | Facts yes | scrape one page | Risk-free rate for loan-cost examples |
| Directives | https://nbe.gov.et/mandates/directives/ ; microfinance: https://nbe.gov.et/directives/microfinance-business/ ; credit reference bureau: https://nbe.gov.et/directives/credit-reference-bureau/ | Banking (46), Microfinance (23), Payment System (11), Credit Reference Bureau (3), Movable Collateral Registry (2) | PDF | 0.3–47 MB each | Official texts: Art. 5(b) | Yes | direct | Rules FINline must follow; English terms for the glossary. **Regulatory Sandbox Directive FS/01/2026 (16 Nov 2026)**: https://nbe.gov.et/wp-content/uploads/2026/11/FS-01-2026-Regulatory-Sandbox-Directive.pdf (read it before the sandbox draft in `docs/sandbox/`) |
| Proclamations (Negarit Gazeta copies) | https://nbe.gov.et/proclamations/microfinance-business/ ; Banking Business Proclamation 1360: https://nbe.gov.et/wp-content/uploads/2025/03/Banking-Business-Proclamation-No.-13602025.pdf | Bilingual scans: Amharic left column, English right. 1360 is 119 pages, image only | PDF scan | 12.4 MB | Art. 5(b) | Yes | direct, then OCR | Best official Amharic–English finance text for the glossary |
| Birritu magazine | https://nbe.gov.et/publications-statistics/birritu-magazine/ ; e.g. https://nbe.gov.et/wp-content/uploads/2026/05/BIRRITU_143.pdf | Quarterly; mixes Amharic and English articles | PDF | several MB | © NBE | Prose unclear | direct | Amharic finance wording (read, do not copy prose) |
| CPI pages | https://nbe.gov.et/publications-statistics/statistics/ | NBE republishes the ESS consumer price index | PDF | small | — | Figures yes | manual | Use ESS or World Bank instead |

NBE directives seem to be published **in English only**; the Amharic site lists the same English files
(no Amharic directive found; older ones unverified). Proclamations are bilingual, because the law requires it (section 11).

## 2. Ethiopian Statistics Service (inflation)

| Name | Where | What it has | Format | Size | Licence or terms | Commercial OK? | How to get | Use for FINline |
|---|---|---|---|---|---|---|---|---|
| Monthly CPI | https://www.ess.gov.et (did not answer from here; statsethiopia.gov.et does not resolve) | Official headline, food and non-food inflation | PDF (unverified) | small | unverified; Art. 5 for figures | Figures yes | manual; may only work from inside Ethiopia | Official inflation. robots.txt could not be fetched (**unverified**). Fallback: World Bank annual series |

## 3. World Bank (best licensed source)

Terms: datasets default to CC BY 4.0, which allows "any purpose, including commercial use", with
attribution "The World Bank: Dataset name: Data source" (https://www.worldbank.org/ext/en/legal/terms-conditions/datasets,
https://datacatalog.worldbank.org/public-licenses). `api.worldbank.org` has no robots.txt (404).

| Name | Where | What it has | Format | Size | Licence or terms | Commercial OK? | How to get | Use for FINline |
|---|---|---|---|---|---|---|---|---|
| World Development Indicators API | `https://api.worldbank.org/v2/country/ETH/indicator/{code}?format=json` ; codes: `FP.CPI.TOTL.ZG` inflation, `PA.NUS.FCRF` official exchange rate, `FB.AST.NPER.ZS` bank NPL, `FS.AST.PRVT.GD.ZS` private credit | Annual series. Inflation to 2025 (13.2%); exchange rate to 2024 (average 82.60); NPL ends 2021; private credit ends 2008 | JSON, CSV | KBs | CC BY 4.0 (stated in each indicator's metadata) | Yes, with attribution | api | Clean, licensed macro series for the model card |
| Global Findex 2025, country figures | API source 28 (e.g. `.../indicator/account.t.d?source=28`); files: https://www.worldbank.org/en/publication/globalfindex/download-data | Account ownership, borrowing, saving, mobile money; 2011–2024 survey waves | CSV, XLSX, API | small | CC BY 4.0 | Yes | api or direct | Inclusion baselines; who borrows and from whom |
| Global Findex microdata | 2025: https://microdata.worldbank.org/catalog/7901 ; 2021: catalog/5853 | 1,001 anonymised respondents | DTA, CSV | — | 2025: research-only "direct access", no redistribution; 2021: needs registration | No | excluded (login) | Do not use |
| Global Financial Development Database | https://datacatalog.worldbank.org/search/dataset/0038648 | Bank NPL and depth indicators, to 2021 | CSV, XLSX | small | CC BY 4.0 | Yes | direct | Backup series |
| MIX Market (moved to the World Bank Data Catalog) | https://datacatalog.worldbank.org/search/dataset/0038647/mix-market | MFI financial and social performance 1999–2019 (files last updated Dec 2020); Ethiopia coverage likely but unverified | XLSX | about 27 MB × 2 + 2.7 MB | CC BY 4.0 | Yes | direct | Historic MFI portfolio-at-risk benchmarks (old) |

## 4. IMF

| Name | Where | What it has | Format | Licence or terms | Commercial OK? | How to get | Use for FINline |
|---|---|---|---|---|---|---|---|
| SDMX API: Financial Access Survey, Financial Soundness Indicators, CPI, exchange rates | https://api.imf.org/external/sdmx/2.1/ (dataflows `IMF.STA:FAS`, `FSIBSIS`, `FSICDM`, `CPI`, `ER`; Ethiopia is in FSIBSIS, FAS, CPI and ER) | Bank soundness (NPL, capital), access points, prices | SDMX XML/JSON | IMF terms (https://www.imf.org/en/About/copyright-and-terms): commercial reuse needs permission (copyright@imf.org); no bulk download by automated tools without permission; no use for training large language models | **No**, without permission | manual (read only) | Read for context; cite the World Bank CC BY copies instead |
| Article IV and programme reviews | 2025 Article IV + 3rd review, CR 25/188: https://www.imf.org/en/publications/cr/issues/2025/07/15/the-federal-democratic-republic-of-ethiopia-2025-article-iv-consultation-third-review-under-568611 ; later reviews CR 26/20 and CR 26/174 | NPLs and the state bank's recapitalisation (exact NPL figure not extracted: unverified) | PDF | same | No | manual | Narrative context only |

imf.org and data.imf.org refused scripted requests (403); api.imf.org robots.txt returned an error (**unverified**).

## 5. Securities market

| Name | Where | What it has | Format | Licence or terms | Commercial OK? | How to get | Use for FINline |
|---|---|---|---|---|---|---|---|
| Ethiopian Securities Exchange (ESX) | https://esx.et/equity-market/listed-companies/ ; https://esx.et/fixed-income-market/data/ | 8 listed companies (WGBX, GDAB, AWAB, TELE = Ethio Telecom from 26 May 2026, ABAYB, BOAX, SIDAX, AWIN); a weekly interbank money-market table (volume, trades, weighted rate) from 30 Jun 2025 to 27 Nov 2026. Share prices load by script or in the Neway ESX app; **no download found** | HTML | "© 2026 ESX. All Rights Reserved"; no terms page | Facts yes; otherwise unclear | scrape (robots.txt blocks only `/wp-admin/`) | Interbank rate; market context only |
| Ethiopian Capital Market Authority (ECMA) | https://ecma.gov.et/laws-regulation/ ; licensees: https://ecma.gov.et/licensees/ | Capital Market Proclamation 1248/2021; directives as **separate Amharic and English files**; licensee list | PDF, HTML | "All rights reserved"; laws fall under Art. 5(b) | Laws yes | direct (robots.txt blocks only `/wp-admin/` and search) | Clean Amharic–English pairs for the glossary |

## 6. Microfinance

| Name | Where | What it has | Format | Licence or terms | Commercial OK? | How to get | Use for FINline |
|---|---|---|---|---|---|---|---|
| AEMFI (Association of Ethiopian Microfinance Institutions) | https://aemfi-ethiopia.org/publication/ | 5 papers, latest 2023. **No current performance bulletins found** | PDF | No terms | Unclear | manual (robots.txt blocks only `/wp-admin/` and form uploads) | Low value now |
| NBE FSR and annual report MFI sections | section 1 | MFI count, loans, deposits, NPL | PDF | Art. 5 | Figures yes | direct | The current MFI numbers |
| MIX Market | section 3 | MFI data to 2019 | XLSX | CC BY 4.0 | Yes | direct | Old benchmarks |

## 7. Mobile money (public figures only)

| Name | Where | Figures | Terms | Notes |
|---|---|---|---|---|
| telebirr (Ethio Telecom) | The Reporter, 1 Aug 2026: https://www.thereporterethiopia.com/52133/ ; TechAfrica, 4 Sep 2026: https://techafricanews.com/2026/09/04/ethio-telecom-targets-96-2-million-customers-etb-295-billion-revenue-in-2026-27/ | FY 2025/26: 60.6 M customers (+8.54 M); ETB 4.19 trillion in transactions; ETB 19.51 bn collateral-free loans to 5.65 M customers; ETB 18.75 bn saved by 1.3 M users. FY 2026/27 targets: 67.69 M customers, ETB 35.04 bn micro-credit | Press: cite, do not copy | ethiotelecom.et did not answer (**unverified** at source). Mela loan cap ETB 10,000 for individuals, ETB 100,000 for businesses (secondary report, **unverified**) |
| M-PESA Ethiopia (Safaricom Ethiopia) | https://www.safaricom.et/whats-new/latest/news-and-blogs/safaricom-surpasses-15-million-subscribers-as-it-marks-five-years | 5.2 M M-PESA customers in the year to 31 Mar 2026; "more than 5 million active" (Oct 2026) | Press release | robots.txt allows all |
| GSMA State of the Industry 2026 | https://www.gsma.com/sotir/wp-content/plugins/plugin_gsma_sotir/reports/The-State-of-the-Industry-Report-2026_English.pdf | World totals only (2.3 bn registered accounts, 593 M active in 30 days); no Ethiopia split found | © GSMA: cite only | — |

## 8. Loan-level and credit datasets

We must not use data about identifiable people. Nearly all real loan-level data also sits behind a login.

| Name | Where | What it has | Anonymised? | Licence | Access | Verdict |
|---|---|---|---|---|---|---|
| Zindi Loan Default Prediction (Tanzania, SuperLender) | https://zindi.world/competitions/loan-default-prediction-challenge | Loan-level repaid or not | not stated | CC BY-SA 4.0 under Zindi rules §3.7.1, if the competition is open-data | Sign-in and terms acceptance needed (not tested) | **Excluded** (login). FINline already uses it only as a research reference; do not download or commit it (CLAUDE.md) |
| Kaggle loan datasets | kaggle.com | various | varies | varies | Kaggle account needed | **Excluded** |
| World Bank Enterprise Survey, Ethiopia 2025 | https://microdata.worldbank.org/catalog/8149 | 1,011 firms, finance questions | yes | registration, remote access | login | **Excluded**; the public aggregate indicators are fine |
| Ethiopia Socioeconomic Panel Survey (LSMS), wave 5, 2021/22 | https://microdata.worldbank.org/catalog/6161 | Household credit modules | yes | research only, no redistribution | login | **Excluded** |
| Ethiopia psychometric credit scoring trial (with the MFI Wasasa) | World Bank Data Catalog (Research Data License) | Lender trial | yes | Research Data License | — | **Excluded** (no commercial use) |
| Financial Inclusion Insights | World Bank Microdata Library | Kenya, Tanzania, Uganda; **no Ethiopia** | yes | research licence | login | **Excluded** |
| FinScope Ethiopia | — | none found | — | — | — | **unverified** |
| Harvard Dataverse | search | no Ethiopian repayment data found | — | — | — | nothing useful |
| Zimbabwe synthetic loan-default data | https://zenodo.org/records/20569260 | 38,932 synthetic loans, 22 columns, matched to central-bank totals | synthetic: no real people | CC BY 4.0 | direct, no login | **Usable** as a method and format template for `finline/synth.py`, not as Ethiopian evidence |

## 9. Other sources

| Name | Where | Notes | Commercial OK? |
|---|---|---|---|
| Development Bank of Ethiopia | dbe.com.et (no robots.txt) | NPL 13.4% told to Parliament, period unclear (Addis Fortune, https://addisfortune.news/?p=46972) | Figure only; **unverified** |
| Ethiopian Bankers Association | eba.org.et | Did not answer | **unverified** |
| Ethiopia Commodity Exchange (ECX) | ecx.com.et | Did not answer; daily prices are republished by 2merkato | **unverified** |
| African Development Bank data portal | dataportal.opendataforafrica.org | Refused scripted requests (403); no terms found | **unverified** |
| Trading Economics | https://tradingeconomics.com/terms.aspx | "limited, personal, nontransferable, revocable license"; redistribution needs a paid plan | **No** |
| FRED (St. Louis Fed) | https://fred.stlouisfed.org/legal/ | Terms bar use in developing or training machine learning; commercial use needs consent; API needs a key | **No** |

## 10. Bilingual sources for the glossary

FINline's 25-term glossary (`tools/translate/`) needs official Amharic for each English banking term, and
help for Afaan Oromoo, Tigrinya and Somali. Use these, in this order:

1. **Negarit Gazeta proclamations** (Amharic and English side by side, required by law):
   - Banking Business Proclamation 1360 (NBE copy, scan, needs OCR): https://nbe.gov.et/wp-content/uploads/2025/03/Banking-Business-Proclamation-No.-13602025.pdf
   - Personal Data Protection Proclamation 1321/2024: https://www.metaappz.com/References/ethiopian_laws/federal/pr_1321_2024/en/txt (bilingual PDF on the same site; MetaAppz's own OCR text has no licence, so check it against the Gazette)
   - Movable Property Security Right Proclamation 1147/2019: https://faolex.fao.org/docs/pdf/eth216700.pdf
   - Microfinance 626/2009 as amended by 1164/2019: https://nbe.gov.et/files/microfinance-business-proclamation-amendment-no-1164-2019/
   - National Payment System 718/2011 as amended by 1282/2023: https://nbe.gov.et/files/national-payment-systemamendment-proclamation-no-1282-2023/
   - Capital Market Proclamation 1248/2021: https://ecma.gov.et/download/capital-market-proclamation-no-1248-2021/
   - Copyright Proclamation 410/2004, Amharic and English: https://www.wipo.int/wipolex/en/legislation/details/5306
2. **ECMA directive pairs** (separate Amharic and English files, already text PDFs):
   - Dematerialisation of Securities 1047/2025: English https://ecma.gov.et/download/directive-on-dematerialization-of-publicly-offered-securities-1047-2025-english/ , Amharic https://ecma.gov.et/download/directive-on-demat-of-publicly-offered-securities-amharic/
   - Public Offering and Trading 1030: English https://ecma.gov.et/download/directive-on-public-offering-and-trading-of-securities-1030-2024-english/ , Amharic https://ecma.gov.et/download/directive-on-po-and-trading-securities-1030-2017-amharic/
   - Also pairs for collective investment schemes and crowdfunding drafts.
3. **NBE Amharic site menus** (https://nbe.gov.et/am/): አዋጅ = proclamation, ደንብ = regulation, መመሪያዎች = directives,
   የገንዘብ ፖሊሲዎች = monetary policies, የፋይናንስ ተቋማት = financial institutions, ገበያ እና ተመኖች = market and rates,
   ህትመቶች እና ስታቲስቲክስ = publications and statistics. These are the bank's own word choices.
4. **Laws of Ethiopia snapshot** on Hugging Face, `endomorphosis/ipfs_ethiopia_laws`: 6,479 instruments and 41,889
   articles in Amharic, from justice.gov.et and others. Searchable for how a term is used in law. Has PDF font errors.
5. **Afaan Oromoo, Tigrinya, Somali** (no federal finance law is published in these as standard):
   - Oromia regional laws (*Megeleta Oromiyaa*) on the Federal Justice and Legal Institute site, Afaan Oromoo and
     Amharic side by side, e.g. https://fjli.gov.et/Tedocs/orfile/o216.pdf (no robots.txt; official texts).
   - Some federal laws exist in Afaan Oromoo (e.g. Proclamation 1183/2020), listed on abyssinialaw.com. That site
     disallows bots in its upload folders, so find the official copy instead (**unverified** where it is).
   - Google GATITOS word lists (English→om, ti), CC BY 4.0: `google/smol`, files `gatitos/en_om.jsonl`, `gatitos/en_ti.jsonl`.
   - The AAU legal corpus (Oromia constitution and criminal code, om–en and am–en): no licence, research only;
     ask the authors first (https://github.com/AAUThematic4LT/Parallel-Corpora-for-Ethiopian-Languages).
   - Ethiopian News Agency business stories in om, ti and so with matching English stories (ena.et): robots.txt
     allows it, but the text is not licensed to us. Ask ENA. News of the day is not exempt under Art. 5.
6. **Amharic banking dialogue**: `Lab-et/amharic-corpus` (CC BY 4.0) has synthetic Amharic call-centre transcripts
   about banking and telecom. Useful to see everyday wording next to the legal wording.

Word lists are a starting point. A native speaker still approves every term (see `docs/LANGUAGES.md`).

## 11. Copyright of official texts

**Proclamation No. 410/2004, Copyright and Neighbouring Rights Protection, Article 5** (Federal Negarit
Gazeta No. 55, 19 July 2004; English text on WIPO Lex, https://www.wipo.int/wipolex/en/legislation/details/5306,
PDF https://wipolex-res.wipo.int/edocs/lexdocs/laws/en/et/et001en.pdf, read from a scan):

> "5. Subject Matter not protected — Notwithstanding the Provisions of Articles 2, 3 and 4 of this
> Proclamation the following matters shall not be protected; a) Any idea, procedures, system, method of
> operation, concept, formula, numerical tables and forms of general use, principle, discovery or mere
> date [data], even if expressed, described, explained, illustrated or embodied in a work; and b) Any
> official text of a legislative, administrative or of legal nature, as well as official translations
> thereof."

- The 2014 amendment (Proclamation 872/2014, https://www.wipo.int/wipolex/en/legislation/details/17814)
  does not change Article 5.
- What it means for us: proclamations, regulations and NBE directives, and their official translations, are
  free to copy and use. So are plain figures and tables. Reports' prose, news stories and magazine articles
  are not covered and stay protected.
- Court decisions are not named. Whether "of legal nature" covers judgments is untested (**unverified**).
- **Proclamation 3/1995, Article 2(4)**: "The Federal Negarit Gazeta shall be published in both the Amharic
  and English Languages; in case of discrepancy between the two versions the Amharic shall prevail."
  (https://www.metaappz.com/References/ethiopian_laws/federal/pr_3_1995/en/txt). So every federal law is a
  ready Amharic–English parallel text, and the Amharic is the binding version.
- Robots.txt still applies. Use official sites (nbe.gov.et, justice.gov.et, ecma.gov.et, fjli.gov.et,
  FAOLEX). Do not crawl lawethiopia.com (it blocks AI crawlers) or abyssinialaw.com's upload folders.

## 12. What we can take now without any terms problem

1. World Bank WDI and Findex country figures (API, CC BY 4.0).
2. NBE figures: FSR, annual report, quarterly bulletin tables, T-bill page, exchange-rate API (Art. 5, robots allow).
3. NBE directives, including the Regulatory Sandbox Directive FS/01/2026 (Art. 5(b)).
4. Negarit Gazeta finance proclamations from NBE, ECMA and FAOLEX, and the ECMA Amharic–English directive pairs (Art. 5(b)).
5. MIX Market (CC BY 4.0), old but licensed.
6. Synthetic Zimbabwe loan data (CC BY 4.0), as a format template only.

Not without permission: IMF data and reports (beyond reading), FRED, Trading Economics, GSMA (cite only),
any microdata behind a login, news-site text.
