from app.schemas.common import UTCDateTime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class SheetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sheet_name: str
    sheet_index: int
    row_count: int
    column_count: int


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    original_filename: str
    file_type: str
    file_size: int
    row_count: int
    column_count: int
    processing_status: str
    error_message: str | None = None
    active_sheet_id: int | None = None
    parent_dataset_id: int | None = None
    created_at: UTCDateTime
    updated_at: UTCDateTime | None = None
    sheets: list[SheetSummary] = []


class DatasetList(BaseModel):
    items: list[DatasetOut]
    total: int


class SheetDetail(SheetSummary):
    schema_metadata: dict[str, Any]
    quality_report: dict[str, Any]


class DatasetDetail(DatasetOut):
    active_sheet: SheetDetail | None = None


class DatasetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    active_sheet_id: int | None = None


class PreviewResponse(BaseModel):
    columns: list[dict[str, Any]]
    rows: list[list[Any]]
    row_numbers: list[int]
    page: int
    page_size: int
    total_rows: int
    filtered_rows: int
    total_pages: int


class CorrectionRequest(BaseModel):
    sheet_id: int | None = None
    actions: list["CorrectionAction"] = Field(min_length=1, max_length=20)
    name: str | None = Field(default=None, max_length=255)


class CorrectionAction(BaseModel):
    model_config = ConfigDict(extra="ignore")  # suggestions also carry a display label

    action: Literal["remove_duplicates", "trim_whitespace", "normalize_categories", "drop_empty_columns", "drop_missing_rows"]
    column: str | None = None
    columns: list[str] = []
    mapping: dict[str, str] = {}


CorrectionRequest.model_rebuild()
