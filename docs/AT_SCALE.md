# If this ran for all of Ethiopia: what would go wrong

Thought through from first principles, not from the brief. "Built" means in the code and tested.
The scale itself is not the hard part. 130 million people is not the load; the load is checks.
If 30 million people borrow ten times a year, that is 300 million checks a year, about ten a
second on average. The hard problems are the ones below.

## Working backwards: 130 million people, every lender (November 2026)

Start from the end state and ask what must be true. Numbers marked "assumption" are ours, chosen to be on the
high side; the rest have a source named in the table, in the list below it, or in `docs/ETHIOPIA.md`.

### The numbers at full use

| Quantity | Estimate | How |
| --- | --- | --- |
| People | 130 million | The owner's planning figure |
| Adults | about 70 million | Assumption: a little over half the population is 18 or older |
| People who borrow in a year | 35 million | Assumption: half of adults. In 2025/26, 5.65 million people borrowed on telebirr (FaydaVerse brief) |
| Checks a year | 210 million | Assumption: 6 applications per borrower (mobile loans repeat often) |
| Checks a second | 7 on average (6.7), about 53 at the busiest hour | Assumption: peaks at month end, pay days and holidays reach 8 times the average |
| Server capacity measured | 451 full checks a second (4 processes, one database) | `bench --servers 4`, 29 Nov 2026 (section 6 below). About 8 times the busiest hour |
| Questions to lenders | about 105 to 160 a second at the busiest hour | Assumption: each person has records at 2 or 3 lenders; only those are asked. Assumption: the largest record holder may get about 30 a second |
| Fayda checks | one per consent | If every application needs a new consent: 210 million a year |
| Cost of Fayda checks | Not known: the fee's currency is not reported | A FaydaVerse director put the fee at "five to 10 cents" a check (Capital, 18 Oct 2026), without saying US cents or birr cents. If US cents: 10.5 to 21 million US dollars a year, or 1.7 to 3.5 billion birr at about 164 birr to the dollar (Dashen Bank selling rate, 28 Nov 2026: 164.40; buying 161.18). If birr cents (santim): 10.5 to 21 million birr a year |
| Fayda cost per mobile loan | about 1% to 2% of the loan if US cents; about 0.01% if birr cents | telebirr lent 19.51 billion birr in 2025/26 and 5.65 million people borrowed on it (two different sources), so about 3,450 birr a borrower. Assumption: 4 loans a year, so about 860 birr a loan. One check is 8 to 16 birr in US cents, or 0.05 to 0.10 birr in birr cents |
| Phone-menu approvals | 575,000 a day | One per consent |
| Text messages | about 840 million parts a year | Assumption: 2 messages per consent, each 71 to 134 characters. Ge'ez text holds 70 characters in a single part and 67 a part when split (UCS-2), so each message takes 2 parts |
| Disputes | about 1 million a year | Assumption: 1 in 200 checks, 15 minutes each, about 2,000 working hours a year per person: about 130 full-time staff across all lenders. Assumption: half of them at the largest |
| Calls for help | about 8,000 a working day | Assumption: 1 call for every 100 checks (2.1 million a year), over about 260 working days. Assumption: about 6 minutes a call and 8-hour shifts, so about 100 agents, in at least four languages |
| Audit trail | about 500 GB a year | Assumption: 5 entries per check, about half a kilobyte each. Needs splitting by month and a retention rule (not built) |
| Wrong warnings | 2 million a year at a 1% false-alarm rate | Every one is a person who may be refused for nothing |
| Fraud | 21,000 victims a year if 1 consent in 10,000 is tricked out of a person | One police operation reported in October 2026 found 658 victims (Capital, 17 Oct 2026) |

Sources for numbers not in `docs/ETHIOPIA.md` (opened 29 November 2026): Dashen Bank exchange rates for 28 November 2026,
https://dashenbanksc.com/exchange-age/ ; Central Statistical Agency, 2007 Population and Housing Census, national
statistical report, Table 3.2 (via the World Bank Microdata Library, https://microdata.worldbank.org/catalog/2747/related-materials);
Twilio, UCS-2 message length, https://www.twilio.com/docs/glossary/what-is-ucs-2-character-encoding .

What the numbers say:
1. Servers are not the problem. They have about 8 times the room needed.
2. Money may be. We do not know whether the Fayda fee is in US cents or birr cents. In US cents, paying Fayda per
   consent could cost 1% to 2% of every mobile loan; in birr cents, about 0.01%. Ask FaydaVerse for its price list.
   A consent that a person gives once to a lender they borrow from again and again (for example 6 months,
   revocable at any time) would cut Fayda checks by 3 to 6 times. The owner chose this on 29 November 2026 and it
   is built: the repeat-borrowing consent (`docs/CONSENT.md`). A lawyer must still confirm it meets the National Bank's consent rule (CRB 7.1).
3. People are the real load: disputes, calls and fraud victims run to millions a year. The lenders' staff, a
   help line and a body to hear appeals must exist before the software is switched on for everyone.
4. A small error rate becomes a large number of hurt people. Every warning must be measured on real data before
   it is shown at scale.
5. Language decides who is included. About one Ethiopian in three gave Afaan Oromoo as their mother tongue in the
   2007 census (24.9 million of 73.8 million, 33.8%). Until a native speaker approves our Afaan Oromoo text they see English. That is the single
   biggest inclusion gap, bigger than any software change.

### What happens when every lender uses it

Good effects, if it works:
- Lenders can lend without collateral to people they have never met, because the record travels with the person.
- Loan stacking becomes visible. Today no lender sees the other apps a person owes; at full use every lender does.
- Good payers can shop around. Lenders compete for them on price, and no single lender keeps a person by holding
  their history.
- Microfinance institutions and cooperatives can serve clients they could not judge before.

Bad effects to plan for:
- A bad record follows a person everywhere. Small lenders that once ignored each other now all refuse the same
  person. The answers already built: bad entries stop counting after 5 years, forbearance periods for droughts and
  war, disputes that pause an entry. Not a minimum amount below which nothing is reported: when Kenya stopped
  listing loans under KES 1,000, most such loans went unpaid (`docs/WORLD.md`, Kenya).
- Lenders take each other's best customers. A microfinance institution that built a client over years may lose
  them to a bank. Some will refuse to join. The reciprocity rule (you must answer to ask) and the answer fee are
  the answer; a rule from the National Bank would be stronger.
- Everyone makes the same mistake at once. If all lenders use one score, a flaw hits the whole country together.
  Lenders get facts and reasons, not only a number, so they can differ.
- Lending stops if FINline or Fayda goes down. The score only advises, so a lender can still decide; but if every
  lender has come to depend on it, an outage on a pay day is felt nationwide. Two sites in Ethiopia and a written
  plan for running without it are needed.
- The log of who applied for credit where becomes the most sensitive file in the country. It must be kept short,
  protected, and covered by a law on who may ask for it.
- A lending boom. With the credit cap gone (July 2026) and better information, lending may grow fast, and the
  record can make lenders more confident than they should be in a downturn.
- One company holding this becomes a public utility in all but name. Other countries put such systems under a
  neutral body or an open standard. FINline should publish its rules and formats so that it can be governed,
  audited or copied.
- Fraud moves to the consent step. When the code is the key to credit, criminals will call people for it. The
  person-only approval already built is the main defence; it must be tested with real people.
- War and blackouts exclude whole regions. A person in a cut-off area cannot approve, and their late payments are
  not their fault. Approval at a branch, and forbearance declared by a public body, are the answers.

### What must be true, in order

| Stage | People | What must be true first |
| --- | --- | --- |
| Pilot | thousands | Sandbox approval; one or two real lenders; real Fayda access; the owner's legal questions answered |
| First region | 1 million | Phone menu with one operator; Amharic and Afaan Oromoo approved by native speakers; a dispute desk; hosting in Ethiopia at two sites |
| National | 10 million | 20 or more lenders, including at least one telebirr partner; a place under the National Bank's private-bureau framework; both operators; all four languages; a help line; independent appeals; audits of lenders |
| Everyone | 35 million borrowers, 130 million covered | Every lender; reporting to the National Bank's bureau; a retention law for the request log; a public body that declares forbearance; a governance body or open standard |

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
| Several servers behind one address | One server is not enough, or goes down | Several server processes share one database | Measured (`python -m finline.bench --servers N --db embedded`, 29 November 2026, one MacBook, made-up people): 1 process 181 full checks a second, 2 processes 286, 4 processes 451, with the audit trail intact (12,000 entries); 8 processes fell to 114 a second. The cause: every write takes one database-wide lock, so that the audit trail is one unbroken chain and the per-lender limits hold; with 8 processes on 10 cores the waiting dominates. 450 a second is far above Ethiopia's need (India's whole Account Aggregator network fulfilled about 32.5 million consents in October 2026, about 12 a second; `docs/WORLD.md`). If it is ever needed: one chain per slice of people, each with its own lock |
| Servers starting together create the same table at once | Found by the several-servers test | On PostgreSQL every table change takes the same lock | Fixed (0.18) |
| Many requests write the audit trail at the same moment | Two entries could chain onto the same one | Every write takes one lock, and the database's write lock | Built and tested with eight threads and two connections |

## The honest summary

Software can answer most problems of dependence, cheating and volume, and those are built.
It cannot answer who is allowed to declare forbearance, who audits lenders, who hears appeals,
or what the state may demand. At national scale this becomes a public institution in all but
name, and those rules have to come from the National Bank, not from us.
