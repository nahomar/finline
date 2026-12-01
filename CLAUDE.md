# FINline: instructions for Claude Code

Read `docs/HANDOFF.md` first. It lists what is built, what is left, and the order to do it in.

## Ground rules

- Run `python -m pytest -q` before and after every change. All tests must pass before you stop.
- Never put a real person's data in this repository: no real Fayda numbers, phone numbers, names or loans.
  The demo people are invented (`finline/synth.py`).
- Do not download or commit the research datasets (SuperLender, Home Credit). Only fitted weights live in `finline/model_files/`.
- Keep the rules in `README.md` ("Rules the code enforces") true. If a change would break one, stop and ask.
- Warnings never change a score and never refuse anyone. The score only advises.
- Be honest in docs and screens about what is a stand-in. Do not write "production ready" anywhere.
- Words shown to people go in `finline/i18n.py`. Do not write Afaan Oromoo, Tigrinya or Somali text yourself.
  Machine drafts come only from the open-model job in `tools/translate/` (the owner approved this on 28 November
  2026), live in `finline/translations/drafts/`, and are shown in the demo only. Real borrowers see a text only
  after a native speaker approves it through the translation sheet (`python -m finline.i18n export|import`,
  files in `finline/translations/`); until then, English. Amharic is a draft awaiting correction.
- Write plain, short sentences in docs and in text shown to people.
- The code is on GitHub at github.com/nahomar/finline (private). Push only when the owner asks in that
  conversation. Do not create accounts or enter credentials.

## Layout

    finline/  the service (see README for a file-by-file list)
    web/          the product: /app (borrower app), /console (lender console), /operator (FINline staff); demo screens: / , /lender , /me , /connect;
                  web/assets/ holds their one shared look
    tests/        one file, 250 tests (conftest.py can run them all on PostgreSQL)
    docs/         API (developer guide), MODEL_CARD, ROADMAP, ETHIOPIA, AT_SCALE, ABROAD, CONSENT, HANDOFF, large_study.json,
                  sandbox/ (NBE application drafts), licence/ (private bureau licence readiness)

## Run

    pip install -r requirements.txt
    python -m pytest -q
    uvicorn finline.api:app --reload      # then open http://127.0.0.1:8000
