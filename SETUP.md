# SheetWise setup guide

This guide covers running SheetWise on your own computer for development, running it with Docker, and deploying it to a server. Commands are given for macOS/Linux and for Windows PowerShell where they differ.

## 1. What you need

| Tool | Version | Check with |
|---|---|---|
| Python | 3.12 or 3.13 | `python --version` |
| Node.js | 20 or 22 | `node --version` |
| npm | 10+ | `npm --version` |
| Git | any recent | `git --version` |
| PostgreSQL (optional) | 15 or 16 | `psql --version` |
| Docker Desktop (optional) | 24+ | `docker --version` |

PostgreSQL is optional for local development. Without it SheetWise uses a SQLite file at `backend/sheetwise.db`.

A Groq API key is optional too. Without it, uploads, previews, quality reports, charts, insights and quick analyses all work; only natural-language questions and the AI insight summary are disabled.

## 2. Get a Groq API key (optional)

1. Sign in at https://console.groq.com
2. Open **API Keys** and create a key.
3. Keep it somewhere safe. You'll paste it into `.env` in the next step. Never put it in frontend code or commit it to Git.

The default model is `openai/gpt-oss-120b`. Groq retires models from time to time; if you see "The configured AI model isn't available", pick a current model from https://console.groq.com/docs/models and set `GROQ_MODEL`.

## 3. Configure the environment

From the project root (the folder containing this file):

macOS/Linux
```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Windows PowerShell
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open `.env` and:
- paste the printed value into `SECRET_KEY`
- paste your Groq key into `GROQ_API_KEY` (or leave it blank)
- leave `DATABASE_URL` commented out to use SQLite, or set it to your PostgreSQL URL (see section 7)

Every setting is explained in `.env.example`.

## 4. Run the backend

macOS/Linux
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Windows PowerShell
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

Check it's running: open http://localhost:8000/api/health. You should see `"status":"ok"`, and `"ai_configured": true` if you added a Groq key. The interactive API docs are at http://localhost:8000/docs.

## 5. Run the frontend

In a second terminal, from the project root:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server forwards `/api` requests to the backend on port 8000, so no extra configuration is needed. If your backend runs elsewhere, start the dev server with `VITE_PROXY_TARGET=http://host:port npm run dev`.

## 6. Try it with the sample data

1. Create an account on the register page.
2. Go to **My Datasets > Upload** and upload `backend/sample_data/retail_sales.csv` (1,599 sales rows with a few deliberate problems: duplicates, missing names, "West" vs "West ", "Electronics" vs "electronics", one very large order).
3. Open the **Data quality** tab, tick some fixes and apply them. A cleaned copy is created.
4. Open **AI Analysis** and try:
   - Which region performed best?
   - Compare sales this month with last month
   - Which products experienced declining sales?
   - What is the profit margin by category?
   - What was our marketing spend? (should say it can't be answered)
5. Look at **Insights**, build a chart in **Saved Charts > New chart**, and reopen answers from **History**.
6. Upload `backend/sample_data/store_report.xlsx` to see sheet detection (the empty "Notes" sheet is skipped).

## 7. Use PostgreSQL locally (optional)

Create a database and user:

```bash
psql -U postgres -c "CREATE USER sheetwise WITH PASSWORD 'sheetwise';"
psql -U postgres -c "CREATE DATABASE sheetwise OWNER sheetwise;"
```

Set this in `.env`:
```
DATABASE_URL=postgresql+psycopg://sheetwise:sheetwise@localhost:5432/sheetwise
```

Then run `alembic upgrade head` again from `backend/` and restart the backend.

## 8. Run the tests

Backend (from `backend/` with the virtual environment active):
```bash
pytest
```
The tests use their own temporary SQLite database and a fake AI provider, so they need no API key and don't touch your data. To run them against PostgreSQL, create an empty database and set `TEST_DATABASE_URL`:
```bash
TEST_DATABASE_URL=postgresql+psycopg://sheetwise:sheetwise@localhost:5432/sheetwise_test pytest
```

Frontend (from `frontend/`):
```bash
npm test
```

## 9. Run the AI evaluation

From `backend/` with the virtual environment active:

```bash
python -m evals.run_evals --mode engine     # calculations vs independently computed answers, no AI
python -m evals.run_evals --mode scripted   # full pipeline with a fake model that misbehaves on purpose
python -m evals.run_evals --mode live       # real Groq model, needs GROQ_API_KEY, about 70 API calls
```

Each run writes `evals/results/<mode>-latest.md` and `.json`. The live run reports operation accuracy, numerical accuracy, task completion, unsupported-column handling, ambiguity handling, explanations replaced for unverified numbers and total tokens.

To regenerate the sample files and expected answers: `python -m evals.generate_sample_data`.

## 10. Run everything with Docker

This starts PostgreSQL, the API (which applies migrations on start) and the web app behind nginx.

1. Make sure `.env` exists in the project root (section 3) and set at least `SECRET_KEY`. The stack runs with `ENVIRONMENT=production`, and the API refuses to start with the example key.
2. From the project root:
   ```bash
   docker compose up --build -d
   ```
3. Open http://localhost:8080 (change the port with `APP_PORT` in `.env`).

Useful commands:
```bash
docker compose logs -f backend     # API logs
docker compose ps                  # health of each service
docker compose down                # stop (data is kept in volumes)
docker compose down -v             # stop and delete the database and uploaded files
```

If you change `APP_PORT` or serve the app from a domain, add that origin to `CORS_ORIGINS`.

## 11. Deploy to a server

Any Linux VPS with Docker works (2 GB RAM or more is comfortable for the default 500,000-row limit).

1. Install Docker and the compose plugin on the server.
2. Copy the project to the server (for example `git clone` your repository).
3. Create `.env` as in section 3 with:
   - a new `SECRET_KEY`
   - a strong `POSTGRES_PASSWORD`
   - `GROQ_API_KEY`
   - `CORS_ORIGINS=https://your-domain.com`
4. Run `docker compose up --build -d`.
5. Put HTTPS in front of port 8080. Two simple options:
   - Caddy on the host with a two-line Caddyfile: `your-domain.com` then `reverse_proxy localhost:8080`. Caddy gets the certificate automatically.
   - Or nginx with Certbot, proxying to `http://127.0.0.1:8080`.
6. Point your domain's DNS A record to the server's IP.

Backups: the important data is in two Docker volumes, `pgdata` (database) and `uploads` (files). For the database:
```bash
docker compose exec db pg_dump -U sheetwise sheetwise > sheetwise-$(date +%F).sql
```

Updating after code changes:
```bash
git pull
docker compose up --build -d
```
Migrations run automatically when the backend container starts.

Deploying the parts separately (for example the frontend on a static host and the API on another server) also works: build the frontend with `VITE_API_URL=https://api.your-domain.com/api npm run build`, serve `frontend/dist`, and add the frontend's origin to `CORS_ORIGINS` on the API.

## 12. Troubleshooting

| Problem | Fix |
|---|---|
| "AI questions aren't configured" | `GROQ_API_KEY` is empty or the backend wasn't restarted after editing `.env`. |
| "The AI service rejected the API key" | The key is wrong or was revoked. Create a new one in the Groq console. |
| "The configured AI model isn't available" | Groq retired the model. Set `GROQ_MODEL` to a current one. |
| "rate limiting requests right now" | Groq's free tier has per-minute limits. Wait a minute, or lower usage. |
| Frontend shows "Can't reach the SheetWise server" | The backend isn't running on port 8000, or `VITE_PROXY_TARGET` points elsewhere. |
| Upload refused for size or rows | Raise `MAX_UPLOAD_MB` / `MAX_ROWS` in `.env` if your server has the memory, then restart. For Docker, also raise `client_max_body_size` in `frontend/nginx.conf`. |
| `alembic upgrade head` can't connect | Check `DATABASE_URL` and that PostgreSQL is running. |
| API exits with "SECRET_KEY must be set" | You're running with `ENVIRONMENT=production` and the example key. Generate a real key. |
| Dates read the wrong way round | The file uses ambiguous dates like 03/04/2025. Convert the column to YYYY-MM-DD and upload again. |
| Port already in use | Change `--port` for uvicorn, `APP_PORT` for Docker, or stop the other program. |
