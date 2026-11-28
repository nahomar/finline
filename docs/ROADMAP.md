# Where this goes: lessons from how credit reporting grew in the United States

The American system was not designed in one go. It added one piece at a time over sixty
years, usually after something went wrong. Ethiopia can add the same pieces in the right
order from the start. Dates are from general knowledge and are approximate.

| US step | What it solved | In this product |
| --- | --- | --- |
| Local credit bureaus merge into national ones (1960s to 1970s) | A lender in one city could not see loans made in another | **Built.** Connectors let any lender answer for its own records |
| Fair Credit Reporting Act (1970) | Files were secret and often wrong. People gained the right to see their file and dispute errors | **Built.** A person can see their record, see who looked, and dispute an entry. The lender has 30 days to answer |
| Equal Credit Opportunity Act (1974) | Lenders used sex, race and marital status. The law banned that and required reasons for refusals | **Built.** Repayment facts only, and every score carries its reasons |
| One reporting format for all lenders (Metro, later Metro 2) | Every lender sent data in a different shape | **Built.** One common record format, live or by daily file |
| FICO score (1989) | Each lender judged files by hand, slowly and unevenly | **Built.** Points table v1, then a scorecard fitted on real loans (v2) |
| Champion and challenger models | Changing a score blindly is dangerous | **Built.** The challenger runs silently and is compared before any switch |
| Fraud alerts and credit freezes (2003 onward, free nationwide from 2018) | Identity thieves opened loans in other people's names | **Built.** A person can lock their record from any phone; unlocking waits a day |
| Free scores for consumers (Credit Karma, 2007) | People could not see or improve their own score | **Built.** Free view, with plain tips on how to improve |
| Scores for thin files (VantageScore, 2006) | Millions had too little history to score | **Built.** v2 scores people with a single payment on record |
| Consumer-permissioned data (Plaid 2013; Experian Boost and UltraFICO, 2018 to 2019) | Rent, phone and utility payments were invisible | **Next.** Add airtime, electricity and rent payments, with the same consent |
| Trended data (2017) | A snapshot hides whether someone is improving | **Next.** Use the direction of the last six months, not only totals |
| Cross-border credit history (Nova Credit, 2016) | Migrants arrived with no file | **Later.** A record the diaspora can use abroad, and returnees at home |
| Machine-learning lenders (Upstart, 2012 onward) | Scorecards miss patterns | **Later, with care.** Only if it stays explainable |

## Versions

**0.11, today**
Everything in 0.2 (consent through a Fayda check, phone menu, connectors, two models, reasons,
lock, self-view, disputes, audit trail, pilot measures), plus: a safety review's fixes, a
keyed audit trail, key versions and a vault-held key, the real Fayda client written to Fayda's
published steps, loan statuses, results by score band, refusal notices, human review, fraud
alerts, a consent dashboard, Amharic for the person's view, a fairness check, and lenders that
connect themselves by file or live link. 0.10 closed three weak points: only the person can send their
code, unlocking waits a day, and live lenders are asked only about their own customers. 0.11 added
what banks, microfinance institutions, digital lenders and wallets need: a signed record for the
Fayda wallet, Sign in with Fayda, group loans and guarantors, a cash-flow view, default rates and a
suggested limit, and PostgreSQL. See docs/HANDOFF.md and docs/ABROAD.md.

**0.3, immersion weeks**
Real Fayda connection. Two real lenders connected. Score checked on their past loans.
Consent wording in Amharic, Afaan Oromoo, Tigrinya and Somali, tested with real applicants.

**1.0, end of pilot**
Results against a control group. Hosting in Ethiopia with backups and monitoring.
Registration under the data protection law. Lender agreement and price per check.

**2.0, the following year**
More lenders. Portfolio alerts. Permissioned airtime, electricity and rent payments.
Reporting to the national credit bureau. Trend-based scoring.

**3.0**
A licence or partnership under the private credit bureau framework. A record the
diaspora can carry abroad. The same consent link carrying savings, insurance and investing.

## What the American system got wrong, to avoid here

- **One big database is one big target.** The 2017 Equifax breach exposed about 147 million
  people. This design keeps records with lenders and stores no copy.
- **People did not consent.** Files were built without asking. Here nothing moves without a
  fresh consent.
- **Errors were hard to fix.** Disputes are built in from the first version.
- **Scores were secret for decades.** Here the person sees the score and the reasons for free.

## The machine-learning layer: what large American and European firms do, and where we stand

Described from general knowledge of how these firms say they work, not from inside information.

| Practice | Who is known for it | What it means | In this product |
| --- | --- | --- | --- |
| Score every event in real time | Stripe (Radar), American Express | Each payment or application gets a risk score in a fraction of a second | **Built.** Each check is scored on the spot |
| Learn from the whole network, not one customer | Stripe, American Express | A pattern seen at one merchant protects all the others | **Built in principle.** Signals come from requests across all lenders |
| Rules beside the model | Stripe Radar, card issuers | Simple rules catch known patterns; the model catches the rest | **Built.** Stacking, many new loans, many lenders, wrong codes |
| Unsupervised anomaly detection | Card fraud teams | Flags behaviour that is unusual even when nobody has labelled it fraud | **Tested** on 263,000 real people. Works alone; adds nothing beside the boosted model, so it is kept for research |
| Gradient-boosted models with many features | Affirm, Klarna, Upstart | Hundreds of facts instead of a handful | **Tested.** 28 facts beat 7 by a clear margin. Shipping it needs Ethiopian data |
| Start small, grow the limit with repayment | Klarna, Affirm, Tala | First loan is small; good repayment unlocks more | **Built** as the starter path for people with no record |
| Decide per purchase, not once a year | Affirm, Klarna | Every new request is judged fresh | **Built.** Each check is fresh and needs fresh consent |
| Champion and challenger, and drift alarms | All of them | Never switch models blindly; watch for the model going stale | **Built.** Silent challenger, comparison table, drift measure |
| Explain every decision | Required of US lenders by law | Reasons must be given to the applicant | **Built.** Reasons with every score |
| Device and behaviour signals | Stripe, fraud vendors | Many accounts from one phone suggests a fraud ring | **Built for phones and devices** (`network.py`): shared handsets and numbers, rings, a new SIM, kept only as keyed fingerprints. Thresholds untested on real data; the consent wording needs a lawyer's check. Behaviour signals are not built |
| Graph analysis of connected fraud | American Express, PayPal | Finds rings of linked accounts | **Later.** Needs volume |

The honest lesson from our own tests: on real data, adding the right facts improved accuracy
far more than using a more advanced model. Being "as advanced as possible" is the wrong target.
Having data nobody else has, across lenders and with consent, is the advantage.
