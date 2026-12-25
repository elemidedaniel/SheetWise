from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models import User, utcnow
from app.schemas.common import ensure_utc
from app.repositories import datasets as datasets_repo
from app.services.exports.pdf_export import insights_pdf
from app.services.insights import generate_insights
from app.services.spreadsheet.loader import load_typed
from app.utils.files import download_name

router = APIRouter(prefix="/datasets/{dataset_id}/insights", tags=["insights"])


def _payload(sheet) -> dict:
    data = dict(sheet.insights or {})
    data["generated_at"] = ensure_utc(sheet.insights_generated_at).isoformat() if sheet.insights_generated_at else None
    data["sheet_id"] = sheet.id
    return data


def _generate(db, dataset, sheet):
    df = load_typed(dataset, sheet)
    sheet.insights = generate_insights(sheet.schema_metadata, sheet.quality_report, df, dataset.name)
    sheet.insights_generated_at = utcnow()
    db.commit()
    db.refresh(sheet)


@router.get("")
def get_insights(dataset_id: int, sheet_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = datasets_repo.get_owned(db, user.id, dataset_id)
    sheet = datasets_repo.get_sheet(dataset, sheet_id)
    if sheet.insights is None:
        _generate(db, dataset, sheet)
    return _payload(sheet)


@router.post("/refresh")
def refresh_insights(dataset_id: int, sheet_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    limiter.check(f"ai:{user.id}", get_settings().rate_limit_ai_per_minute)
    dataset = datasets_repo.get_owned(db, user.id, dataset_id)
    sheet = datasets_repo.get_sheet(dataset, sheet_id)
    _generate(db, dataset, sheet)
    return _payload(sheet)


@router.get("/export.pdf")
def export_insights(dataset_id: int, sheet_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = datasets_repo.get_owned(db, user.id, dataset_id)
    sheet = datasets_repo.get_sheet(dataset, sheet_id)
    if sheet.insights is None:
        _generate(db, dataset, sheet)
    pdf = insights_pdf(dataset, sheet, sheet.insights)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{download_name(dataset.name, "insights", "pdf")}"'})
