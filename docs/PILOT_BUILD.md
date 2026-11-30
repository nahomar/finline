# Building the whole 12 weeks now

Owner's decision, 30 November 2026: build everything the four weeks and the twelve-week pilot need, except what
needs Ethiopian data, partners or people. Then make one final video and overview.

The plan it builds is the one submitted to KAMA (`docs/kama-application/answers.md`, forms P2.1 to P2.4) and the
pilot on page 12 of the system overview. Status: **done**, **building**, or **needs Ethiopia** (cannot be built
without Ethiopian data, a partner or people there; the tooling for it is built where possible).

## Week 1: discover and frame

| # | What | Status |
| --- | --- | --- |
| 1 | Pilot workspace: one shared requirements list (technical, workflow, operations, legal), each item confirmed, changed or open, with an owner and a sign-off; the pilot charter printed from it | building |
| 2 | Fayda connection check: a tool that runs the one-time code, sign-in and wallet against Fayda's test area and records response times, errors and limits | building (the run itself needs FaydaVerse's test credentials) |
| 3 | Fayda's fee passed through to the lender on every statement | building |
| 4 | Incident register with the National Bank's 24-hour report clock | building |

## Week 2: the pilot system

| # | What | Status |
| --- | --- | --- |
| 5 | Partner lenders switched on, each by its own link or a connector | done (0.22) |
| 6 | Repeat-borrowing consents and alerts, switched on per decision | done (flags) |
| 7 | Prices, monthly statements, the 80% rule | done (0.22) |
| 8 | Invoices per lender, marked paid; payouts to answering lenders | building |
| 9 | Payment providers (utilities, Equb, SACCOs) connect themselves, answer only | building |
| 10 | Messages to people (new request, answers to disputes and cases, corrections) through the telecom operator, addressed by Fayda number so FINline holds no phone numbers | building (the operator link needs Ethio Telecom or Safaricom) |
| 11 | Hosting pack: containers with PostgreSQL, a second site, backups and a restore drill, the key in a vault, monitoring and alerts, security scans on every change | building |
| 12 | Developer guide and test area | done (0.22) |
| 13 | Fitting the score on lenders' past loans: one command from their files to a checked model, held-back loans, calibration and fairness | building (running it needs Ethiopian loans) |
| 14 | Real Fayda, the phone menu through an operator, approved translations | needs Ethiopia |

## Week 3: test with people

| # | What | Status |
| --- | --- | --- |
| 15 | Consent funnel: where people stop, time per step, by phone menu and app | building |
| 16 | Time from request to decision, per lender and officer | building |
| 17 | Each lender's own cut-offs, shown as "your policy suggests"; advice only | building |
| 18 | Fairness and calibration on a lender's held-back loans, from the console; nothing kept | building |
| 19 | A study kit: tasks, five questions, results per anonymous participant | building |
| 20 | Running the sessions | needs Ethiopia |

## Week 4: plan and pitch

| # | What | Status |
| --- | --- | --- |
| 21 | Sample size from base rates, for the core metric and the guardrail | building |
| 22 | The go/no-go list, signed item by item | building (with 1) |
| 23 | Weekly report to FaydaVerse and lenders | building |

## The twelve-week pilot

| # | What | Status |
| --- | --- | --- |
| 24 | Live operations page: checks, misses, answer rates, overdue disputes, incidents | building |
| 25 | Pilot settings per sprint, set by staff: caps and features per lender | building |
| 26 | Lenders record pilot outcomes (decision, first instalment) in the console | building |
| 27 | The final report: FINline group against control, with confidence intervals and the guardrail test | building |

## People's rights and safety (from docs/licence/)

| # | What | Status |
| --- | --- | --- |
| 28 | Two-factor sign-in and password reset for console staff | building |
| 29 | Erasure on request, with what must be kept and why | building (a lawyer must confirm) |
| 30 | Retention periods told to people | building |
| 31 | Age check before a check | building (real Fayda must release the date of birth) |
| 32 | An overdue dispute escalates to FINline staff | building |
| 33 | Fraud reports lapse | building |
| 34 | Separate keys for the audit chain and sealing, so each can sit in a vault | building |
| 35 | Pilot notice: people in the pilot are told so | building |
