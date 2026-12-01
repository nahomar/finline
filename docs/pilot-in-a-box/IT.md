# For the bank's IT team: connecting to FINline in about three days

Everything here is in FINline's developer guide (`docs/API.md`). Nothing below needs a real customer.

| Day | Step | Guide section |
| --- | --- | --- |
| 1 | Get a test key at the documents step of onboarding; run the whole flow in the test area (made-up people 100000000001 to 100000000005; codes come back in the answers) | 1, 3, 10 |
| 1 | Run one sample loan file through the file check: it reads Temenos T24, Oracle FLEXCUBE and Infosys Finacle column names, Excel, English or Amharic headers, Ethiopian dates | 5 |
| 2 | Install the FINline connector inside the bank (`python -m finline.connector_server`): it answers FINline's questions from the bank's own file or database; the file never leaves the building | 5 |
| 2 | Register a webhook address (HTTPS): FINline sends signed notices when an applicant agrees, a check runs, a dispute opens | 6 |
| 3 | Staff accounts in the console with two-step sign-in; officers try a check with the made-up people | 2 |
| 3 | Live check of the connector by FINline staff; licence check; the live key is collected once | 3 |

What FINline needs from IT: an HTTPS address for the connector (or a daily file it can read inside the bank), an HTTPS
address for webhooks, and the names of staff who need console accounts.

What FINline never asks for: database passwords, access to the core banking system, or any customer's data in bulk.
