# Does FINline's score work? The evidence, on real repayment data

30 November 2026. Three public datasets of real people's loans and repayments. None is Ethiopian: they show that
the score reads real repayment behaviour well, not how it will do in Ethiopia. That is what the pilot measures.

"AUC" is the chance that a person who later defaulted is ranked riskier than one who repaid: 0.5 is a coin toss,
1.0 is perfect. Credit scores in everyday use typically sit around 0.7 to 0.8 (a general benchmark, not from these
studies).

| Data (real people) | People | What FINline saw | AUC | Riskiest group vs safest |
| --- | --- | --- | --- | --- |
| Card holders in Taiwan, 2005 (UCI, CC BY 4.0) | 26,554 scored of 30,000 | 6 months of repayment status; the score unchanged, never fitted to this data | **0.736** | "weak" band defaulted 43.3% vs "strong" 11.3% (3.8 times) |
| A Nigerian digital lender, 2016-17 (SuperLender) | 3,780 | earlier loans with real due and payment dates; fitted scorecard, loans it had not seen | **0.706** | see `MODEL_CARD.md` |
| Home Credit applicants (2018) | 263,491 | 27 million repayment records; boosted trees, people it had not seen | **0.664** | see `MODEL_CARD.md` |

## Fair to everyone it scores

FINline never sees sex, age, ethnicity, religion or marriage. On the Taiwan data it ranks risk about equally well for
every group:

| Group | AUC |
| --- | --- |
| Women | 0.740 |
| Men | 0.731 |
| Under 30 | 0.744 |
| 30 to 49 | 0.731 |
| 50 and over | 0.734 |

## Better than what lenders look at today

A lender that only asks "is this person late this month?" gets an AUC of 0.693 on the same 26,554 people. FINline's
score, from the same six months, gets 0.736.

## Honest limits

- 3,446 Taiwan card holders (11%) had too little history for a score; FINline says so rather than guess. 19% of them
  defaulted, about the same as everyone else: no hidden group is being pushed out.
- None of this is Ethiopian lending. Credit cards in Taiwan, digital loans in Nigeria and Home Credit's applicants
  behave differently from Ethiopian microfinance and bank loans. The pilot's first weeks test the score on partner
  lenders' own past loans (`python -m finline.fit_lenders`), before any lender relies on it.
- The score advises. A lender's own staff decide.

Source: I-Cheng Yeh and Che-hui Lien, "The comparisons of data mining techniques for the predictive accuracy of probability of default of credit card clients"; dataset DOI 10.24432/C55S3H, UCI Machine Learning Repository, CC BY 4.0 (licence and size checked on the dataset page, 1 December 2026).

Run it again: `python tools/evidence/uci_taiwan.py <path to clients.csv>` (the data is not kept in this repository).
