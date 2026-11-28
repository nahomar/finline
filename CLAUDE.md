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
- Words shown to people go in `finline/i18n.py`. Do not invent translations for Afaan Oromoo, Tigrinya or Somali;
  leave them falling back to English until a native speaker supplies them through the translation sheet
  (`python -m finline.i18n export|import`, files in `finline/translations/`). Amharic is a draft awaiting correction.
- Write plain, short sentences in docs and in text shown to people.
- The code is on GitHub at github.com/nahomar/finline (private). Push only when the owner asks in that
  conversation. Do not create accounts or enter credentials.

## Layout

    finline/  the service (see README for a file-by-file list)
    web/          four demo screens: / , /lender , /me , /connect
    tests/        one file, 185 tests (conftest.py can run them all on PostgreSQL)
    docs/         MODEL_CARD, ROADMAP, ETHIOPIA, AT_SCALE, ABROAD, HANDOFF, large_study.json, sandbox/ (NBE application drafts)

## Run

    pip install -r requirements.txt
    python -m pytest -q
    uvicorn finline.api:app --reload      # then open http://127.0.0.1:8000
