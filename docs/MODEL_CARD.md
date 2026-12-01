# Score models

The service runs two models side by side. Lenders see one (the "shown" model). The other
(the "challenger") scores the same people silently, and the two are compared before any switch.

| | Points table v1 | Fitted scorecard v2 (reference) |
| --- | --- | --- |
| What it is | A hand-written table: start at 50, add or remove points for six facts | Weights learned from real past loans |
| Needs data to start | No | Yes |
| Smallest history it can score | Three payments due | One payment due |
| Default role | Shown to lenders | Challenger |

## Tested on real loans

Data: the public SuperLender dataset, a Nigerian digital lender, 2016 to 2017. For each of
4,368 customers it holds their earlier loans with real due and payment dates, and whether
they repaid their next loan. 78.2% repaid.

"AUC" below is the chance that a randomly chosen person who repaid scores higher than a
randomly chosen person who did not. 0.5 is no better than a coin; 1.0 is perfect.

| Model | People it could score | AUC |
| --- | --- | --- |
| Points table v1 | 2,166 | 0.677 |
| Fitted scorecard v2, measured only on loans it had not seen | 3,780 | 0.706 |
| v2 on people with only one or two payments on record | 1,614 | 0.699 |

Repayment by score group:

| Points table v1 | People | Repaid next loan |
| --- | --- | --- |
| Strong (75+) | 1,590 | 87.1% |
| Fair (55 to 74) | 318 | 74.5% |
| Weak (under 55) | 258 | 56.6% |

| Fitted scorecard v2 | People | Repaid next loan |
| --- | --- | --- |
| Top third | 1,260 | 89.1% |
| Middle third | 1,260 | 82.2% |
| Bottom third | 1,260 | 60.9% |

## What this does and does not show

- It shows the method works on real digital-loan behaviour: repayment history alone separates
  people who repay about 9 times in 10 from people who repay about 6 times in 10.
- It shows the fitted model can score people the points table cannot (1,614 more people).
- It does **not** show how either model performs in Ethiopia. Borrowers, loan sizes and lenders
  differ. The same test must be run on a partner lender's past loans, with names removed.
- All history here comes from one lender. FINline's real job, carrying a record between
  lenders, can only be tested in the pilot.
- An AUC around 0.7 is useful but modest. It supports a lender's decision; it does not replace it.

## What the models may use

Repayment facts only: loans repaid, share of payments on time, delays, how recent the history
is, the largest loan repaid, loans open now. Never gender, ethnicity, religion, age, region,
contacts, messages or location.

## What each band means to a lender

Every check now says how people in its band repaid their next loan when the model was tested,
and where that was measured. A lender can set its own cut-off from it. `GET /v1/models/odds`
gives the whole table.

| Points table v1 band | People | Did not repay, per 100 |
| --- | --- | --- |
| Strong | 1,590 | 13 |
| Fair | 318 | 26 |
| Weak | 258 | 43 |

These are the Nigerian figures above. They are not Ethiopian. Replace them with the pilot
lender's back-test as soon as it exists.

## Fairness

The score uses no gender, ethnicity, religion or region. Other facts can still stand in for them, so
`python -m finline.fairness sample.csv --group <column>` compares, across groups of a consented research
sample: approval share at the cut-off (flagged under 0.8 of the highest group), approval of people who did
repay, repayment within each band, and AUC. It follows the idea of Singapore's Veritas method and the EU AI
Act's bias checks. It has not been run on real data yet: the pilot needs a consented sample with group labels,
kept apart from the service.

## Loan statuses

A lender may say a loan was restructured, settled for less, written off or passed to
collections. Without this, a loan restructured and then paid on its new schedule looks
spotless. Each status is treated as a delay, so the existing points apply and no weights were
changed:

| Status | Counts as at least | Repaid in full? | Still owed? |
| --- | --- | --- | --- |
| restructured | 31 days late | No, even when the new schedule is paid | Until paid |
| settled | 91 days late | No | No |
| written_off | 91 days late | No | Yes |
| in_collection | 91 days late | No | Yes |

This is a judgement, not a result: no research file had statuses. Check it in the pilot. A loan
that ended badly is forgotten after five years without activity, like a repaid one.

## Refitting

    pip install -r requirements-train.txt
    python -m finline.train <folder with the lender's files> my_model.json --name my-model
    FINLINE_CHALLENGER=my_model.json uvicorn finline.api:app

The dataset itself is not included in this project. Only the fitted weights are.

## Real card holders in Taiwan: the score unchanged (30 November 2026)

Data: UCI "Default of Credit Card Clients" (Yeh and Lien 2009, CC BY 4.0): 30,000 card holders, April to September
2005, each month's repayment status, then whether they defaulted the next month (22.1% did). Each person's six months
became one loan with six instalments; FINline's points table scored it as of 30 September 2005, without being fitted
to this data, and without the outcome, sex, age, education or marriage. Script: `tools/evidence/uci_taiwan.py`.

| | Result |
| --- | --- |
| Scored | 26,554 (3,446 had too little history; 19.0% of them defaulted) |
| AUC, FINline's score | 0.736 |
| AUC, "late this month" alone | 0.693 |
| Default rate, "strong" band | 11.3% (17,258 people) |
| Default rate, "weak" band | 43.3% (9,296 people) |
| AUC by sex | women 0.740, men 0.731 |
| AUC by age | under 30: 0.744; 30-49: 0.731; 50 and over: 0.734 |

No one in this data landed in the "fair" band: six months of card statuses rarely produce the mixed histories that band
is for.

## Large study: 263,491 real applicants, 27 million repayment records

Data: the public Home Credit dataset (2018). For 307,511 loan applicants it holds 1.7 million
earlier loans at **other lenders**, as reported to a credit bureau, with 27.3 million monthly
repayment records. 263,491 applicants had such history. 7.7% of them defaulted on the new loan.
This is the closest public match to FINline's job: judging a person from records held elsewhere.

| Model | AUC, on people it had not seen |
| --- | --- |
| Scorecard on the 7 basic facts | 0.601 |
| Gradient-boosted trees on the same 7 facts | 0.610 |
| Gradient-boosted trees on 28 facts (adds recent trend, new loans, debt, overdue amounts) | 0.664 |
| The same, plus the anomaly score | 0.664 |

Default rate from the riskiest tenth to the safest tenth:

| Model | Riskiest tenth | Safest tenth | Ratio |
| --- | --- | --- | --- |
| Scorecard, 7 facts | 12.8% | 4.2% | 3 times |
| Boosted trees, 28 facts | 18.3% | 3.1% | 6 times |

What we learned:

- **More facts matter more than a cleverer model.** Swapping the scorecard for boosted trees on
  the same 7 facts added almost nothing (0.601 to 0.610). Adding trend, new-loan and debt facts
  added a lot (to 0.664). So the common record format should carry outstanding balance and
  credit limit, which it does not yet.
- **Repayment history alone is a modest signal here** (AUC 0.66). Published results on this
  dataset reach about 0.80, but only by adding income, employment and outside scores. FINline
  is one strong input to a lender's decision, not the whole decision.
- The results differ from the Nigerian test (0.71) because the two files differ: that one was
  short digital loans at one lender, this one is all kinds of credit across many lenders.

## Risk signals, tested on the same 263,491 people

| Signal | People flagged | Their default rate | Compared with average (7.7%) |
| --- | --- | --- | --- |
| Three or more loans opened in 90 days | 0.7% | 22.0% | 2.9 times |
| Five or more loans opened in 180 days | 0.5% | 24.2% | 3.1 times |
| Something overdue right now | 1.3% | 15.9% | 2.1 times |
| Anomaly score, most unusual 1% | 1.0% | 20.5% | 2.7 times |
| Anomaly score, most unusual 5% | 5.0% | 13.8% | 1.8 times |
| Newest loan three times the usual size | 6.4% | 7.6% | no difference |

- Opening many loans at once is the clearest warning. Only a service that sees across lenders
  can detect it, which is FINline's main advantage.
- The anomaly detector (an isolation forest that never sees who defaulted) finds risky people
  on its own, but adds nothing once the boosted model already has the same facts.
- A jump in loan size carried no extra risk, so the product does not flag it.

## Default rates and calibration

Every check now carries a default rate with a 95% range (`calibration.py`). Until a lender
calibrates, it is the whole band's rate from the Nigerian test, labelled so. A lender can send its
own past loans as pairs of (score it saw, defaulted or not), at least 200 of them, with no names or
numbers (`POST /v1/lender/calibration`). The scores are cut into ten equal groups and the rates
smoothed so a higher score never shows a higher default rate. That lender's checks then use its own
rates. This is the first place Ethiopian evidence can enter the score's meaning.

For scale: the National Bank reports bad loans (non-performing, 90 days or more overdue) of 3.1% at
banks and 3.3% at microfinance institutions in June 2025 (Financial Stability Report, March 2026,
pages 24-26), against its 5% maximum. These are shares of the loans on the books at one date, not the
share of borrowers who ever default. They are not the same measure as the default rates in the
studies above (7.7% in the Home Credit study, 21.8% in the Nigerian test), and are lower for that reason.

A suggested limit comes with every check too (`limits.py`): the starter amount with no record, then
1, 1.5 or 2 times the largest loan repaid in full for the weak, fair and strong bands, cut to what
the person's income can carry when the lender sends a cash-flow view. A rule a credit officer can
explain, not a fitted model. The lender sets its own numbers.

## Cash-flow score

For people with no loan history: a 0-100 score from a wallet or bank statement (`cashflow_score.py`), always
separate from the repayment score. The facts come from a running monthly ledger per person, so a wallet provider
can keep them up to date in one step per transaction and a statement gives exactly the same answer.

- v1 is a points table: steady income, a salary, money left over, the share of income going to loans, loans
  paid in, low balances, bills paid, and airtime bought most months. Not yet checked on real outcomes.
- v2 is a logistic scorecard fitted on real outcomes by whoever holds them, with the same facts. On made-up
  statements it separates repayers from non-repayers (AUC above 0.65 in the tests), which checks the method only.
- Airtime is there because the World Bank study the FaydaVerse brief cites (Björkegren and Grissen, 2020) found
  that how people use their phones, including top-ups, predicts repayment: a 2.8 times difference in default
  between the best- and worst-scored borrowers.

## Ring model

People who share handsets and numbers form groups (`network.py`). An in-memory index answers a person's group
size and how many in it were reported for fraud in constant time. A logistic model is fitted on lenders' own fraud
reports as labels (group size, others reported in the group, people per handset and number, handsets in 30 days)
and adds a RING_RISK warning above 50%. A warning never changes a score. Tested on made-up rings only.

## Speed


- Building the facts for 263,491 people from 27.3 million records took 60 seconds on one small machine.
- Scoring runs at about 37,000 to 62,000 people a second on one processor core (made-up people,
  in memory). At that rate 130 million people is under an hour on one core.
- `python -m finline.bench --scale` (28 November 2026, one MacBook core, 50,000 made-up people and 2.1 million
  transactions): 260,000 transactions a second into running ledgers, 61,000 cash-flow scores a second,
  62,000 repayment scores a second, 990,000 ring links and 3.2 million ring lookups a second.
- These figures leave out the slow parts of a live check: the Fayda check and each lender's
  answer over the network. Those, not the scoring, will set the real speed.
