# The consent record (`finline-consent/1`)

Added in version 0.17. Every consent can be fetched as one signed JSON record that says, in fixed fields, who
may see what, for what purpose, how far back, how many times, until when, and how to withdraw. A lender keeps
it with the loan file; an auditor or the National Bank can check it without asking FINline.

It is modelled on two existing formats: India's Account Aggregator consent (the ReBIT consent artefact) and
ISO/IEC TS 27560 (consent record information structure). The mapping below is written from memory of those
documents, not checked against them line by line; check them before claiming conformance.

## Getting and checking it

| Call | Who | What |
|---|---|---|
| `GET /v1/consents/{id}/record` | the lender the consent names | `record`, `signed` (a JWS), `status`, `checks_used`, `check_key_at` |
| `GET /v1/me/consents/{id}/record` | the person | the same |
| `POST /v1/consent-records/verify` `{"signed": ...}` | anyone | `valid`, the `record`, and `status_now` |
| `/.well-known/jwt-vc-issuer` | anyone | FINline's public key (Ed25519), to check the signature offline |

The signature covers the record. The status (pending, active, withdrawn, expired) is not signed into it,
because it changes: a signed record proves what was agreed, never that the consent is still active. Ask
`verify` (or `GET .../record`) for `status_now`.

## Fields

| Field | Meaning | Enforced how |
|---|---|---|
| `type` | `finline-consent/1` | |
| `id` | the consent's id | |
| `consent_manager` | FINline and its address | |
| `data_principal` | the person, as the keyed fingerprint of their Fayda number; never the number | |
| `recipient` | the one lender that may use it | every call checks the lender's key against it |
| `kind` | `application` (one loan decision) or `alerts` (yes/no alerts for a lender that already lends) | an alert consent can never give a score, nor an application consent alerts |
| `purpose` | the purpose shown to the person, a code (`credit_application`, `loan_monitoring_alerts`) and the W3C Data Privacy Vocabulary term | |
| `data.categories` | what the lender may receive | nothing else leaves under this consent |
| `data.history_months` | how far back (6 to 60 months, 36 by default) | loans finished before the window are left out of the check; a debt still owed always counts |
| `data.identity_fields` | details Fayda fills in on the lender's form (name, date of birth, sex, address, phone number) | given once, only those named, only after the person agrees |
| `use.max_checks` | checks allowed in all (1 to 3) | the next check is refused |
| `requested_at`, `valid_until` | when it was asked for, and when it ends (at most 30 days; alerts up to a year) | every check after it is refused |
| `consent_given` | how and when the person agreed (`fayda_one_time_code` or `fayda_sign_in`), or null while it waits | |
| `storage` | what each side keeps | FINline keeps no loan details; Fayda details are deleted as they are handed over |
| `legal_basis`, `rules` | consent; the Personal Data Protection Proclamation No. 1321/2024 and NBE directive CRB/02/2019 | |
| `withdraw` | how to withdraw (phone menu, own page) and what that does | |

## How it lines up with India's consent artefact (from memory)

| India (ReBIT) | FINline |
|---|---|
| `consentStart`, `consentExpiry` | `requested_at`, `valid_until` |
| `Customer.id` | `data_principal.id` (a fingerprint, not the ID number) |
| `DataConsumer` | `recipient` |
| `Purpose` (code, text) | `purpose` (code, text, DPV term) |
| `FIDataRange` (from, to) | `data.history_months` |
| `fiTypes`, `consentTypes` | `data.categories` |
| `fetchType` (ONETIME / PERIODIC), `Frequency` | `kind` and `use` (checks in all; alerts at most once a day) |
| `DataLife` | `storage` |
| signature on the artefact | the JWS in `signed` |

## Fayda details for the lender's form

As Singapore's Myinfo fills a bank's form from Singpass: a lender names the details it wants in the request
(`identity_fields`), the person sees them in the text message and on their page, and agrees. With "Sign in with
Fayda", Fayda's own page asks the person for exactly those details, each one refusable. FINline keeps what it
receives sealed (AES-GCM) for at most a day, hands it to the lender once (`GET /v1/consents/{id}/identity`) and
deletes its copy; withdrawing first deletes it at once. The person's page lists which details went to which
lender. Never the photo, the fingerprints or the Fayda number. In the demo the details are made up
(`synth.DEMO_DETAILS`); the real route is written to eSignet's published claims and is still to be tried in
Fayda's test area.
