# If this ran for all of Ethiopia: what would go wrong

Thought through from first principles, not from the brief. "Built" means in the code and tested.
The scale itself is not the hard part. 130 million people is not the load; the load is checks.
If 30 million people borrow ten times a year, that is 300 million checks a year, about ten a
second on average. The hard problems are the ones below.

## 1. Problems of dependence

| What goes wrong | Why | Answer | Status |
| --- | --- | --- | --- |
| Every check is sent to every lender in the country | With 50 lenders, each check waits for the slowest one | Lenders publish WHOSE records they hold, never what is in them. Only those lenders are asked; a lender with no list is never asked, so it never sees a stranger's Fayda number | Built |
| The service goes down and lending stops nationwide | It becomes a single point of failure | The score only advises. A lender can always decide without it, and a lender that was down is retried | Built; needs two sites in Ethiopia |
| One lender's bad data poisons every other lender's decisions | Errors now travel | A disputed entry is left out until answered. Lenders whose records are often found wrong are flagged | Built |
| Every lender uses the same score, so they all make the same mistake at once | A monoculture of models | Lenders get the facts and reasons, not just a number, so they can weigh them differently. Two models run side by side | Partly built; a real risk that needs the regulator's attention |

## 2. Problems of fairness

| What goes wrong | Why | Answer | Status |
| --- | --- | --- | --- |
| One mistake follows a person for life | A national record never forgets | A closed loan with no activity for five years no longer counts | Built |
| A whole region is marked as bad payers after a drought, conflict or network shutdown | Late payment was not their fault | A declared forbearance period moves due dates to 30 days after it ends | Built. A lender can cover only its own loans; a period for everyone needs the service's staff. Who that should be is a policy question |
| People with no record are locked out for good | The score rewards those already inside | Starter path: a small first loan. The fitted model scores a single payment | Built |
| The score only ever learns from people who were approved | Those refused never get to show they would have repaid | Approve a small random share of people the score would refuse, and learn from them | Built, off by default: "learning approvals" in `pilot.py`, only for lenders that agree in writing, at most 10% |
| A "weak" label becomes a blacklist | Lenders stop looking past the number | Reasons and tips are shown to the person for free; the label is never public | Built; the rest is lender behaviour |
| A husband, employer or landlord makes someone hand over their record | Consent can be forced | Only licensed lenders that also answer may ask. Each request names its purpose | Built for lenders; coercion inside a household cannot be solved by software |

## 3. Problems of cheating

| What goes wrong | Why | Answer | Status |
| --- | --- | --- | --- |
| Build a perfect record on tiny loans, then take a large one and vanish | The score can be farmed | Warns when the amount asked for is five times the largest loan ever repaid | Built; untested on real cases |
| A lender reports good customers as bad so rivals will not take them | Lenders compete | Disputes, and the flag on lenders whose records are often corrected | Built |
| A lender asks constantly but shares little | Free-riding | A lender earns only when its records answer; billing shows who asks and who answers | Built |
| A dishonest lender or agent invents repayment histories | To sell loans or launder identities | Not solved. Needs audits of lenders by the regulator | Not built |
| Staff look up people they are curious about | Insiders | Nothing can be seen without the person's code. Staff who keep trying are listed for review | Built |
| Fraud rings | Many identities on few phones | Device and phone links | Built |
| A mobile-money agent's phone is used by hundreds of honest customers and all get flagged | The ring detector sees one phone, many people | Lenders register branch and agent phones; those are ignored | Built |

## 4. Problems of privacy

| What goes wrong | Why | Answer | Status |
| --- | --- | --- | --- |
| The log of who applied where becomes a map of everyone's money troubles | It records every request | No loan details are logged. Phone and device links are deleted after a year | Partly built. The request log itself still grows without limit and needs a retention rule |
| If the secret key leaks, the stored fingerprints can be turned back into Fayda numbers | A Fayda number is only 12 digits, so every one can be tried | Keep the key in a hardware vault and be able to change it | Built: key versions, and the key can sit in HashiCorp Vault or OpenBao (`FINLINE_VAULT_ADDR`). Switching it on before real data is a launch step |
| A state body asks for the data | The service is valuable to others | It holds no loan records to hand over. What it does hold needs a clear legal rule | Legal, not built |

## 5. Problems of identity

| What goes wrong | Why | Answer | Status |
| --- | --- | --- | --- |
| The phone number on record was given to someone else by the operator | Numbers are recycled | A recently changed SIM triggers a warning; fingerprint at a counter is the fallback | Partly built; needs the operator's data |
| The person has died, or is a child | A national file includes everyone | Not handled. Needs Fayda to say so | Not built |
| A person has no phone | Common in rural areas | Approval at a counter by fingerprint | Fayda's side |

## 6. Problems of volume

| What goes wrong | Why | Answer | Status |
| --- | --- | --- | --- |
| If one borrower in a hundred disputes a record, that is hundreds of thousands of disputes a year | Scale | 5-working-day clock (the National Bank's rule), queue per lender, overdue list | Built; needs an independent body to appeal to |
| A small loan cannot carry the fee | 500 birr loans are common | Price by loan size, from 1 birr | Built; prices are placeholders |
| The single-file database cannot hold it | Billions of log lines | Move to a proper database, split by month | PostgreSQL built (`FINLINE_DB=postgresql://...`): every test passes on it, on GitHub too. Splitting the audit trail by month is not built; old entries can be removed on a schedule |
| Do the models keep up with a billion transactions a day? | Wallets alone move billions | Each wallet keeps a running monthly ledger per person, one step per transaction; models score from it | Measured (`bench --scale`): about a quarter of one core for a billion transactions a day at five times the average peak; under a tenth of a core for 100 million scores a day |
| How many checks a server can do | A national service at peak | Measured (`python -m finline.bench --service`): a whole check, from consent to audit entry, about 1,700 a second on SQLite and 380 a second on PostgreSQL from one server process, on a MacBook with made-up people and lenders in memory. Lenders' network answers and the Fayda check will be slower than this | Measured, 28 November 2026 |
| Sign-in sessions and the retry timer live in one process | Fine for a demo, not for a country | Sessions, Fayda sign-in state and the details Fayda's page released all in the database, and a timer job (`python -m finline.jobs`) | Built (0.18). Only the stand-in Fayda check keeps its codes in one process; the real Fayda keeps its own |
| Several servers behind one address | One server is not enough, or goes down | Several server processes share one database | Measured (`python -m finline.bench --servers N --db embedded`, 29 November 2026, one MacBook, made-up people): 1 process 181 full checks a second, 2 processes 286, 4 processes 451, with the audit trail intact (12,000 entries); 8 processes fell to 114 a second. The cause: every write takes one database-wide lock, so that the audit trail is one unbroken chain and the per-lender limits hold; with 8 processes on 10 cores the waiting dominates. 450 a second is far above Ethiopia's need (India's whole Account Aggregator network averages under 10 new consents a second). If it is ever needed: one chain per slice of people, each with its own lock |
| Servers starting together create the same table at once | Found by the several-servers test | On PostgreSQL every table change takes the same lock | Fixed (0.18) |
| Many requests write the audit trail at the same moment | Two entries could chain onto the same one | Every write takes one lock, and the database's write lock | Built and tested with eight threads and two connections |

## The honest summary

Software can answer most problems of dependence, cheating and volume, and those are built.
It cannot answer who is allowed to declare forbearance, who audits lenders, who hears appeals,
or what the state may demand. At national scale this becomes a public institution in all but
name, and those rules have to come from the National Bank, not from us.
