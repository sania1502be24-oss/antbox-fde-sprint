# AI Usage

AI coding tools (Claude / Copilot / ChatGPT) were used as drafting and research
assistants, as the sprint rules expect and allow. They did **not** decide any of
the three promised numbers and did **not** write to the database.

**Parts where AI helped:**
- Scaffolding the FastAPI service (`app/main.py`, `app/db.py`, `app/ingest.py`)
  and the project layout (`docker-compose.yml`, `Makefile`, `tests/`).
- Drafting the three SQL view skeletons and the `add_business_days` helper.
- Drafting `DIAGNOSIS.md`, `ASSUMPTIONS.md`, `README.md`, and the ALPHA reply.

**One place the tool was wrong and how I caught it:**
The assistant initially proposed computing ALPHA's "5 business days" by adding
`interval '5 days'` to `raised_at`. I caught that this counts weekends and does
not match "5 business days ... Monday to Friday," so I replaced it with a
PL/pgSQL `add_business_days` function that advances calendar days and skips
Saturday/Sunday in the account timezone. I verified the fix by checking the
known data window and by unit-testing stage/ingest behavior separately.

**Parts I wrote or reviewed myself:** every SQL view's WHERE/JOIN logic, the
idempotency and dead-letter rules, the stage-tracking rule, the diagnosis
evidence (event ids counted directly from the pack), and all test assertions.

**Rule respected:** the LLM never writes to the database and never decides a
number; all numbers come from SQL views over the raw events, and every line in
this repo can be explained and changed in the review call.
