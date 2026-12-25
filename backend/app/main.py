"""FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes import analysis, auth, charts, dashboard, datasets, insights
from app.core.config import get_settings
from app.core.database import engine
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.debug)

if settings.environment == "production" and settings.secret_key.startswith(("dev-only", "change-me")):
    raise RuntimeError("SECRET_KEY must be set to a long random value in production. See SETUP.md.")

app = FastAPI(
    title="SheetWise API",
    version="1.0.0",
    description="AI spreadsheet analyst. Numbers are computed with Pandas; the LLM only interprets and explains.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)
register_error_handlers(app)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


API = "/api"
for module in (auth, datasets, analysis, charts, insights, dashboard):
    app.include_router(module.router, prefix=API)


@app.get("/api/health", tags=["health"])
def health():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "unavailable",
            "ai_configured": settings.ai_enabled, "version": app.version}
