# Contacting FaydaVerse: three drafts (not sent)

Written 30 November 2026. The owner sends these from their own email. Fill in what is in [brackets].

Order: send **1** (KAMA, a courtesy note) and **2** (the technical report) the same day; send **3** (the partnership note)
after KAMA has had a day to object, or with KAMA in copy. The research found nothing in KAMA's terms forbidding a direct
approach while the FV 03 application is under review, but telling KAMA first avoids any appearance of going around it.

Contacts (from FaydaVerse's and NIDP's own pages, read 30 November 2026):
- KAMA: info@kama.et
- Fayda partner and API support: api_support@id.et (replies "typically 24-48 hours"); form at https://partner.fayda.et/support
- FaydaVerse partnerships: "Partner With Us" form at https://faydaverse.com/en#contact
- NIDP general: info@id.et

---

## 1. To KAMA (courtesy note)

**To:** info@kama.et
**Subject:** FINline (FaydaVerse challenge 03): tested against Fayda's test area; informing FaydaVerse

Dear KAMA team,

Our team applied to FaydaVerse challenge 03 with FINline. Since applying, we have connected FINline to Fayda's public
test area and found a few places where the test area differs from the published guide. We plan to send FaydaVerse's
API support a short technical report on those, and to share FINline's progress with FaydaVerse.

If you would prefer that contact with FaydaVerse go through KAMA while applications are under review, please tell us
and we will wait.

Kind regards,
[Your name]
FINline · [phone] · [email]

---

## 2. To Fayda API support (technical report on the test area)

**To:** api_support@id.et
**Subject:** Test area (esignet.ida.fayda.et): five differences from the VeriFayda 2.0 guide

Dear Fayda API support,

We integrated with the public test area using Test Client 1 (port 3000) and Test FAN 1 from partner.fayda.et/docs, on
30 November 2026, following "VeriFayda 2.0 (eSignet) Relying Party Integration Documentation" version 23. Sign-in, the
code, the token exchange and all ID-token checks work. On the way we found five differences between the test area and
the guide or its own discovery document. We share them in case they help other partners.

1. **The ID token is signed with PS256.** The guide (section 2.5) and the discovery document
   (`id_token_signing_alg_values_supported: ["RS256"]`) both say RS256. A partner that accepts only RS256, as the guide
   tells it to, rejects every sign-in.
2. **The ID token's issuer differs from the discovery document.** The token says
   `"iss": "https://esignet.ida.fayda.et/v1/esignet"`; discovery says `"issuer": "https://esignet.ida.fayda.et"`. The
   guide says to check the token's `iss` against the discovery `issuer`, so a partner that follows it rejects every
   sign-in.
3. **The published private key for Test Client 1 has an inconsistent CRT coefficient (`qi`).** Its n, e, d, p and q are
   correct, and dp and dq are correct, but qi is neither q⁻¹ mod p nor p⁻¹ mod q. Node's jose library accepts it;
   Python's `cryptography` library refuses the key ("Invalid private key"). Python partners will hit this on day one.
4. **The discovery document lists `userinfo_encryption_alg_values_supported: ["RSAXXXXX"]`**, which looks like a
   placeholder. The guide's samples use RSA-OAEP-256.
5. **Languages.** The guide gives `ui_locales` "en or am" and `claims_locales=en am`; the test area's discovery document
   lists only `en` for both.

We have one question still open: after a successful token exchange, our check of the user-information answer fails.
We are logging the reason and will follow up with details. Could you confirm which key signs the user-information
JWT in the test area, and which algorithm?

We are happy to share the exact requests (with no personal data; test people only).

Kind regards,
[Your name]
FINline · [phone] · [email]

---

## 3. To FaydaVerse (partnership note)

**To:** FaydaVerse "Partner With Us" form, https://faydaverse.com/en#contact (or info@id.et)
**Subject:** FINline: repayment records lenders can use with a person's Fayda consent (KAMA challenge 03)

Dear FaydaVerse team,

We built FINline for your KAMA challenge 03, "A verified ID becomes a credit record", and applied in Cohort 1. We want
to show you where it stands and ask what would make it most useful to FaydaVerse.

**What FINline does.** A person approves a check with Fayda, on their own phone or a basic phone. The lender sees their
repayment record from other lenders, a score with plain reasons, and the loans open elsewhere. Records stay with the
lenders, and FINline keeps no Fayda numbers.

**What works today**
- The whole flow, from a lender's request to the person's Fayda consent, the check and the decision. It includes a
  lender console in English and Amharic (Amharic awaiting native-speaker review), a borrower app and a basic-phone menu.
- Sign in with Fayda, built to VeriFayda 2.0 v1.8 and run against your test area. Sign-in, token exchange and ID-token
  checks pass; we sent your API support a note on five differences we found.
- Lenders connect themselves: a connector inside the lender's building, signed notices into its loan system, and one
  integration for platforms that serve several lenders.
- Evidence on real repayment data. The score, unchanged, ranks 30,000 real card holders with an AUC of 0.736, as well
  for women as for men. It scores 0.706 on a Nigerian lender's customers. None of this is Ethiopian lending, which is
  what a pilot would test.
- Security: an independent automated code review, with every high and medium finding fixed. A load test showed about
  100 full checks a second on one server.
- Pilot tooling for the twelve weeks, measuring the five measures in your brief.

**What we need to go further**
1. A test client registered with our own key and redirect address, and confirmation of the user-information signing.
2. Which claim carries the Fayda number for a relying party like FINline (FIN or FAN), and which details a credit-check
   consent may ask for.
3. The price per check, and whether a yes/no check exists.
4. Introductions to the partner lenders your brief mentions. Bank of Abyssinia has already replied to us.
5. Your view on consent: whether a Fayda-verified consent can serve as the written consent the National Bank's credit
   reference directive asks for.

We would value a 30-minute call. Five-minute demonstration:
https://drive.google.com/file/d/14Tzt4j-4c1wZHKUzKtz2Wr5gvfOCBPWG/view?usp=sharing

Kind regards,
[Your name]
FINline · [phone] · [email]
