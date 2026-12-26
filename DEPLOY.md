# Deploying to Vercel with Neon and Supabase

One Vercel project serves both parts: the React build as static files and the
FastAPI app as a Python function (`api/index.py`). Neon stores the data and
Supabase Storage stores the uploaded files.

## 1. Neon (database)

Create a project, ideally in a US East region (Vercel functions run there by default).
Copy two connection strings from **Connect**:

- **Pooled** (host contains `-pooler`): for Vercel.
- **Direct** (pooling off): for migrations.

## 2. Supabase (file storage)

1. Create a project.
2. **Storage → New bucket**, name it `uploads`, and keep it **private**.
3. From the project settings, copy the project URL and the secret (or `service_role`) key.

## 3. Create the tables

From your computer, once, and again after adding a migration:

macOS or Linux:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DATABASE_URL="<direct Neon string>" alembic upgrade head
```

Windows PowerShell:

```powershell
cd backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DATABASE_URL="<direct Neon string>"; alembic upgrade head
```

## 4. Vercel

Import the repository. Leave **Root Directory** as the repository root and do not
override the build settings; `vercel.json` sets them. Add these environment variables:

| Name | Value |
|---|---|
| `DATABASE_URL` | pooled Neon string |
| `SECRET_KEY` | output of `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `SUPABASE_URL` | `https://<project>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | secret or service_role key |
| `SUPABASE_BUCKET` | `uploads` |
| `GROQ_API_KEY` | your Groq key |

Do not set `VITE_API_URL`. Then deploy.

## 5. Check it

1. Open `/api/health`: `database` should be `ok` and `ai_configured` should be `true`.
2. Register, upload `backend/sample_data/retail_sales.csv`, open the preview, ask a question.
3. Confirm the file appears in the Supabase bucket.

## Limits on Vercel

- Uploads are capped at 4 MB, because Vercel rejects request bodies over 4.5 MB by
  default. Larger files would need the browser to upload straight to Supabase.
- Rate limits are counted per function instance, so they are approximate.
- A request is stopped after 60 seconds (`maxDuration` in `vercel.json`).

## Dependencies

`requirements.txt` at the root is a copy of `backend/requirements.txt` for Vercel.
Change both together; a test fails if they differ.
