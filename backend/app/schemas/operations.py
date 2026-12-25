"""The controlled analysis language.

The LLM never writes code. It can only produce an `AnalysisOperation`, which is
validated here (shape and allowed values) and again in
`services.analysis.validator` (against the real columns of the dataset) before
the Pandas executor runs it.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Aggregation = Literal["sum", "mean", "median", "min", "max", "count", "nunique", "std"]
FilterOp = Literal["eq", "ne", "gt", "gte", "lt", "lte", "in", "not_in", "contains", "between", "is_null", "not_null"]
Granularity = Literal["day", "week", "month", "quarter", "year"]
ChartType = Literal["bar", "line", "pie", "area", "scatter", "none"]
OperationType = Literal[
    "row_count",        # how many rows (after filters)
    "summary_stat",     # one number: sum/mean/... of a column
    "group_aggregate",  # metric aggregated per group, with share of total
    "top_n",            # top/bottom groups or records
    "filter_rows",      # list matching records
    "time_series",      # metric over time
    "compare_periods",  # latest period vs previous (or two named periods)
    "trend_by_group",   # which groups grew / declined between periods
    "distribution",     # histogram or value counts
    "correlation",      # Pearson correlation between numeric columns
    "ratio",            # sum(numerator) / sum(denominator), e.g. profit margin
    "data_quality",     # missing values, duplicates, unusual records
    "overview",         # general summary of the dataset
]

OPERATION_DESCRIPTIONS: dict[str, str] = {
    "row_count": "Count rows, optionally after filters. Fields: filters.",
    "summary_stat": "Single aggregated value of one column. Fields: metric, aggregation, filters.",
    "group_aggregate": "Aggregate a metric per group, sorted. Fields: group_by (1-2 columns), metric, aggregation, sort, limit, filters. Use aggregation=count with no metric to count rows per group.",
    "top_n": "Top or bottom N. With group_by: groups ranked by aggregated metric. Without group_by: individual records ranked by metric, showing `columns`. Fields: metric, aggregation, group_by, sort, limit, columns, filters.",
    "filter_rows": "Return records matching filters. Fields: filters, columns, limit, metric (optional sort column), sort.",
    "time_series": "Metric over time. Fields: date_column, granularity, metric, aggregation, group_by (optional, max 1), filters.",
    "compare_periods": "Compare a metric between two periods. Defaults to the latest period in the data vs the one before it. Fields: date_column, granularity, metric, aggregation, periods (optional, two labels like '2025-05' or '2025-Q1' or '2025'), group_by (optional), filters.",
    "trend_by_group": "Change per group between the latest two periods. Fields: date_column, granularity, metric, aggregation, group_by (1 column), direction (declining|growing|all), limit, filters.",
    "distribution": "Distribution of one column (histogram for numbers, frequencies for categories). Fields: metric (the column), limit, filters.",
    "correlation": "Pearson correlation between numeric columns. Fields: columns (2-10 numeric columns).",
    "ratio": "sum(numerator)/sum(denominator) as a percentage, overall or per group. Fields: numerator, denominator, group_by (optional), sort, limit, filters.",
    "data_quality": "Missing values, duplicates, invalid values and outliers. No other fields needed.",
    "overview": "General dataset summary: size, numeric column statistics, date range, notable patterns. No other fields needed.",
}

Scalar = str | int | float | bool | None


class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: str = Field(min_length=1, max_length=255)
    op: FilterOp
    value: Scalar | list[Scalar] = None

    @model_validator(mode="after")
    def _check_value(self):
        if self.op in ("is_null", "not_null"):
            self.value = None
        elif self.op in ("in", "not_in"):
            if not isinstance(self.value, list) or not 1 <= len(self.value) <= 50:
                raise ValueError(f"Filter '{self.op}' needs a list of 1 to 50 values.")
        elif self.op == "between":
            if not isinstance(self.value, list) or len(self.value) != 2:
                raise ValueError("Filter 'between' needs exactly two values: [low, high].")
        else:
            if isinstance(self.value, list) or self.value is None:
                raise ValueError(f"Filter '{self.op}' needs a single value.")
        return self


class ChartSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: ChartType = "none"
    title: str | None = Field(default=None, max_length=120)


class AnalysisOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: OperationType
    metric: str | None = Field(default=None, max_length=255)
    aggregation: Aggregation = "sum"
    group_by: list[str] = Field(default_factory=list, max_length=2)
    filters: list[Filter] = Field(default_factory=list, max_length=10)
    date_column: str | None = Field(default=None, max_length=255)
    granularity: Granularity = "month"
    periods: list[str] = Field(default_factory=list, max_length=2)
    sort: Literal["desc", "asc"] = "desc"
    limit: int = Field(default=10, ge=1, le=100)
    columns: list[str] = Field(default_factory=list, max_length=20)
    numerator: str | None = Field(default=None, max_length=255)
    denominator: str | None = Field(default=None, max_length=255)
    direction: Literal["declining", "growing", "all"] = "all"
    chart: ChartSuggestion | None = None

    @field_validator("group_by", "columns", "periods", mode="before")
    @classmethod
    def _none_to_list(cls, value: Any):
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return value

    @field_validator("periods")
    @classmethod
    def _periods_shape(cls, value: list[str]):
        if value and len(value) != 2:
            raise ValueError("periods must contain exactly two period labels, or be empty.")
        return value

    @model_validator(mode="after")
    def _required_fields(self):
        op = self.operation
        needs_metric = {"summary_stat", "distribution"}
        if op in needs_metric and not self.metric and not (op == "summary_stat" and self.aggregation == "count"):
            raise ValueError(f"Operation '{op}' needs a metric column.")
        if op == "group_aggregate" and not self.group_by:
            raise ValueError("Operation 'group_aggregate' needs at least one group_by column.")
        if op in ("group_aggregate", "top_n", "time_series", "compare_periods", "trend_by_group"):
            if not self.metric and self.aggregation != "count":
                raise ValueError(f"Operation '{op}' needs a metric column unless aggregation is 'count'.")
        if op in ("time_series", "compare_periods", "trend_by_group") and not self.date_column:
            raise ValueError(f"Operation '{op}' needs a date_column.")
        if op == "time_series" and len(self.group_by) > 1:
            raise ValueError("time_series supports at most one group_by column.")
        if op == "trend_by_group" and len(self.group_by) != 1:
            raise ValueError("trend_by_group needs exactly one group_by column.")
        if op == "correlation" and not 2 <= len(self.columns) <= 10:
            raise ValueError("correlation needs between 2 and 10 numeric columns.")
        if op == "ratio" and not (self.numerator and self.denominator):
            raise ValueError("ratio needs both a numerator and a denominator column.")
        return self


class IntentResponse(BaseModel):
    """What the LLM returns when interpreting a question."""

    model_config = ConfigDict(extra="ignore")

    status: Literal["ok", "clarify", "unanswerable"]
    title: str | None = Field(default=None, max_length=160)
    operation: AnalysisOperation | None = None
    clarification_question: str | None = Field(default=None, max_length=600)
    reason: str | None = Field(default=None, max_length=800)
    missing: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _consistent(self):
        if self.status == "ok" and self.operation is None:
            raise ValueError("status 'ok' requires an operation.")
        if self.status == "clarify" and not self.clarification_question:
            raise ValueError("status 'clarify' requires clarification_question.")
        if self.status == "unanswerable" and not self.reason:
            raise ValueError("status 'unanswerable' requires a reason.")
        return self


class Explanation(BaseModel):
    """What the LLM returns when explaining computed results."""

    model_config = ConfigDict(extra="ignore")

    answer: str = Field(min_length=1, max_length=2000)
    findings: list[str] = Field(default_factory=list, max_length=8)
    possible_explanations: list[str] = Field(default_factory=list, max_length=5)
    recommendations: list[str] = Field(default_factory=list, max_length=5)
    limitations: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("findings", "possible_explanations", "recommendations", "limitations", mode="before")
    @classmethod
    def _clean_lists(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return [str(v)[:500] for v in value if str(v).strip()]
