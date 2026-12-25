"""Deterministic calculation tests: no AI involved."""

import pandas as pd
import pytest
from pydantic import ValidationError

from app.core.errors import AnalysisError
from app.schemas.operations import AnalysisOperation
from app.services.analysis.executor import execute
from app.services.analysis.validator import ColumnNotFound, validate_operation
from app.services.spreadsheet.parser import RawSheet
from app.services.spreadsheet.profiler import column_types, profile_sheet


@pytest.fixture
def ctx():
    raw = pd.DataFrame({
        "Order Date": ["2025-01-05", "2025-01-20", "2025-02-03", "2025-02-14", "2025-03-01", "2025-03-09", "2025-03-10"],
        "Region": ["North", "south", "South", "North", "North", "East", "East"],
        "Product": ["Pen", "Pen", "Desk", "Desk", "Pen", "Lamp", "Lamp"],
        "Sales": ["100", "50", "300", "200", "150", None, "0"],
        "Cost": ["80", "40", "210", "160", "120", "5", "0"],
    }, dtype=object)
    schema, typed = profile_sheet(RawSheet(name="Sheet1", index=0, frame=raw))
    return schema, typed, column_types(schema)


def run(ctx, **kw):
    schema, typed, types = ctx
    op = validate_operation(AnalysisOperation(**kw), schema)
    return execute(op, typed, types)


def test_summary_stats(ctx):
    r = run(ctx, operation="summary_stat", metric="Sales", aggregation="sum")
    assert r["summary"]["Total Sales"] == 800
    assert r["summary"]["Rows used"] == 6
    assert any("left out" in n for n in r["notes"])
    assert run(ctx, operation="summary_stat", metric="Sales", aggregation="mean")["summary"]["Average Sales"] == pytest.approx(800 / 6, abs=1e-6)
    assert run(ctx, operation="summary_stat", metric="Sales", aggregation="median")["summary"]["Median Sales"] == 125
    assert run(ctx, operation="row_count")["summary"]["Rows"] == 7


def test_column_names_are_matched_loosely(ctx):
    r = run(ctx, operation="summary_stat", metric="sales", aggregation="max")
    assert r["summary"]["Maximum Sales"] == 300
    r = run(ctx, operation="time_series", date_column="order_date", metric="Sales")
    assert r["summary"]["Periods"] == 3


def test_group_aggregate_with_share(ctx):
    r = run(ctx, operation="group_aggregate", group_by=["Region"], metric="Sales", aggregation="sum")
    rows = {row[0]: row for row in r["table"]["rows"]}
    assert rows["North"][1] == 450
    assert rows["North"][2] == pytest.approx(56.25)
    assert r["summary"]["Highest group"] == "North"
    assert r["summary"]["Groups"] == 4  # 'south' and 'South' stay separate: the data isn't silently changed
    assert r["chart"]["type"] == "bar"


def test_filters_are_case_insensitive_for_text(ctx):
    r = run(ctx, operation="summary_stat", metric="Sales", filters=[{"column": "Region", "op": "eq", "value": "SOUTH"}])
    assert r["summary"]["Total Sales"] == 350
    r = run(ctx, operation="row_count", filters=[{"column": "Product", "op": "in", "value": ["pen", "lamp"]}])
    assert r["summary"]["Rows"] == 5
    r = run(ctx, operation="row_count", filters=[{"column": "Sales", "op": "gte", "value": "150"}])
    assert r["summary"]["Rows"] == 3


def test_date_filters_cover_whole_periods(ctx):
    r = run(ctx, operation="summary_stat", metric="Sales", filters=[{"column": "Order Date", "op": "between", "value": ["2025-01", "2025-02"]}])
    assert r["summary"]["Total Sales"] == 650
    r = run(ctx, operation="row_count", filters=[{"column": "Order Date", "op": "eq", "value": "2025-03"}])
    assert r["summary"]["Rows"] == 3


def test_no_matching_rows_is_reported(ctx):
    r = run(ctx, operation="row_count", filters=[{"column": "Region", "op": "eq", "value": "Mars"}])
    assert r["summary"]["Rows"] == 0
    assert any("No rows match" in n for n in r["notes"])


def test_time_series_and_period_comparison(ctx):
    r = run(ctx, operation="time_series", date_column="Order Date", metric="Sales", granularity="month")
    assert [row[0] for row in r["table"]["rows"]] == ["2025-01", "2025-02", "2025-03"]
    assert [row[1] for row in r["table"]["rows"]] == [150, 500, 150]
    assert any("may be incomplete" in n for n in r["notes"])  # data ends 10 March

    r = run(ctx, operation="compare_periods", date_column="Order Date", metric="Sales")
    s = r["summary"]
    assert s["Total Sales in 2025-02"] == 500 and s["Total Sales in 2025-03"] == 150
    assert s["Change"] == -350 and s["Change (%)"] == -70.0

    r = run(ctx, operation="compare_periods", date_column="Order Date", metric="Sales", periods=["2025-01", "2025-02"])
    assert r["summary"]["Change (%)"] == pytest.approx(233.33, abs=0.01)


def test_trend_by_group_declining(ctx):
    r = run(ctx, operation="trend_by_group", date_column="Order Date", metric="Sales", group_by=["Product"], direction="declining")
    names = [row[0] for row in r["table"]["rows"]]
    assert names == ["Desk"]  # Desk 500 -> 0; Pen 0 -> 150 grew
    assert r["summary"]["Groups that declined"] == 1


def test_ratio_and_division_by_zero(ctx):
    r = run(ctx, operation="ratio", numerator="Cost", denominator="Sales", group_by=["Product"])
    rows = {row[0]: row for row in r["table"]["rows"]}
    assert rows["Pen"][3] == pytest.approx(80.0)
    assert rows["Lamp"][3] is None  # sales total is 0 after dropping the empty row
    assert any("total 'Sales' of 0" in n for n in r["notes"])


def test_top_n_records_and_distribution(ctx):
    r = run(ctx, operation="top_n", metric="Sales", limit=2, columns=["Product"])
    assert [row[-1] for row in r["table"]["rows"]] == [300, 200]
    assert r["table"]["rows"][0][0] == 4  # spreadsheet row number (header is row 1)
    r = run(ctx, operation="distribution", metric="Product")
    assert r["summary"]["Most common"] == "Pen"
    r = run(ctx, operation="distribution", metric="Sales")
    assert r["summary"]["Maximum"] == 300


def test_correlation(ctx):
    r = run(ctx, operation="correlation", columns=["Sales", "Cost"])
    key = next(k for k in r["summary"] if k.startswith("Correlation"))
    assert r["summary"][key] > 0.9
    assert r["chart"]["type"] == "scatter"


def test_unknown_column_is_rejected_with_suggestion(ctx):
    schema = ctx[0]
    with pytest.raises(ColumnNotFound) as exc:
        validate_operation(AnalysisOperation(operation="summary_stat", metric="Salez"), schema)
    assert "Did you mean 'Sales'" in exc.value.message
    with pytest.raises(ColumnNotFound):
        validate_operation(AnalysisOperation(operation="summary_stat", metric="marketing_spend"), schema)


def test_wrong_column_type_is_rejected(ctx):
    schema = ctx[0]
    with pytest.raises(AnalysisError, match="category column"):
        validate_operation(AnalysisOperation(operation="summary_stat", metric="Region", aggregation="sum"), schema)
    with pytest.raises(AnalysisError, match="date"):
        validate_operation(AnalysisOperation(operation="time_series", date_column="Region", metric="Sales"), schema)
    with pytest.raises(AnalysisError, match="isn't a number"):
        validate_operation(AnalysisOperation(operation="row_count", filters=[{"column": "Sales", "op": "gt", "value": "lots"}]), schema)


def test_operation_schema_rejects_bad_shapes():
    with pytest.raises(ValidationError):
        AnalysisOperation(operation="drop_table")
    with pytest.raises(ValidationError):
        AnalysisOperation(operation="summary_stat", metric="a", code="import os")  # extra fields forbidden
    with pytest.raises(ValidationError):
        AnalysisOperation(operation="group_aggregate", metric="a")  # needs group_by
    with pytest.raises(ValidationError):
        AnalysisOperation(operation="summary_stat", metric="a", limit=10_000)
    with pytest.raises(ValidationError):
        AnalysisOperation(operation="row_count", filters=[{"column": "a", "op": "between", "value": 5}])
    with pytest.raises(ValidationError):
        AnalysisOperation(operation="correlation", columns=["a"])
