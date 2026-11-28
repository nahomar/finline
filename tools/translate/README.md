# Machine drafts of FINline's texts

`translate.py` drafts every text in Afaan Oromoo, Tigrinya and Somali with Google's open Gemma 4 31B model
(Apache 2.0) on one GPU, as a Slurm job (`translate.sbatch`, ASU Sol). It works the way government
translation programmes do (Singapore's SG Translate, India's Bhashini):

1. A glossary of 25 banking and mobile-money terms first, so one thing gets one word everywhere.
2. A draft of each text, with the glossary, the blanks and the phone-screen limit in the prompt.
3. FINline's own checks (`finline.i18n.problem`: blanks, lines, screen length) and the language confirmed
   by GlotLID. A draft that fails is retried once, with the problem named.
4. A translation back into English, so a reviewer who reads English can spot a changed meaning.

Version 2 makes three candidates per text and translates each back into English; the model then judges,
reading English, whether the meaning survived, and the best candidate wins. A draft whose meaning changed is
not used, even in the demo.

The output goes to `finline/translations/drafts/` and is shown in the demo only, until a native speaker
approves each text through the translation sheet (see `finline/translations/README.md`). The glossaries the
model made are in `glossary/`.

## Results (28 November 2026, Gemma 4 31B, one H100, 12 minutes)

Texts that pass every check and keep their meaning, out of 157:

| Language | First version (one draft) | Version 2 (three candidates and the meaning check) |
|---|---|---|
| Afaan Oromoo | 83 | 95 |
| Tigrinya | 54 | 85 |
| Somali | 126 | 135 |

What the meaning check caught: "Lock my record" came back as "Upload my proof" in Afaan Oromoo, and Tigrinya
screens came back as "No vaccine requested" and "Date of Injury". Single words with no context, such as the
score bands "fair" and "weak", often fail. The rest show in English until a native speaker writes them.

To run it: copy `translate.py`, `translate.sbatch`, `messages.json` (`python tools/translate/export.py messages.json`) and `fl_i18n.py` (a copy of
`finline/i18n.py`) to `/scratch/$USER/finline-tr`, then `sbatch translate.sbatch`.
