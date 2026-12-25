from app.schemas.common import UTCDateTime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.operations import Aggregation, Filter, Granularity


class ChartConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chart_type: Literal["bar", "line", "pie", "area", "scatter"]
    x_column: str = Field(min_length=1, max_length=255)
    y_column: str | None = Field(default=None, max_length=255)
    aggregation: Aggregation = "sum"
    group_column: str | None = Field(default=None, max_length=255)
    granularity: Granularity = "month"
    limit: int = Field(default=20, ge=1, le=100)
    sort: Literal["desc", "asc", "x"] = "desc"
    title: str | None = Field(default=None, max_length=120)
    filters: list[Filter] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _check(self):
        if self.chart_type == "scatter" and not self.y_column:
            raise ValueError("A scatter chart needs a Y-axis column.")
        if self.y_column is None and self.aggregation != "count":
            raise ValueError("Pick a Y-axis column, or use the count aggregation.")
        if self.chart_type == "pie" and self.group_column:
            raise ValueError("Pie charts can't use a grouping column.")
        return self


class ChartPreviewRequest(BaseModel):
    dataset_id: int
    sheet_id: int | None = None
    config: ChartConfig


class ChartPreviewResponse(BaseModel):
    config: dict[str, Any]
    data: dict[str, Any]
    recommended_types: list[dict[str, str]]
    notes: list[str] = []


class SaveChartRequest(BaseModel):
    dataset_id: int
    sheet_id: int | None = None
    title: str = Field(min_length=1, max_length=120)
    config: ChartConfig


class SavedChartOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int | None
    dataset_name: str
    title: str
    chart_configuration: dict[str, Any]
    chart_data: dict[str, Any]
    created_at: UTCDateTime


class RecommendRequest(BaseModel):
    dataset_id: int
    sheet_id: int | None = None
    x_column: str
    y_column: str | None = None
