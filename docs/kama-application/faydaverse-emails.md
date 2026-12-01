# Contacting FaydaVerse: three drafts (not sent)

Written 30 November 2026. The owner sends these from their own email. Fill in what is in [brackets].

Order: send **1** (KAMA, a courtesy note) first. Send **3** (the main email to FaydaVerse) a day later, or the same day
with KAMA in copy. **2** (the full technical report) is optional: send it when FaydaVerse's technical team asks for
details, or to api_support@id.et if you want the findings logged with their support team too. The research found nothing in KAMA's terms forbidding a direct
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
**Subject:** Test area (esignet.ida.fayda.et): six differences from the VeriFayda 2.0 guide

Dear Fayda API support,

We integrated with the public test area using Test Client 1 (port 3000) and Test FAN 1 from partner.fayda.et/docs, on
30 November 2026, following "VeriFayda 2.0 (eSignet) Relying Party Integration Documentation" version 23. Sign-in, the
code, the token exchange and all ID-token checks work. On the way we found six differences between the test area and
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

6. **The user-information answer is signed with a key that is not published.** Its header names key id
   `A9nhXDtLQ8PxME0NhbayiVMHK3-m-p7GH_GnOcr0sh8` (RS256); the test area's `jwks.json` lists only
   `fbYbnUrLdFbGY9oPOy3w_aKg_6CFyHIfBDl4CUHJg2w`. The guide says to verify the user information with the keys at
   `jwks_uri`, so a partner that follows it cannot accept the answer. Seen with Test Clients 1 and 2. Could you publish
   that key, or tell us where to find it?

We are happy to share the exact requests (with no personal data; test people only).

Kind regards,
[Your name]
FINline · [phone] · [email]

---

## 3. To FaydaVerse (the main email)

**To:** FaydaVerse "Partner With Us" form, https://faydaverse.com/en#contact (or info@id.et)
**Subject:** Solved: a Fayda ID now becomes a credit record any lender can use. FINline is built and tested (KAMA challenge 03)

*Shorter, if the form limits the subject:* FINline: your Fayda credit-record challenge, solved and ready to pilot

Dear FaydaVerse team,

We built FINline for your KAMA challenge 03, "A verified ID becomes a credit record", and applied in Cohort 1.
Development is now complete. What remains is testing with real Fayda and with partner lenders, and the registration
and paperwork needed to get there. We would be grateful for your guidance on both, and we would like to meet.

**What FINline does.** A person approves a check with Fayda, on their own phone or on a basic phone. The lender then sees
their repayment record from other lenders, a score with plain reasons, and the loans they have open elsewhere. Records
stay with the lenders, and FINline keeps no Fayda numbers.

**What is complete**
- The whole flow: a lender's request, the person's Fayda consent, the check and the lender's decision. This includes
  a lender console (English and Amharic), a borrower app and a basic-phone menu.
- Sign in with Fayda, built to VeriFayda 2.0 v1.8 and tested against your public test area: every step passes up to
  the person's details, which we cannot yet verify (see the last point below).
- Lender connections: a small connector inside each lender's building, signed notices into its loan system, and one
  integration for platforms that serve several lenders.
- Evidence on real repayment data. The score, unchanged, ranks 30,000 real card holders with an AUC of 0.736, and works
  as well for women as for men. None of this is Ethiopian lending; that is what a pilot would test.
- Security and capacity: an independent automated code review with every serious finding fixed, and about 100 checks a
  second on one server.
- Tooling for the twelve-week pilot, measuring the five measures in your brief.

**What is left, and where we would value your help**
1. Testing with real Fayda: a test client registered with our own key, and then the steps to production.
2. Registration and paperwork: partner onboarding (the documents, the INSA clearance and the certificates), and what we
   need as a company to apply.
3. The price per check, and which details a credit-check consent may ask for.
4. Introductions to the partner lenders your brief mentions. Bank of Abyssinia has already replied to us.

Try FINline yourself, with made-up people only: https://finline-demo.onrender.com (the first visit can take a minute to wake up).
We can also send you an updated overview of the system (PDF), and here is the five-minute demonstration:
https://drive.google.com/file/d/14Tzt4j-4c1wZHKUzKtz2Wr5gvfOCBPWG/view?usp=sharing

Could we meet for 30 minutes in the coming weeks, in person in Addis Ababa or online?

**A small courtesy: what we found in the test area.** While testing against esignet.ida.fayda.et with Test Clients 1 and 2, we
found a few places where the test area differs from the published guide (VeriFayda 2.0 guide, version 23). We mention
them in case they help other partners:
- ID tokens are signed with PS256, while the guide and the discovery document say RS256.
- The ID token's issuer is `https://esignet.ida.fayda.et/v1/esignet`, while the discovery document says
  `https://esignet.ida.fayda.et`.
- The published private key for Test Client 1 has an inconsistent CRT value (`qi`), which some libraries (Python's
  `cryptography`) refuse.
- The discovery document lists the user-information encryption algorithm as "RSAXXXXX", which looks like a placeholder.
- The guide offers English and Amharic, while the test area lists only English.
- The user-information answer is signed (RS256) with a key whose id, `A9nhXDtLQ8PxME0NhbayiVMHK3-m-p7GH_GnOcr0sh8`, is not in the published key set (`/.well-known/jwks.json` lists only `fbYbnUrLdFbGY9oPOy3w_aKg_6CFyHIfBDl4CUHJg2w`), so a partner cannot verify it as the guide requires. We saw this with Test Clients 1 and 2. This is the one step that stops our sign-in from completing; everything before it passes.

We are happy to share the details with your technical team.

Kind regards,
[Your name]
FINline · [phone] · [email]

---

## Optional: the full technical report

Email 2 above holds the same findings in full, for api_support@id.et. If you send email 3 only, keep email 2 for when
their technical team asks for details.
