"""Dataset lifecycle: create from upload, switch sheet, apply corrections, delete."""

import logging

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.errors import AppError, FileValidationError
from app.models import Dataset, DatasetSheet, User
from app.schemas.dataset import CorrectionAction
from app.services import storage
from app.services.spreadsheet import loader
from app.services.spreadsheet.corrections import apply_corrections
from app.services.spreadsheet.parser import RawSheet, read_all_sheets
from app.services.spreadsheet.profiler import profile_sheet
from app.services.spreadsheet.quality import build_quality_report

logger = logging.getLogger("sheetwise.datasets")


def _profile(raw_sheet: RawSheet) -> tuple[dict, dict]:
    schema, typed = profile_sheet(raw_sheet)
    report = build_quality_report(schema, raw_sheet.frame, typed)
    return schema, report


def _build_dataset(db: Session, user: User, *, name: str, original_filename: str, file_type: str, relative: str,
                   size: int, parent_id: int | None = None) -> Dataset:
    path = storage.resolve_storage_path(relative)
    dataset = Dataset(
        user_id=user.id, name=name, original_filename=original_filename, file_type=file_type, file_size=size,
        storage_path=relative, processing_status="processing", parent_dataset_id=parent_id,
    )
    try:
        raw_sheets, skipped = read_all_sheets(path, file_type)
        sheets = []
        for raw in raw_sheets:
            schema, report = _profile(raw)
            if skipped:
                schema["skipped_sheets"] = skipped
            sheets.append(DatasetSheet(
                sheet_name=raw.name, sheet_index=raw.index, row_count=schema["row_count"],
                column_count=schema["column_count"], schema_metadata=schema, quality_report=report,
            ))
    except FileValidationError:
        storage.delete_file(relative)
        raise
    except Exception as exc:
        storage.delete_file(relative)
        logger.exception("Processing failed for upload")
        raise FileValidationError("The file couldn't be processed. Check that it's a valid CSV or Excel file.") from exc

    dataset.sheets = sheets
    dataset.processing_status = "ready"
    db.add(dataset)
    db.flush()
    first = sheets[0]
    dataset.active_sheet_id = first.id
    dataset.row_count = first.row_count
    dataset.column_count = first.column_count
    db.commit()
    db.refresh(dataset)
    logger.info("dataset created id=%s sheets=%d rows=%d", dataset.id, len(sheets), dataset.row_count)
    return dataset


async def create_from_upload(db: Session, user: User, upload: UploadFile, name: str | None = None) -> Dataset:
    file_type = storage.detect_file_type(upload.filename or "")
    display = storage.safe_display_name(upload.filename or f"dataset.{file_type}")
    relative, size = await storage.save_upload(upload, user.id, file_type)
    dataset_name = (name or "").strip()[:255] or display.rsplit(".", 1)[0]
    return _build_dataset(db, user, name=dataset_name, original_filename=display, file_type=file_type, relative=relative, size=size)


def set_active_sheet(db: Session, dataset: Dataset, sheet_id: int) -> Dataset:
    sheet = next((s for s in dataset.sheets if s.id == sheet_id), None)
    if sheet is None:
        raise AppError("That sheet doesn't belong to this dataset.", status_code=404, code="not_found")
    dataset.active_sheet_id = sheet.id
    dataset.row_count = sheet.row_count
    dataset.column_count = sheet.column_count
    db.commit()
    db.refresh(dataset)
    return dataset


def create_corrected_copy(db: Session, user: User, dataset: Dataset, sheet: DatasetSheet,
                          actions: list[CorrectionAction], name: str | None) -> tuple[Dataset, list[str]]:
    raw, _typed = loader.load_frames(dataset, sheet)
    cleaned, log = apply_corrections(raw, actions)
    relative, size = storage.write_csv_copy(cleaned, user.id)
    base = dataset.name if dataset.file_type == "csv" or len(dataset.sheets) == 1 else f"{dataset.name} - {sheet.sheet_name}"
    new_name = (name or "").strip() or f"{base} (cleaned)"
    new = _build_dataset(
        db, user, name=new_name[:255], original_filename=f"{new_name[:200]}.csv", file_type="csv",
        relative=relative, size=size, parent_id=dataset.id,
    )
    return new, log


def delete_dataset(db: Session, dataset: Dataset) -> None:
    path = dataset.storage_path
    dataset_id = dataset.id
    db.delete(dataset)
    db.commit()
    storage.delete_file(path)
    loader.evict_dataset(dataset_id)
