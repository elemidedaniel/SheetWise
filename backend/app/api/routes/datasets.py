from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models import User
from app.repositories import datasets as repo
from app.schemas.dataset import (
    CorrectionRequest,
    DatasetDetail,
    DatasetList,
    DatasetOut,
    DatasetUpdate,
    PreviewResponse,
    SheetDetail,
)
from app.services import datasets as service
from app.services.exports.pdf_export import quality_report_pdf
from app.services.spreadsheet.loader import load_typed
from app.utils.files import download_name
from app.utils.serialization import frame_to_rows

router = APIRouter(prefix="/datasets", tags=["datasets"])


def _detail(dataset) -> DatasetDetail:
    out = DatasetDetail.model_validate(dataset)
    sheet = dataset.active_sheet
    out.active_sheet = SheetDetail.model_validate(sheet) if sheet else None
    return out


@router.get("", response_model=DatasetList)
def list_datasets(
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = repo.list_for_user(db, user.id, search=search, limit=limit, offset=offset)
    return DatasetList(items=[DatasetOut.model_validate(d) for d in items], total=total or 0)


@router.get("/limits")
def upload_limits():
    s = get_settings()
    return {"max_upload_mb": s.max_upload_mb, "max_rows": s.max_rows, "max_columns": s.max_columns,
            "max_sheets": s.max_sheets, "accepted_types": [".csv", ".xlsx"]}


@router.post("", response_model=DatasetDetail, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    limiter.check(f"upload:{user.id}", get_settings().rate_limit_upload_per_minute)
    dataset = await service.create_from_upload(db, user, file, name)
    return _detail(dataset)


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset(dataset_id: int, sheet_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = repo.get_owned(db, user.id, dataset_id)
    out = _detail(dataset)
    if sheet_id is not None:
        out.active_sheet = SheetDetail.model_validate(repo.get_sheet(dataset, sheet_id))
    return out


@router.patch("/{dataset_id}", response_model=DatasetDetail)
def update_dataset(dataset_id: int, body: DatasetUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = repo.get_owned(db, user.id, dataset_id)
    if body.name is not None:
        dataset.name = body.name.strip()
        db.commit()
    if body.active_sheet_id is not None:
        dataset = service.set_active_sheet(db, dataset, body.active_sheet_id)
    db.refresh(dataset)
    return _detail(dataset)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.delete_dataset(db, repo.get_owned(db, user.id, dataset_id))
    return None


@router.get("/{dataset_id}/preview", response_model=PreviewResponse)
def preview(
    dataset_id: int,
    sheet_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=10, le=200),
    search: str | None = Query(default=None, max_length=200),
    sort_by: str | None = Query(default=None, max_length=255),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = repo.get_owned(db, user.id, dataset_id)
    sheet = repo.get_sheet(dataset, sheet_id)
    df = load_typed(dataset, sheet)
    total = len(df)
    view = df
    if search:
        needle = search.strip().lower()
        mask = None
        for col in df.columns:
            m = df[col].astype(str).str.lower().str.contains(needle, regex=False, na=False)
            mask = m if mask is None else (mask | m)
        view = df[mask] if mask is not None else df
    if sort_by and sort_by in df.columns:
        view = view.sort_values(sort_by, ascending=(sort_dir == "asc"), na_position="last", kind="mergesort")
    filtered = len(view)
    pages = max(1, -(-filtered // page_size))
    page = min(page, pages)
    chunk = view.iloc[(page - 1) * page_size: page * page_size]
    columns = [{"name": c["name"], "dtype": c["dtype"]} for c in sheet.schema_metadata.get("columns", [])]
    return PreviewResponse(
        columns=columns, rows=frame_to_rows(chunk), row_numbers=[int(i) + 2 for i in chunk.index],
        page=page, page_size=page_size, total_rows=total, filtered_rows=filtered, total_pages=pages,
    )


@router.post("/{dataset_id}/corrections", status_code=status.HTTP_201_CREATED)
def apply_corrections(dataset_id: int, body: CorrectionRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Write a cleaned copy as a new dataset. The original upload is never modified."""
    dataset = repo.get_owned(db, user.id, dataset_id)
    sheet = repo.get_sheet(dataset, body.sheet_id)
    new, log = service.create_corrected_copy(db, user, dataset, sheet, body.actions, body.name)
    return {"dataset": _detail(new).model_dump(mode="json"), "applied": log}


@router.get("/{dataset_id}/quality-report.pdf")
def quality_pdf(dataset_id: int, sheet_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = repo.get_owned(db, user.id, dataset_id)
    sheet = repo.get_sheet(dataset, sheet_id)
    pdf = quality_report_pdf(dataset, sheet)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{download_name(dataset.name, "quality-report", "pdf")}"'})
