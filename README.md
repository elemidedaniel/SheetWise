# SheetWise - AI Spreadsheet Analyst

SheetWise lets people upload a CSV or Excel file, check its quality, and ask questions about it in plain language. The language model interprets the question and explains the answer. Python (Pandas) does every calculation, and every number in an AI explanation is checked against the calculation before it is shown.

For installation and running instructions, see [SETUP.md](SETUP.md).

## How an answer is produced

```
question
  -> dataset schema (column names, types, a few category values; never the full data)
  -> LLM returns one structured operation as JSON
  -> Pydantic validates the shape; the validator checks every column exists and has the right type
  -> Pandas executes the operation           <- the only source of numbers
  -> LLM explains the computed result
  -> verifier extracts every number from the explanation and matches it to the result
       (rounding, %, k/M allowed). Any untraceable number -> the explanation is replaced
       with a deterministic summary, and the user is told why.
  -> answer + verified figures + chart/table + calculation steps + the operation itself
```

The LLM can choose from 13 operations (`row_count`, `summary_stat`, `group_aggregate`, `top_n`, `filter_rows`, `time_series`, `compare_periods`, `trend_by_group`, `distribution`, `correlation`, `ratio`, `data_quality`, `overview`). There is no code path that runs LLM-written Python or SQL.

If a question needs a column that doesn't exist, the model gets one retry with the real column list, and then the answer is "can't be answered from this data", listing the available columns. Ambiguous questions get a clarifying question back.

## Implemented features

Accounts
- Register, log in, log out, edit profile, change password, delete account (removes all files and records)
- bcrypt password hashing, signed JWT access tokens, backend ownership checks on every dataset, analysis, conversation and chart
- Protected frontend routes; expired sessions are cleared and redirected to login

Uploads and profiling
- CSV and XLSX with drag-and-drop, progress bar, client and server validation
- CSV delimiter and encoding detection (comma, semicolon, tab, pipe; UTF-8, UTF-8 BOM, cp1252, Latin-1)
- Every Excel sheet detected; empty sheets skipped and reported; switch worksheet after upload
- Duplicate and empty headers renamed and reported; blank rows and unnamed empty columns dropped
- Type detection for numbers (including currency symbols, thousands separators, accounting negatives, %), dates (14 formats, day-first vs month-first ambiguity flagged), yes/no, categories, free text and ID columns
- Size, row, column and sheet limits. Oversized files are refused with an explanation; nothing is silently truncated
- Files stored under random names in a per-user folder; original filenames are never used as paths

Dataset view and quality
- Metadata, paginated server-side preview (search, sort, spreadsheet row numbers), column statistics
- Quality report: missing values, high-missing columns, duplicate rows, empty columns, values that don't match the column type, invalid dates, ambiguous date formats, outliers (3x IQR), inconsistent labels ("West" vs "West "), extra spaces, renamed headers, and a 0-100 score
- Suggested fixes are only applied when the user selects them, and they produce a new cleaned dataset. The original is never modified

Analysis
- Conversational workspace with follow-ups (the last 3 turns are sent as context)
- Answer, verified figures, chart/table toggle, findings, possible explanations (marked as not verified), recommendations, limitations, numbered calculation steps and the validated operation
- Quick analyses that run without AI (overview, totals, by category, by month, latest month vs previous, data quality)
- Engine notes always shown: ignored empty rows, incomplete latest period, division by zero, groups with zero denominators
- Token usage, latency and optional cost estimate stored per analysis
- If Groq is down or rate limited, nothing fake is returned and the question stays in the box with a Retry button

Insights
- Rule-based findings computed with the same engine: overview, performance by dimension, concentration risk, trend line, latest period change, declining groups, margin by group, unusual values, strong correlations, data quality, and recommendations that each cite their figures
- Optional AI-written summary, dropped automatically if it contains any figure not in the insights

Charts
- Bar, line, area, pie and scatter with X, Y, aggregation, split-by, granularity, sort and top-N
- Chart type suggestions based on the selected columns
- Saved charts keep a snapshot of their data, can be recalculated, edited and exported as PNG

History and export
- Timeline of all analyses with search and filters, reopen any result, delete
- History and charts survive dataset deletion (dataset name is kept)
- CSV export of results with spreadsheet formula injection protection
- PDF exports: data quality report, single analysis, whole conversation, insights report (with charts)

Engineering
- FastAPI, SQLAlchemy 2, Alembic migration tested on SQLite and PostgreSQL 16
- Safe JSON error responses (no stack traces), rate limits on AI, upload, login and register
- Security headers, CORS allow-list, production start refuses the default secret key
- Logs metadata only (ids, operation names, token counts), never file contents, passwords or tokens

## Tests and evaluation

These were run while building this version:

| Suite | Command | Result |
|---|---|---|
| Backend (pytest) | `cd backend && pytest` | 76 passed on SQLite, 76 passed on PostgreSQL 16 |
| Frontend (Vitest + Testing Library) | `cd frontend && npm test` | 23 passed |
| Engine evaluation | `python -m evals.run_evals --mode engine` | 31/31 numerical answers correct |
| Scripted pipeline evaluation | `python -m evals.run_evals --mode scripted` | see below |
| Live Groq evaluation | `python -m evals.run_evals --mode live` | not run: needs your GROQ_API_KEY |

The evaluation set (`backend/evals/cases.json`) has 36 questions about the sample sales file, with expected operations and expected numbers computed independently in plain Pandas by `evals/generate_sample_data.py`. It covers aggregation, grouping, filters, dates, trends, ratios, correlation, distribution, data quality, 3 questions about columns that don't exist and 2 ambiguous questions.

Scripted mode runs the full pipeline with a fake model that interprets correctly but misbehaves on purpose in 7 cases (invented numbers, broken JSON, an unknown column, a timeout). Latest results:

- task completion 100%, operation accuracy 100%, numerical accuracy 100%
- unsupported-column handling 100%, ambiguity handling 100%
- invented numbers caught 3/3; invented numbers reaching the user 0; fabricated results 0
- failure handling 100%

Scripted mode tests the guardrails, not the model. Interpretation accuracy of a real model is measured only by `--mode live`, which writes `evals/results/live-latest.md`. Run it once you add a key.

The frontend was also driven end to end in headless Chrome (register, upload CSV and XLSX, preview, quality, quick analyses, AI conversation with a stand-in model, insights, chart builder, saved charts, history, settings, mobile layout) with no console errors.

## Project structure

```
sheetwise/
  backend/
    app/
      core/          settings, database, security, errors, rate limiting, logging
      models/        SQLAlchemy models
      schemas/       Pydantic request/response models and the operation language
      repositories/  owner-scoped queries
      services/
        spreadsheet/ parser, type inference, profiler, quality checks, corrections, loader cache
        analysis/    validator, executor, verifier, describer, pipeline
        ai/          provider interface, Groq provider, prompts, factory
        exports/     CSV and PDF
        insights.py, charts.py, datasets.py, storage.py
      api/routes/    auth, datasets, analysis (+history, conversations), charts, insights, dashboard
    alembic/         migrations
    evals/           sample data generator, 36 cases, runner, results
    sample_data/     retail_sales.csv (1,599 rows), store_report.xlsx (3 sheets)
    tests/
  frontend/
    src/
      components/    layout, ui, spreadsheet, analysis, charts, quality, landing
      pages/         landing, auth, dashboard, datasets, upload, dataset detail, analysis, insights, charts, history, settings
      layouts/ hooks/ services/ context/ utils/ constants/ test/
  docker-compose.yml
  .env.example
  README.md
  SETUP.md
```

## Main API routes

All routes are under `/api`. Interactive docs are at `/docs` on the backend.

| Area | Routes |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET/PATCH/DELETE /auth/me`, `POST /auth/change-password` |
| Datasets | `GET/POST /datasets`, `GET/PATCH/DELETE /datasets/{id}`, `GET /datasets/{id}/preview`, `POST /datasets/{id}/corrections`, `GET /datasets/{id}/quality-report.pdf`, `GET /datasets/limits` |
| Analysis | `GET /analysis/status`, `POST /analysis/ask`, `POST /analysis/run` |
| History | `GET /analyses`, `GET/DELETE /analyses/{id}`, `GET /analyses/{id}/export.csv`, `GET /analyses/{id}/export.pdf`, `GET /conversations`, `GET/DELETE /conversations/{id}`, `GET /conversations/{id}/export.pdf` |
| Charts | `POST /charts/preview`, `POST /charts/recommend`, `GET/POST /charts`, `GET/DELETE /charts/{id}` |
| Insights | `GET /datasets/{id}/insights`, `POST /datasets/{id}/insights/refresh`, `GET /datasets/{id}/insights/export.pdf` |
| Other | `GET /dashboard`, `GET /health` |

## Changes from the original brief

- The default model is `openai/gpt-oss-120b`. Groq shut down `llama-3.3-70b-versatile` in August 2026 and recommends gpt-oss-120b as its replacement. The model is a setting (`GROQ_MODEL`).
- Groq is called through its OpenAI-compatible HTTP endpoint with `httpx` rather than the Groq SDK. That keeps the provider small and makes it easy to add another provider behind the same interface.
- Tests live in `backend/tests` instead of `app/tests`, so they aren't shipped inside the application package.
- Quality fixes create a new "cleaned" dataset instead of editing the upload, so the original is always available.
- Added "quick analyses" so the analysis workspace is useful without an API key.
- Added an explanation verifier: the brief asked never to trust LLM numbers, and this enforces it on the explanation text as well as the calculation.

## Known limitations

- The live Groq evaluation hasn't been run, because no API key was available while building. Expect some interpretation mistakes on unusual phrasings; they show up as clarification requests, "can't answer", or a correct calculation of a slightly different question (the operation is always shown, so this is visible).
- Docker images weren't built in the build environment (Docker Hub was unreachable there). The compose file validates, and the backend container's start command was tested against PostgreSQL 16. Build them on your machine with `docker compose up --build`.
- Uploaded files are parsed into memory. The 500,000-row limit is sized for a server with about 2 GB of RAM. Very wide files use more.
- Excel formulas are read as their last saved values. Files saved by tools that don't store calculated values show those cells as empty.
- Old `.xls`, password-protected workbooks, `.ods` and Google Sheets links aren't supported.
- Dates that work both ways (03/04/2025) are read day-first and flagged in the quality report.
- Outlier detection uses 3x the interquartile range. Skewed data (cheap and expensive products mixed) gets many flags; they are marked low severity.
- The rate limiter and the dataframe cache are in-process. With more than one API worker or server, move rate limiting to Redis and expect each worker to keep its own cache.
- Login tokens are stored in the browser's localStorage and are valid until they expire. There is no refresh token or server-side token revocation yet.
- There is no email verification or password reset by email.
- Schema details (column names, types, up to 12 values per category column) and computed results are sent to Groq. Raw rows are not.
- Formatting in exports is plain. PDFs draw up to 24 points per chart and 40 table rows.
