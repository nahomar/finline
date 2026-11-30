# Week 3: testing with people

The protocol as submitted to KAMA (form P2.3, 29 November 2026). Record every session on the operator page,
"Week 3 study" (`/operator#study`, `POST /v1/admin/study`). Use participant codes such as P07. Never write a name.

## Who

1. **Applicants at a partner branch.** About 30 men and women. Half use basic phones (the phone menu), half the
   app. All four pilot languages: Amharic, Afaan Oromoo, Tigrinya and Somali.
2. **Loan officers at each partner lender.** In the console or in the lender's own loan system.
3. **FaydaVerse staff.** Run a consent check end to end. Handle a staged incident (`/operator#incidents`) and a
   complaint.
4. **Lender managers.** Test the score on their own held-back past loans (console, "Test the score") and set their
   cut-offs (console, "Limit rules").

Testers use test identities in Fayda's test area. No real record is shared before the pilot.

## Tasks

| Who | Task | Recorded as |
| --- | --- | --- |
| Applicant | Approve a request with the Fayda code | `approve_request` |
| Applicant | Read their record | `read_record` |
| Applicant | Dispute an entry | `dispute_entry` |
| Applicant | Lock their record | `lock_record` |
| Officer | Run a check on a test applicant | `run_check` |
| Officer | Read the reasons | `read_reasons` |
| Officer | Decide | `decide` |

Each result is one of: unaided, helped, failed, not tried. We watch without helping. If the person is stuck for
two minutes, we help and record "helped".

## Five short questions, after the tasks

1. Which lender asked to see your record?
2. What will it see, and for how long?
3. How do you say no, or stop it later?
4. Was anything hard or confusing?
5. Would you use it again? Why?

"Could explain what they agreed to" is yes only if the answers to 1 to 3 are right in the person's own words.

## Pass marks (agreed with FaydaVerse)

- At least 8 in 10 applicants finish consent unaided and can explain what they agreed to.
- Every loan officer completes a check without help.
- Every fairness flag from the lender managers' tests is explained or fixed.

The page shows each against the sessions recorded so far.

## What to say before a session

"Thank you for helping us test a new service. You will use test details, not your own. Nothing you do today is
shared with any lender. We are testing the service, not you: if something is hard, that is our fault. You can stop
at any time. We write down what you do and say, with a code, never your name."

A participant signs or marks a short consent form before the session. A lawyer should check the form's wording
(see `docs/sandbox/`: written consent to take part in a test may need a signed form).

## After Week 3

The evidence note for FaydaVerse: what we learned, what we changed, and whether the retest passed. The study page,
the consent funnel (`/operator#live`) and the time to decision (`GET /v1/lender/decision-times`) give the numbers.
