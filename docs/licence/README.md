# Licence readiness pack: FINline as a private credit reference bureau

Draft of 30 November 2026. The start of a pack, not an application.

## What this is

The National Bank of Ethiopia's draft "National Digital Payments Strategy 2026-2030" plans a framework for a
private credit bureau. Action 14 reads: "Develop a clear framework for enabling a private-sector-led credit
reference bureau to support digital and traditional lending across all financial service providers." The strategy
says the framework "will establish the rules for participation and data contribution", "define secure data access
protocols", and guarantee "the right for individuals to access and dispute their credit reports". Its target is
"1 licensed private credit reference bureau operational under the framework", with at least three consumer
protections: "right of access, right to dispute/correct, and protection of consumer data/consent". The timeline is
6 months; the coordinator is the National Bank's Credit Reference and Movable Collateral Registry Directorate.

This pack gathers what FINline would need to apply when that framework exists. It starts with the four documents
below.

## Where things stand

- **No framework has been published.** On 30 November 2026 the National Bank's directives page, category "Credit
  Reference Bureau", listed three items, all posted 25 April 2023: "Establishment and Operation of Credit Reference
  Bureau" and two credit report forms. None is about a private bureau. The strategy itself is still marked DRAFT.
- **So we do not know what a licence will require.** This pack is built from three things we could read: the
  strategy's words, the Personal Data Protection Proclamation No. 1321/2024, and FINline's own code.
- **FINline is a prototype on made-up data.** Every person and lender in it is invented. It has never held a real
  person's data. The Fayda connection is tested only against a fake Fayda. No lender has signed up. No company is
  registered. No lawyer has reviewed any of this.

## The documents

| File | What it is | Status |
| --- | --- | --- |
| `DATA_RETENTION.md` | What FINline keeps, for how long, and why, from the code; proposed limits where the code has none | Draft. Facts from the code read on 30 November 2026; every limit not in the code is marked "proposal" |
| `RULEBOOK.md` | The rules a lender agrees to: joining, answering, consent, disputes, fees, switch-off | Draft. Each rule marked Code, README or Proposal. No lender has seen it |
| `GOVERNANCE.md` | A governing council, conflicts of interest, appeals, data protection duties, and a security plan | Proposal only. Nobody has agreed to it |
| `README.md` | This page | Draft |

Related work already in the repository: `docs/sandbox/` (draft application to the National Bank's regulatory
sandbox), `docs/CONSENT.md` (the signed consent record), `docs/AT_SCALE.md` (what goes wrong at national scale),
`docs/ETHIOPIA.md` (the National Bank directives and the strategy, summarised).

## What the strategy and the law ask, and where the pack answers

| Asked for | Source | Where in this pack | Status |
| --- | --- | --- | --- |
| Rules for participation and data contribution | Strategy, Action 14 | `RULEBOOK.md` | Draft |
| Secure data access protocols | Strategy, Action 14 | `RULEBOOK.md` sections 2 to 4; `GOVERNANCE.md` section 8 | Partly built (consent, keys, audit trail); not tested by an outsider |
| Right of access | Strategy target; Proclamation Art. 25 | The person's own credit report (`GET /v1/me/report`, in the app): score, every loan as each lender reports it, who looked, every consent, dispute and complaint, and their rights; free (README rules) | Built. The Proclamation also asks for the storage period and the data's origin (Art. 25(1)(c), (d)): the period is not shown |
| Right to dispute and correct | Strategy target; Proclamation Art. 27 | `RULEBOOK.md` section 7 | Built: disputes (5 working days), and since 30 Nov 2026 every lender that used the entry in the year before is told of a correction (Art. 27(2)) |
| Protection of consumer data and consent | Strategy target; Proclamation Art. 8 | `RULEBOOK.md` section 4; `docs/CONSENT.md` | Built. Since 30 Nov 2026 trimming the audit trail never removes the entries of a consent still in force or of an open dispute; the 30-day floor itself is still open (see below) |
| Registration with the Ethiopian Communications Authority | Proclamation Art. 33 | `GOVERNANCE.md` section 7 | Not done |
| Storage in Ethiopia | Proclamation Art. 22(1) | `DATA_RETENTION.md` section 7 | Hosting not set up |
| Data protection officer, record of processing, impact assessment | Proclamation Art. 40, 46, 47 | `GOVERNANCE.md` section 7 | Not done |
| Breach notice within 72 hours | Proclamation Art. 43, 44 | `GOVERNANCE.md` section 8.6 | No incident process yet |

## What is still missing

Things nobody can do from the code:

1. A registered company, and its articles saying FINline never lends (`GOVERNANCE.md` section 2).
2. A lawyer's review: whether FINline needs this licence or another; who is data controller; whether a Fayda code
   is "written and signed off" consent (CRB/02/2019 Art. 7.1, as `docs/ETHIOPIA.md` states it); retention periods;
   whether phone and device fingerprints are "communications data" under the Proclamation (Art. 2(5)(i)).
3. Registration with the Ethiopian Communications Authority; a data protection officer; an impact assessment.
4. Hosting in Ethiopia at two sites, a managed database with backups, keys in a vault.
5. An independent penetration test and a start on ISO/IEC 27001 (`GOVERNANCE.md` sections 8.4, 8.5).
6. At least one real lender, a signed rulebook, and tests on real Ethiopian loans.
7. People for the council: consumer voices, an independent chair (`GOVERNANCE.md` section 3).
8. Whatever the framework itself will require once published: capital, fit and proper tests, fees, reporting.
   We cannot guess these from any Ethiopian text we have read.
9. Amharic and other languages checked by native speakers (`docs/LANGUAGES.md`).

## Where the code does not match what a bureau would need

Update, 30 November 2026 (version 0.23): numbers 3 (partly: ended consents, disputes, cases and messages are
deleted after FINLINE_KEEP_CLOSED_DAYS), 5, 7, 8, 9 and 10 are now built. See `docs/PILOT_BUILD.md`, items 28 to
34. Still open: the 30-day audit floor (a README rule, the owner decides) and limits for the remaining tables.


Found while writing this pack. Details are in the file named. Fixed in the code on 30 November 2026, the same day: number 4 (the timer job now removes every expired item), number 6 (corrections are passed on), the staff half of number 11 (a switched-off member's console accounts stop at once), number 12 (help text), and part of number 1 (trimming never cuts into a consent still in force or an open dispute). The rest are open.

1. **The audit trail can be cut to 30 days**, but proof of consent, check counts, bills and the person's history
   all read it, and repeat and alert consents last up to 183 and 365 days (`DATA_RETENTION.md` section 6).
2. **Removal from the audit trail is by age only**, so short-lived counters and long-lived evidence must share
   one period (`DATA_RETENTION.md` section 5).
3. **Many tables have no time limit**: consents, disputes, cases, fraud reports, customer lists, staff accounts,
   onboarding records (`DATA_RETENTION.md` section 4).
4. **Several purges exist but are never run**: staff sessions, wallet nonces, Fayda sign-in state; and three
   short-lived session tables and the phone-menu sessions are not purged by the timer job
   (`DATA_RETENTION.md` section 3).
5. **No erasure on request, and no retention periods told to people** (Proclamation Art. 28, 24(1)(i), 25(1)(d);
   `DATA_RETENTION.md` section 7).
6. **A correction is not passed on** to lenders that saw the entry in the year before (Proclamation Art. 27(2);
   `RULEBOOK.md` rule 7.7).
7. **An overdue dispute only shows as overdue.** Nothing escalates it (`RULEBOOK.md` rules 7.5, 7.6).
8. **A fraud report never lapses** (`RULEBOOK.md` rule 8.4).
9. **No age check**, while the Proclamation forbids profiling a person under sixteen (Art. 2(15), 11(4);
   `GOVERNANCE.md` section 7).
10. **Only the fingerprint key can sit in Vault.** The audit-chain key, the sealing keys and, by default, the
    record-signing key come from the service's own secret (`GOVERNANCE.md` section 8.2).
11. **Switching a lender off** leaves its staff console accounts working, and makes its loans vanish from people's
    scores, good ones too (`RULEBOOK.md` rules 11.3, 11.4).
12. **Out-of-date help text**: the onboarding answers still say a lender goes live when its checks pass, with no
    meeting, and that every consent ends within 30 days (`onboarding.py: ANSWERS`; `RULEBOOK.md` section 1).

## A correction for `docs/ETHIOPIA.md`

`docs/ETHIOPIA.md` says sources disagree on whether data must be stored in Ethiopia, and that the guide it read
says the law "does not require local storage". The Proclamation itself says: "Every data controller or data
processor shall ensure the storage, on a server or data center located in Ethiopia, of personal data collected or
obtained locally" (Art. 22(1)). It also says cross-border transfer of sensitive personal data needs the
Authority's prior approval (Art. 22(3)). `docs/ETHIOPIA.md` was corrected on 30 November 2026.

## Sources

Each was opened and read on 30 November 2026.

- National Bank of Ethiopia, "National Digital Payments Strategy 2026-2030", marked DRAFT, 133 pages. Action 14 in
  the summary table (printed page 34), its description (printed page 35) and its targets (printed page 93):
  https://nbe.gov.et/wp-content/uploads/2025/12/NATIONAL_DIGITAL_PAYMENT_STRATEGY_2026-2030_Draft_Document.pdf
- National Bank of Ethiopia, directives, category "Credit Reference Bureau":
  https://www.nbe.gov.et/directives/?_sft_directives=credit-reference-bureau (three items, all dated
  25 April 2023), and the full list: https://www.nbe.gov.et/directives
- Personal Data Protection Proclamation No. 1321/2024, Federal Negarit Gazette, 30th Year No. 35, Addis Ababa,
  24 July 2024, English text, from the Ethiopian Communications Authority's site:
  https://www.eca.et/wp-content/uploads/2025/10/personal_data_protection_proclamation_No_1321_2024.pdf
  (listed under "Laws" at https://www.eca.et/resources/). The same page lists no directive under this
  Proclamation; we did not search further, so whether one exists is not verified.
- This repository's code and docs, read on 30 November 2026.
- CRB/02/2019 Art. 7.1: cited as `docs/ETHIOPIA.md` states it.
