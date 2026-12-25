"""Turn a chart configuration into a validated operation and chart data."""

import pandas as pd

from app.core.errors import AnalysisError
from app.models import Dataset, DatasetSheet
from app.schemas.chart import ChartConfig
from app.schemas.operations import AnalysisOperation
from app.services.analysis.executor import execute
from app.services.analysis.validator import ColumnResolver, validate_operation
from app.services.spreadsheet.loader import load_typed
from app.services.spreadsheet.profiler import column_types
from app.utils.serialization import to_jsonable

MAX_POINTS = 1000


def recommend_chart_types(schema: dict, x: str, y: str | None) -> list[dict]:
    r = ColumnResolver(schema)
    x = r.resolve(x, "x axis")
    y = r.resolve(y, "y axis") if y else None
    xt = r.dtype(x)
    yt = r.dtype(y) if y else None
    recs = []
    if xt == "date":
        recs += [{"type": "line", "reason": "Line charts show change over time."},
                 {"type": "area", "reason": "Area charts show volume over time."},
                 {"type": "bar", "reason": "Bars compare individual periods."}]
    elif xt == "number" and yt == "number":
        recs += [{"type": "scatter", "reason": "Scatter plots show how two numeric columns relate."}]
    else:
        col = next(c for c in schema["columns"] if c["name"] == x)
        uniq = col.get("unique") or 0
        recs.append({"type": "bar", "reason": "Bar charts compare values across categories."})
        if 2 <= uniq <= 8:
            recs.append({"type": "pie", "reason": f"'{x}' has {uniq} values, few enough for a pie chart of shares."})
        if xt == "number":
            recs.append({"type": "line", "reason": "A line can show a numeric sequence."})
    return recs


def build_chart(config: ChartConfig, dataset: Dataset, sheet: DatasetSheet) -> tuple[dict, list[str]]:
    schema = sheet.schema_metadata
    types = column_types(schema)
    r = ColumnResolver(schema)
    x = r.resolve(config.x_column, "x axis")
    y = r.resolve(config.y_column, "y axis") if config.y_column else None
    group = r.resolve(config.group_column, "group") if config.group_column else None
    df = load_typed(dataset, sheet)

    if config.chart_type == "scatter":
        if types[x] != "number" or types[y] != "number":
            raise AnalysisError("Scatter charts need numeric columns on both axes.", code="invalid_chart")
        op = validate_operation(AnalysisOperation(operation="filter_rows", filters=config.filters, limit=1), schema)
        from app.services.analysis.executor import Ctx, apply_filters
        ctx = Ctx(df=df, types=types, op=op)
        sub = apply_filters(ctx)
        cols = [x, y] + ([group] if group else [])
        pts = sub[cols].dropna(subset=[x, y])
        notes = []
        if len(pts) > MAX_POINTS:
            pts = pts.sample(MAX_POINTS, random_state=0)
            notes.append(f"Showing a random sample of {MAX_POINTS:,} of the matching points.")
        data = [{k: to_jsonable(v) for k, v in row.items()} for row in pts.to_dict(orient="records")]
        return {"type": "scatter", "x_key": x, "y_keys": [y], "group_key": group, "data": data, "x_label": x, "y_label": y}, notes

    if types[x] == "date":
        op = AnalysisOperation(operation="time_series", date_column=x, metric=y, aggregation=config.aggregation,
                               granularity=config.granularity, group_by=[group] if group else [], filters=config.filters)
    else:
        op = AnalysisOperation(operation="group_aggregate", group_by=[x], metric=y, aggregation=config.aggregation,
                               limit=config.limit if not group else 100, sort="asc" if config.sort == "asc" else "desc", filters=config.filters)
    op = validate_operation(op, schema)
    result = execute(op, df, types)
    chart = result.get("chart")
    notes = list(result.get("notes") or [])
    if not chart or not chart["data"]:
        raise AnalysisError("There is no data to plot with these settings.", code="empty_chart")

    if group and types[x] != "date":
        # Pivot to one series per group value.
        sub = df[[x, group] + ([y] if y else [])].copy()
        for c in (x, group):
            sub[c] = sub[c].astype("object").where(sub[c].notna(), "(blank)").astype(str)
        if y:
            sub = sub.dropna(subset=[y])
            pivot = sub.groupby([x, group])[y].agg(config.aggregation).unstack(group)
        else:
            pivot = sub.groupby([x, group]).size().unstack(group)
        totals = pivot.sum(axis=1).sort_values(ascending=(config.sort == "asc"))
        pivot = pivot.loc[totals.index[: config.limit]]
        series = list(pivot.sum(axis=0).sort_values(ascending=False).index[:8])
        if pivot.shape[1] > 8:
            notes.append(f"Showing the 8 largest of {pivot.shape[1]} '{group}' values.")
        pivot = pivot[series].reset_index()
        chart = {"type": config.chart_type, "x_key": x, "y_keys": [str(s) for s in series], "data": [
            {str(k): to_jsonable(v) for k, v in row.items()} for row in pivot.to_dict(orient="records")],
            "x_label": x, "y_label": chart.get("y_label")}
    else:
        chart["type"] = config.chart_type
        if config.sort == "x" and types[x] != "date":
            chart["data"] = sorted(chart["data"], key=lambda d: (str(d.get(chart["x_key"]))))
    if config.chart_type == "pie" and len(chart["data"]) > 12:
        notes.append("Pie charts get hard to read with many slices. Consider a bar chart.")
    chart["calculation"] = result.get("calculation")
    return chart, notes


def frame_from_chart(chart: dict) -> pd.DataFrame:
    return pd.DataFrame(chart.get("data") or [])
