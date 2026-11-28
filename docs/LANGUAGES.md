# Languages: how other countries do it, and how FINline does

A person can only give real consent in a language they read well. Ethiopia has five languages that cover most
people (Amharic, Afaan Oromoo, Tigrinya, Somali and English for some). Countries that already do this well
use the same pattern: a word list first, a machine draft, a native speaker who approves every text, one
spreadsheet for all of it, and a check that every text fits the screen.

## Singapore: four official languages

- **A translation body.** The National Translation Committee, set up on 1 March 2014, runs government
  translation, with resource panels for Chinese, Malay and Tamil.
- **A government machine-translation engine.** SG Translate was built by the Ministry of Communications and
  Information with A*STAR's research institute I2R. Agencies started using it in 2019, and Tamil was added in
  October 2020. It is tuned on Singapore's own terms, such as "CPF" and "CDC Vouchers".
- **The public corrects it.** The SG Translate Together portal (June 2022) is open to everyone, and corrections
  feed back into the engine. Volunteer "Citizen Translators", who are native speakers, review the results.
- **Singpass, the national ID app, added Chinese, Malay and Tamil in 2022.**
  - Contracted translators wrote the texts, and an outside vendor checked them.
  - Native-speaker staff corrected word choices, and Citizen Translators gave feedback.
  - All about 60,000 words lived in one spreadsheet.
  - The team tested on many devices that every text fitted the screen.
  - People choose their language in the app's settings.

## India: 22 official languages

- **Bhashini, the national language mission,** offers translation models for 22 languages. Its IndicTrans
  models, built with AI4Bharat, are used by government and companies.
- **Payments.** NPCI, which runs UPI, worked with Bhashini on "Hello! UPI", which lets people pay by voice in
  Hindi and English, with more languages to follow. In 2026 NPCI launched FiMI, its own payments language model,
  for UPI help in English, Hindi, Telugu and Bengali. The BHIM app's MyUPI assistant adds Tamil. *(From news
  reports, not NPCI's own documents.)*

## Ethiopia: telebirr

telebirr lets a customer choose their language and keeps that choice. Every menu and message comes from a
fixed template written by people who speak the language. No machine translates anything live.

## FINline, step by step

| Step | Singapore / India / telebirr | FINline |
|---|---|---|
| The person picks a language once, and it is kept | Singpass settings; telebirr first use | A first-call menu in each language's own script; option 7 changes it; also used on the person's page and in refusal notices |
| A word list first | Singapore's local terms in SG Translate | A 25-term banking glossary per language, made before any text (`tools/translate/`) |
| A machine draft | SG Translate, Bhashini | Google's open Gemma 4 31B model, run on our own GPU job, so no text leaves our hands. Three candidates per text |
| A meaning check | Native-speaker review rounds | Each candidate is translated back into English and the model judges, in English, whether the meaning survived. The best candidate wins; one whose meaning changed is not used, even in the demo |
| Automatic checks | Singpass screen-fit testing | Every blank kept, every phone-screen line kept, every screen fits a basic phone, and the language confirmed by a language identifier |
| A native speaker approves | Citizen Translators; native-speaker staff | One spreadsheet per language, with the English, the Amharic draft, the machine draft and its translation back into English side by side. Nothing reaches a real borrower until a speaker approves it |
| Fixed templates, not live translation | telebirr | Yes: every text is a template; the model never writes to a person live |

Today (28 November 2026), 95 of 157 texts in Afaan Oromoo, 85 in Tigrinya and 135 in Somali passed every
check and kept their meaning on the round trip. Those are shown in the demo; the rest show in English.
Machine drafts are shown in the demo only. A wrong word in a consent message can harm someone, so real
borrowers see an approved text or English.

## Sources

- Singapore, translation and the NTC: [mddi.gov.sg](https://www.mddi.gov.sg/what-we-do/public-comms-and-engagement/translation/),
  [SG Translate Together portal launch](https://www.mddi.gov.sg/newsroom/launch-of-sgtt-web-portal/)
- Singpass: [How Singpass learnt 3 more languages (GovTech, 2022)](https://www.tech.gov.sg/media/technews/how-singpass-learnt-three-languages)
- India: [NPCI to integrate Bhashini (Inc42)](https://inc42.com/?p=420233),
  [NPCI's FiMI model (YourStory, 2026)](https://yourstory.com/2026/02/npci-unveils-domain-specific-ai-model-for-indias-payments-ecosystem),
  [MyUPI on BHIM (Business Today, 2026)](https://www.businesstoday.in/latest/economy/story/bhim-app-gets-myupi-ai-assistant-with-247-multilingual-upi-support-key-features-explained-557091-2026-09-22)
