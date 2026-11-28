# FaydaScore: draft answers for the KAMA application

Track 1A, FaydaVerse Digital Solutions Enterprise, Challenge 03: "A verified ID becomes a credit record".
Applications close 7 January 2027. Draft of 28 November 2026. Nothing has been submitted.

Read `README.md` in this folder first. In short:

- The exact wording of S1 to S7 and P1 to P4 is shown only after signing in to the portal. It is not on
  any public page. The headings below are our best match to the published topics and to the Track 1A
  scoring rubric. Once the real prompts are visible, paste them into `README.md` and re-fit each answer.
- The only published limit is 150 to 250 words per Venture Blueprint response ("How it works"). Every
  answer below is held between 150 and 250 words. The count is a plain split on spaces, so numbers, "1."
  and placeholders each count as a word. Check it again in the portal's own counter.
- KAMA's Terms (section 1) treat everything submitted as non-confidential and let the host develop
  similar ideas. So these answers say what the product does, what it has shown and how it protects
  people, never how it is built. Offer a live demonstration instead of technical documents.
- Review is double-blind. Keep names out of the answers. Names go only in the team profile fields.
- Anything in [square brackets] is a fact only the founder can supply. Nothing in brackets was guessed.

---

## Profile fields (application step 03, "Idea or startup profile")

No word limit is published for these. Keep them short.

**Idea title or startup name:** FaydaScore [working name: it uses the National ID Program's "Fayda" brand.
Get the Program's permission before submitting, or use [Alternative product name] everywhere]

**Sector:** [pick from the portal's list: financial services, or digital identity and trust]

**Development stage:** Working prototype, tested. Not yet used with real borrowers.

**Existing users, customers or traction:**

A working prototype with 174 automated tests, covering consent, approval on the person's own phone,
connections to lenders, the score, the borrower's rights and all five pilot measures in the brief.
Two studies on real repayment data, both from outside Ethiopia: public data from a Nigerian digital
lender and a public international dataset. A draft application to the National Bank of Ethiopia's
regulatory sandbox. No users, lenders or revenue yet. A live demonstration is available to the committee.

---

## Venture Blueprint

### S1. The problem and its root cause

Draft heading. Track 1A criterion: Problem Understanding (10%), "clarity on the enterprise challenge root
cause and operational constraints".

Words: 234 of 150 to 250

<!-- answer S1 -->
Only 2.6% of adults borrowed from a bank or other formal lender in 2024, and 38.8% borrowed from family and friends instead (World Bank Global Findex 2025). This is not because people do not repay. 5.65 million people borrowed without collateral on telebirr in 2025/26. But each record stays with the lender that made the loan. The next lender cannot see it, so a good payer looks like a stranger and is asked for collateral they do not have.

The root cause is that there is no safe and trusted way to carry a record from one lender to the next. Four constraints make this hard in Ethiopia:

1. Consent. The data protection law (Proclamation 1321/2024) asks for consent that is specific and provable, and the data must stay in Ethiopia.
2. Phones and language. Most people use basic phones, not smartphones, and many do not read English.
3. Fraud. Callers ask people to read out their one-time code, often "to link your account to Fayda". Police reported 658 victims and over 200 million birr lost (Capital, October 2026).
4. Lenders' interests. A lender will not hand its customers' records to rivals, or to a central database, without a reason.

The same gap hurts lenders. A lender that cannot see loans open elsewhere cannot see someone borrowing from several apps at once. Good borrowers are shut out, and lenders carry risks they cannot see.
<!-- /answer -->

### S2. The solution and its value

Draft heading. Track 1A criterion: Problem–Solution Fit and Value Proposition (25%), "direct alignment
with brief requirements and measurable pilot impact".

Words: 244 of 150 to 250

<!-- answer S2 -->
FaydaScore carries a person's repayment record to the next lender, with their consent, verified through Fayda.

A lender asks to see an applicant's record. The applicant approves on their own phone with a Fayda check. FaydaScore asks the lenders that hold the person's loans, and returns a score with plain reasons, plus any loans open elsewhere. The lender's own staff decide. The score only advises.

What is unusual:

1. No central database of loans. Records stay with the lenders, as the brief's scope asks. They are fetched for one check and not kept: there is no store of everyone's debts to leak.
2. Only the person can approve, on their own phone, including a basic phone, in Amharic. A lender's system cannot send the person's code, so "read me your code" fraud has no way in.
3. A lender can ask only if it also answers, and answering lenders earn part of each fee. That gives lenders a reason to share.
4. A short record still counts. The score can work from a single repayment, and says when it does.

For borrowers: a good record travels with them, free, with the right to see, correct and lock it. For lenders: faster decisions and a view of loans taken elsewhere. For FaydaVerse: every consent runs on a Fayda check.

The Amharic is a draft that native speakers must correct, and the basic-phone menu is not yet connected to a telecom operator. Both are immersion tasks.
<!-- /answer -->

### S3. The twelve-week pilot and the five measures

Draft heading. Track 1A criterion: Problem–Solution Fit and Value Proposition (25%), "measurable pilot
impact". This answer maps the product to every measure in the brief.

Words: 242 of 150 to 250

<!-- answer S3 -->
The prototype already measures all five pilot measures in the brief, shown live on the lender's screen (today on made-up data).

Design: at each partner lender, new applicants are split at random. One group is decided with FaydaScore. The other, the control group, follows the lender's usual process. Same lender, same period, same loans.

1. Applicants with no record who receive a usable score. We count applicants with no credit bureau record who get a usable score from their repayments at other lenders, even from a single repayment. In week 1 we will agree with FaydaVerse exactly what "no record" means.
2. Approval rate, against the control group.
3. On-time repayment of the first instalments. Each lender reports the first instalments of pilot loans. This shows whether more approvals come with good repayment.
4. Time to a lending decision. From the lender's request to its recorded decision, in both groups.
5. Share of consents completed. Consents started against consents approved. We will also split this by phone type and language.

Targets for each measure will be set with FaydaVerse and the lenders before the pilot starts: [targets].

What the pilot will settle: the Fayda connection has been tested only against a fake Fayda; all lender data in the demo is made up; no lender has signed up yet; the score has not been checked on Ethiopian loans; and there has been no legal review. The four immersion weeks deal with each one.
<!-- /answer -->

### S4. What is new, and the evidence

Draft heading. Track 1A criterion: Innovation Novelty (20%), "technical differentiation and advantage
over existing approaches". Describes outcomes, not how it is built.

Words: 243 of 150 to 250

<!-- answer S4 -->
Records usually stay inside one lender or go into one central database. FaydaScore does neither: it asks the lenders each time, with the person's consent, and keeps no copy. Singapore's national data exchange works this way.

What is hard to copy:

1. A working prototype with 174 automated tests. A live demonstration is on offer.
2. Evidence from real repayment data, not yet Ethiopian. On public data from a Nigerian digital lender (4,368 customers), repayment history alone separated people who repaid their next loan about 9 times in 10 from people who repaid about 6 times in 10. On a public international file of 263,491 applicants, with 1.7 million earlier loans at other lenders and 27.3 million monthly repayment records, the riskiest tenth defaulted at 18.3% against 3.1% for the safest. People who opened three or more loans in 90 days defaulted 2.9 times as often as average. Only a service that sees across lenders can catch that.
3. Protections borrowers have in the United States, the European Union and Singapore, built in from day one: a free view of one's record, disputes answered within 30 days, a lock, a fraud alert, reasons for a refusal, a human review of it, and a list of every lender allowed to look.
4. It works with Fayda's sign-in and Fayda's digital wallet, built to the open standards Fayda uses, so far tested only against stand-ins.
5. A draft application to the National Bank's regulatory sandbox.
<!-- /answer -->

### S5. Customers, market and scale

Draft heading. Track 1A criterion: Market Potential, Scalability and Commercial Viability (25%),
"adoption readiness, team capability, and expansion potential".

Words: 243 of 150 to 250

<!-- answer S5 -->
Customers are licensed lenders: banks, microfinance institutions and digital lenders, including those that lend through mobile wallets. They pay. Users are their borrowers, who pay nothing.

The first customers will be FaydaVerse's partner lenders in the pilot: [partner lenders, once agreed]. The best first pair is a lender that holds many small digital loans and a bank or microfinance institution that wants those borrowers.

The need is large. 52.4 million people are registered on Fayda. 5.65 million people borrowed without collateral on telebirr in 2025/26 alone, yet only 2.6% of adults borrowed from a formal lender in 2024. Each of them who asks a new lender for a loan is a possible check.

Adoption: a lender connects itself, by a daily file or a live link, and the prototype checks its answers before it goes live. A daily file works where a lender's systems are old. The same self-service path serves FaydaVerse's own aim of connecting institutions in days.

Scale: if 30 million people borrowed ten times a year, a national service would see about ten checks a second on average. In our speed test on a laptop, with made-up people, one server process completed about 380 full checks a second. Real speed will depend on Fayda and on lenders' answers.

Expansion, in order: more lenders; reporting to the national credit bureau; with consent, airtime, electricity and rent payments for people with no loans; then a record Ethiopians abroad and returnees can use.
<!-- /answer -->

### S6. Business model

Draft heading. Track 1A criterion: Business Model (20%), "clear revenue, pricing, and deployment
sustainability beyond the pilot".

Words: 237 of 150 to 250

<!-- answer S6 -->
The borrower pays nothing to see, share or correct their own record.

The lender that asks pays per check. The price rises with the size of the loan being considered, so a small loan can carry it and a large bank loan pays more. Lenders whose records answer a check earn part of its fee. A monthly platform fee per connected lender covers support and connection checks.

Why lenders pay: a check gives a faster decision on people they could not judge before, and shows loans open elsewhere. On real data, people who opened three or more loans in 90 days defaulted 2.9 times as often as average. Why lenders share: they can ask only if they answer, and answering earns money.

Costs: each consent uses one Fayda check, which FaydaVerse now charges for, plus hosting in Ethiopia, support and compliance. One consent covers at most three checks in 30 days, keeping Fayda costs down.

Prices are not set yet. During the pilot we will [charge nothing / charge a trial price], ask each lender what a check is worth to it, and set prices from that.

Beyond the pilot: a lender agreement and a price per check, then the National Bank's regulatory sandbox, led by a licensed lender with FaydaScore as technology partner. Later, a licence or partnership under the credit bureau framework, as the National Bank decides.

FaydaScore never lends, holds money or takes deposits.
<!-- /answer -->

### S7. The team

Draft heading. Track 1A rubric: "team capability" sits under Market Potential (25%). Only the founders
can write this answer. The skeleton below holds only facts the repository supports. Keep names out
(double-blind): use roles.

Words: 199 of 150 to 250, with placeholders. Recount after filling in.

<!-- answer S7 -->
[Number] founders.

[Team member 1: role on FaydaScore; relevant experience in one or two lines; one thing they have built or run; hours a week on FaydaScore.]

[Team member 2: same.]

[Team member 3: same, or delete.]

What the team has already shown: a working prototype with 174 automated tests; two studies on real public repayment data, with their limits written down; a review of our own build for weak points, with each fix tested; and a draft application to the National Bank's regulatory sandbox. [Say in plain words who did which.]

In-person immersion in Addis Ababa: [Team member 1] and [Team member 2]. Full-time for the twelve-week pilot: [Team member X]. Time: [confirm who gives at least 20 hours a week for the whole programme, and full time during immersion and the pilot].

What we lack, and how we will fill it: lending and credit-risk practice, from the partner lenders' staff and [adviser, by role only]; native speakers to correct the Amharic and write Afaan Oromoo, Tigrinya and Somali; and a lawyer for the data protection and National Bank questions. We will ask KAMA's mentors for introductions.

Why us: [one or two sentences only the founders can write].
<!-- /answer -->

---

## First-four-weeks plan (immersion inside FaydaVerse, Addis Ababa)

The prompts P1 to P4 are not published. Four weeks and four prompts suggest one per week, so the
drafts below are written week by week. If the real prompts ask instead for goals, activities, resources
and deliverables, the same content can be regrouped: each week below already names its goal, its
activities, what it needs from FaydaVerse and its deliverable. No limit is published for P1 to P4; these
are held to the Blueprint's 150 to 250 words.

### P1. Week 1: learn the operation and agree how the pilot is judged

Words: 222 of 150 to 250

<!-- answer P1 -->
Goal: understand FaydaVerse's identity and consent operation from the inside, and agree how the pilot will be judged.

1. Sit with FaydaVerse's partner and consent teams. Learn how a Fayda check works at counters and on phones today, where it fails, and what it costs a lender.
2. Meet the partner lenders FaydaVerse links us to. Learn how each one decides on a loan today, how long it takes, and how it keeps its records.
3. Agree the exact definition of each of the five pilot measures, starting with what "no record" means, and how the control group is drawn.
4. Get access to Fayda's test area, and list what must be confirmed there.
5. Start the legal review: does a score from shared records need National Bank approval, who is responsible for the data under the data protection law, and does approval by code count as written consent? Ask whether the pilot must first enter the National Bank's regulatory sandbox.
6. Ask the National ID Program for permission to use the Fayda name, or agree a new name.

Needs from FaydaVerse: introductions, test-area access, and a counterpart for each question.

Deliverable: a one-page pilot charter agreed with FaydaVerse: the five measures and their definitions, the partner lenders, the data rules (data stays in Ethiopia), and every open question with an owner.
<!-- /answer -->

### P2. Week 2: connect to Fayda's test area and to the lenders

Words: 177 of 150 to 250

<!-- answer P2 -->
Goal: replace each stand-in with the real thing, in test.

1. Connect the prototype to Fayda's test area: the consent check, Fayda sign-in and the digital wallet. So far each has been tested only against a fake Fayda.
2. Connect each partner lender's test records, by daily file or live link, and run the connection check on them. Fix what fails.
3. Set up hosting in Ethiopia for the pilot, with the security steps the prototype already lists for real data.
4. Work with a telecom operator, through FaydaVerse or the lenders, on the basic-phone menu and text messages. Neither is connected yet.
5. Native speakers correct the Amharic and write the consent screens and refusal notices in the other languages the lenders' customers use.

Needs from FaydaVerse: test-area credentials, and help reaching a telecom operator.

Deliverable: one full check in the test area, from a lender's request to its decision, with a test person approving on a basic phone. Anything that does not work by the end of the week is listed with a fix date.
<!-- /answer -->

### P3. Week 3: check the score on Ethiopian loans, and test consent with people

Words: 198 of 150 to 250

<!-- answer P3 -->
Goal: replace evidence from abroad with Ethiopian evidence.

1. Check the score on each partner lender's past loans, with names removed, inside Ethiopia. This is the first test on Ethiopian loans. If the score does not separate good payers from poor ones, we fix it before the pilot, not during it.
2. Let each lender set its own cut-off from its own results. The score stays advice; the lender's staff decide.
3. If a consented sample is available, run the fairness check, to see whether any group is treated worse.
4. Test the consent with real applicants at [partner branch or agent location], on basic phones and smartphones, in each language. Count how many finish and where they stop. Fix the wording.
5. Train lender staff on the screens, refusal notices, disputes and requests for a human review.
6. Continue the legal review and the registration under the data protection law.

Needs from FaydaVerse: a partner lender willing to share past loans with names removed, and a place to meet applicants.

Deliverable: a short evidence note for FaydaVerse: how well the score separates repayers on Ethiopian loans, how many people completed consent in testing, and what we changed.
<!-- /answer -->

### P4. Week 4: ready to start the pilot

Words: 216 of 150 to 250

<!-- answer P4 -->
Goal: start the twelve-week pilot on its first day with no open questions.

1. Fix the pilot plan with FaydaVerse and the lenders: who is eligible, how applicants are split at random between FaydaScore and the control group, how many people in each group [number], the limits on checks and on people per lender, and the target for each of the five measures.
2. Agree reporting: a weekly view of the five measures for FaydaVerse and each lender, and a report of any incident within 24 hours.
3. Agree how complaints, disputes and requests for a human review are answered, by whom, and within how many days.
4. Sign the pilot agreement: data rules (records stay with lenders, data stays in Ethiopia), intellectual property, and the price during the pilot.
5. Rehearse the whole pilot in the test area, including a refusal, a dispute, a lock and a withdrawn consent.
6. Hold a go or no-go review with FaydaVerse against a written list: real Fayda connection working, lenders connected, legal answers in hand, wording corrected.

Needs from FaydaVerse: a decision maker for the go or no-go review.

Deliverable: a signed pilot plan and a go decision. If an item is not ready, we say so and agree a new start date rather than start without it.
<!-- /answer -->

---

## Optional uploads (application step 06, "Supporting information")

Optional: a pitch deck (PDF, up to 12 slides) or a concept brief (PDF, up to 2 pages), demo links, pitch
videos or other evidence. Recommendation: upload no technical material, because the Terms make it
non-confidential. If anything is uploaded, make it a two-page, non-technical brief built from the answers
above. Do not link the code repository or a public demo. Use this line wherever the portal allows free text:

> A live demonstration of the working prototype is available to the committee on request: [contact route
> the portal allows, without names if review is still double-blind].

The 12-slide deck in `docs/deck/` was written before this review of the Terms. Check every slide for
technical detail before uploading any of it.
