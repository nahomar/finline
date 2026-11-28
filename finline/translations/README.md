# Translations

How Singapore did it for Singpass and India does it with Bhashini: a machine draft first, then a native
speaker corrects and approves every text in one spreadsheet, and only approved text reaches a real person.

- `om.json`, `ti.json`, `so.json` (and `am.json` for corrections to the Amharic draft): texts a native speaker
  approved. Shown to everyone.
- `drafts/om.json`, `drafts/ti.json`, `drafts/so.json`: machine drafts from an open model (`tools/translate/`),
  each with a translation back into English and the checks it passed. Shown in the demo only.

To review a language, export the sheet. It has the English, the Amharic draft, the machine draft and its
translation back into English side by side. Correct the machine draft or write a new text in the
`translation` column, leaving rows you have not checked empty, then import it. The import checks every blank
such as `{lender}`, the lines of each phone screen, and that each screen fits a basic phone:

    python -m finline.i18n export om > om.csv
    python -m finline.i18n import om om.csv
