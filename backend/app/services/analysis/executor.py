"""Execute validated AnalysisOperations with Pandas.

This is the only place numbers are calculated. Every function returns a result
dict with the same shape:

    summary      key figures (label -> value)
    table        {"columns": [...], "rows": [[...]], "total_rows": n, "truncated": bool}
    chart        chart spec built from the computed data, or None
    calculation  plain-language list of the steps taken
    notes        caveats (ignored rows, partial periods, division by zero, ...)
    rows_used    number of rows the calculation was based on
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.core.errors import AnalysisError
from app.schemas.operations import AnalysisOperation, Filter
from app.utils.serialization import frame_to_rows, to_jsonable

MAX_TABLE_ROWS = 200
MAX_SCATTER_POINTS = 500
BLANK = "(blank)"

AGG_LABEL = {
    "sum": "total", "mean": "average", "median": "median", "min": "minimum", "max": "maximum",
    "count": "count", "nunique": "number of distinct values", "std": "standard deviation",
}
FREQ = {"day": "D", "week": "W-MON", "month": "M", "quarter": "Q", "year": "Y"}


@dataclass
class Ctx:
    df: pd.DataFrame
    types: dict[str, str]
    op: AnalysisOperation
    quality_report: dict | None = None
    identifiers: set = field(default_factory=set)
    steps: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def fmt(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "n/a"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    if isinstance(v, (float, np.floating)):
        f = float(v)
        if f.is_integer() and abs(f) >= 1:
            return f"{int(f):,}"
        return f"{f:,.2f}"
    return str(v)


def value_label(op: AnalysisOperation, metric: str | None = None) -> str:
    metric = metric if metric is not None else op.metric
    if op.aggregation == "count" and not metric:
        return "row count"
    return f"{AGG_LABEL[op.aggregation]} {metric}"


# --------------------------------------------------------------------------- filters


def _date_bound(value, upper: bool) -> pd.Timestamp:
    text = str(value).strip()
    ts = pd.Timestamp(text)
    if upper:
        if len(text) == 4 and text.isdigit():
            return ts + pd.offsets.YearEnd(0) + pd.Timedelta(hours=23, minutes=59, seconds=59)
        if len(text) == 7 and text[4] in "-/":
            return ts + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23, minutes=59, seconds=59)
        if ts == ts.normalize():
            return ts + pd.Timedelta(hours=23, minutes=59, seconds=59)
    return ts


def _norm_str(v) -> str:
    return " ".join(str(v).split()).lower()


def _filter_mask(s: pd.Series, f: Filter, dtype: str) -> tuple[pd.Series, str]:
    op, val = f.op, f.value
    col = f.column
    if op == "is_null":
        return s.isna(), f"'{col}' is empty"
    if op == "not_null":
        return s.notna(), f"'{col}' is not empty"

    if dtype == "number":
        conv = (lambda v: float(str(v).replace(",", "")))
    elif dtype == "date":
        conv = None
    elif dtype == "boolean":
        conv = (lambda v: str(v).strip().lower() in ("true", "yes", "1", "y", "t"))
    else:
        conv = _norm_str

    if dtype == "date":
        try:
            if op == "between":
                lo, hi = _date_bound(val[0], False), _date_bound(val[1], True)
                return s.between(lo, hi), f"'{col}' is between {val[0]} and {val[1]}"
            if op in ("gt", "lte"):
                bound = _date_bound(val, True)
            elif op in ("in", "not_in"):
                bound = None
            else:
                bound = _date_bound(val, False)
        except (ValueError, TypeError) as exc:
            raise AnalysisError(f"'{val}' isn't a date that can be used to filter '{col}'.", code="invalid_filter") from exc
        if op == "eq":
            text = str(val).strip()
            hi = _date_bound(text, True)
            return s.between(bound, hi), f"'{col}' is {text}"
        if op == "ne":
            hi = _date_bound(str(val), True)
            return ~s.between(bound, hi), f"'{col}' is not {val}"
        if op in ("in", "not_in"):
            mask = pd.Series(False, index=s.index)
            for v in val:
                mask |= s.between(_date_bound(v, False), _date_bound(v, True))
            return (mask if op == "in" else ~mask), f"'{col}' {'is' if op == 'in' else 'is not'} one of {', '.join(map(str, val))}"
        ops = {"gt": s > bound, "gte": s >= bound, "lt": s < bound, "lte": s <= bound}
        words = {"gt": "after", "gte": "on or after", "lt": "before", "lte": "on or before"}
        return ops[op], f"'{col}' is {words[op]} {val}"

    if dtype in ("category", "text"):
        target = s.map(lambda v: _norm_str(v) if v is not None and not (isinstance(v, float) and np.isnan(v)) else None)
    else:
        target = s

    if op == "contains":
        needle = _norm_str(val)
        return target.fillna("").astype(str).str.contains(needle, regex=False), f"'{col}' contains '{val}'"
    if op in ("in", "not_in"):
        values = [conv(v) for v in val]
        mask = target.isin(values)
        return (mask if op == "in" else ~mask & s.notna()), f"'{col}' {'is' if op == 'in' else 'is not'} one of {', '.join(map(str, val))}"
    if op == "between":
        lo, hi = conv(val[0]), conv(val[1])
        return target.between(lo, hi), f"'{col}' is between {fmt(lo)} and {fmt(hi)}"
    v = conv(val)
    words = {"eq": "is", "ne": "is not", "gt": "is greater than", "gte": "is at least", "lt": "is less than", "lte": "is at most"}
    ops = {"eq": target == v, "ne": (target != v) & s.notna(), "gt": target > v, "gte": target >= v, "lt": target < v, "lte": target <= v}
    shown = val if dtype in ("category", "text") else fmt(v)
    return ops[op].fillna(False).astype(bool), f"'{col}' {words[op]} '{shown}'" if dtype in ("category", "text") else f"'{col}' {words[op]} {shown}"


def apply_filters(ctx: Ctx) -> pd.DataFrame:
    df = ctx.df
    ctx.steps.append(f"Started with {len(df):,} rows.")
    for f in ctx.op.filters:
        mask, desc = _filter_mask(df[f.column], f, ctx.types[f.column])
        df = df[mask.fillna(False).astype(bool)]
        ctx.steps.append(f"Kept rows where {desc} ({len(df):,} rows).")
    if ctx.op.filters and len(df) == 0:
        ctx.notes.append("No rows match these filters. Check the filter values against the data.")
    return df


def _drop_missing(ctx: Ctx, df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    cols = [c for c in cols if c]
    if not cols:
        return df
    before = len(df)
    df = df.dropna(subset=cols)
    dropped = before - len(df)
    if dropped:
        ctx.notes.append(f"{dropped:,} row{'s' if dropped != 1 else ''} with no value in {', '.join(repr(c) for c in cols)} {'were' if dropped != 1 else 'was'} left out.")
    return df


def _agg(series: pd.Series | None, how: str, n_rows: int):
    if series is None:
        return n_rows
    if how == "count":
        return int(series.count())
    if how == "nunique":
        return int(series.nunique())
    if series.dropna().empty:
        return None
    if how == "std":
        return float(series.std()) if series.count() > 1 else None
    result = getattr(series, how)()
    return result


def _group_labels(frame: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = frame.copy()
    for c in cols:
        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].dt.strftime("%Y-%m-%d")
        out[c] = out[c].astype("object").where(out[c].notna(), BLANK).astype(str)
    return out


def _grouped(df: pd.DataFrame, group_by: list[str], metric: str | None, how: str) -> pd.DataFrame:
    labeled = _group_labels(df, group_by)
    if metric is None:
        res = labeled.groupby(group_by, sort=False).size().rename("value").reset_index()
    else:
        g = labeled.groupby(group_by, sort=False)[metric]
        res = g.agg(how).rename("value").reset_index()
    return res


def _table(df: pd.DataFrame, total_rows: int | None = None) -> dict:
    total = len(df) if total_rows is None else total_rows
    shown = df.head(MAX_TABLE_ROWS)
    return {
        "columns": [str(c) for c in shown.columns],
        "rows": frame_to_rows(shown),
        "total_rows": int(total),
        "truncated": bool(len(shown) < total),
    }


def _chart(type_, data_frame: pd.DataFrame, x_key: str, y_keys: list[str], x_label=None, y_label=None) -> dict:
    records = [{str(k): to_jsonable(v) for k, v in row.items()} for row in data_frame.to_dict(orient="records")]
    return {"type": type_, "x_key": x_key, "y_keys": y_keys, "data": records, "x_label": x_label or x_key, "y_label": y_label or ", ".join(y_keys)}


def _period_series(dates: pd.Series, granularity: str) -> pd.Series:
    return dates.dt.to_period(FREQ[granularity])


def period_label(p: pd.Period, granularity: str) -> str:
    if granularity == "quarter":
        return f"{p.year}-Q{p.quarter}"
    if granularity == "year":
        return str(p.year)
    if granularity == "month":
        return p.strftime("%Y-%m")
    return p.start_time.strftime("%Y-%m-%d")


def _parse_period(label: str, granularity: str) -> pd.Period:
    text = str(label).strip().upper().replace(" ", "")
    text = text.replace("-Q", "Q")
    try:
        return pd.Period(text, freq=FREQ[granularity])
    except (ValueError, TypeError) as exc:
        raise AnalysisError(f"'{label}' isn't a valid {granularity} period.", code="invalid_period") from exc


def _partial_period_note(ctx: Ctx, dates: pd.Series, last: pd.Period, granularity: str) -> None:
    max_date = dates.max()
    if pd.isna(max_date):
        return
    if max_date.normalize() < last.end_time.normalize():
        ctx.notes.append(
            f"The latest {granularity} in the data ({period_label(last, granularity)}) only has records up to "
            f"{max_date.strftime('%Y-%m-%d')}, so it may be incomplete."
        )


def _chart_type(ctx: Ctx, default: str, allowed: set[str]) -> str:
    suggestion = ctx.op.chart.type if ctx.op.chart else None
    if suggestion and suggestion in allowed:
        return suggestion
    return default


# --------------------------------------------------------------------------- operations


def op_row_count(ctx: Ctx) -> dict:
    df = apply_filters(ctx)
    total = len(ctx.df)
    ctx.steps.append(f"Counted {len(df):,} rows.")
    summary = {"Rows": len(df)}
    if ctx.op.filters:
        summary["Rows in dataset"] = total
        summary["Share of rows (%)"] = round(100 * len(df) / total, 2) if total else None
    return {"summary": summary, "table": None, "chart": None, "rows_used": len(df)}


def op_summary_stat(ctx: Ctx) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    if op.metric is None:
        ctx.steps.append(f"Counted {len(df):,} rows.")
        return {"summary": {"Rows": len(df)}, "table": None, "chart": None, "rows_used": len(df)}
    if op.aggregation not in ("count", "nunique"):
        df = _drop_missing(ctx, df, [op.metric])
    value = _agg(df[op.metric], op.aggregation, len(df))
    label = value_label(op)
    ctx.steps.append(f"Calculated the {AGG_LABEL[op.aggregation]} of '{op.metric}' over {len(df):,} rows.")
    summary = {label[0].upper() + label[1:]: to_jsonable(value), "Rows used": len(df)}
    return {"summary": summary, "table": None, "chart": None, "rows_used": len(df)}


def op_group_aggregate(ctx: Ctx, *, ranking: bool = False) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    if op.metric and op.aggregation not in ("count", "nunique"):
        df = _drop_missing(ctx, df, [op.metric])
    if df.empty:
        return {"summary": {"Groups": 0}, "table": None, "chart": None, "rows_used": 0}
    res = _grouped(df, op.group_by, op.metric, op.aggregation)
    res = res.dropna(subset=["value"])
    n_groups = len(res)
    label = value_label(op)
    ctx.steps.append(
        f"Grouped by {', '.join(repr(c) for c in op.group_by)} ({n_groups:,} groups) and calculated the {AGG_LABEL[op.aggregation]}"
        + (f" of '{op.metric}'." if op.metric else " of rows.")
    )
    share_ok = op.aggregation in ("sum", "count") and (res["value"] >= 0).all() and res["value"].sum() > 0
    grand_total = float(res["value"].sum()) if share_ok else None
    if share_ok:
        res["share_pct"] = (100 * res["value"] / grand_total).round(2)
    res = res.sort_values("value", ascending=(op.sort == "asc"), kind="mergesort").reset_index(drop=True)
    shown = res.head(op.limit)
    word = "lowest" if op.sort == "asc" else "highest"
    if n_groups > op.limit:
        ctx.steps.append(f"Sorted {word} first and kept the top {op.limit}.")
    else:
        ctx.steps.append(f"Sorted {word} first.")

    key_col = " / ".join(op.group_by)
    display = shown.copy()
    if len(op.group_by) > 1:
        display.insert(0, key_col, display[op.group_by].agg(" / ".join, axis=1))
        display = display.drop(columns=op.group_by)
    display = display.rename(columns={"value": label, "share_pct": "share of total (%)"})
    first = shown.iloc[0]
    first_label = " / ".join(str(first[c]) for c in op.group_by)
    summary = {
        f"{'Lowest' if op.sort == 'asc' else 'Highest'} group": first_label,
        f"{label[0].upper() + label[1:]} ({first_label})": to_jsonable(first["value"]),
        "Groups": n_groups,
    }
    if share_ok:
        summary[f"Share of total for {first_label} (%)"] = to_jsonable(first["share_pct"])
        summary["Total across all groups"] = to_jsonable(grand_total)
    chart_df = display[[key_col, label]]
    default = "pie" if (share_ok and len(display) <= 6 and not ranking and op.chart and op.chart.type == "pie") else "bar"
    chart = _chart(_chart_type(ctx, default, {"bar", "pie"}), chart_df, key_col, [label])
    return {"summary": summary, "table": _table(display, n_groups), "chart": chart, "rows_used": len(df)}


def op_top_n(ctx: Ctx) -> dict:
    op = ctx.op
    if op.group_by:
        return op_group_aggregate(ctx, ranking=True)
    if not op.metric:
        raise AnalysisError("Ranking records needs a numeric column to rank by.")
    df = apply_filters(ctx)
    df = _drop_missing(ctx, df, [op.metric])
    ordered = df.sort_values(op.metric, ascending=(op.sort == "asc"), kind="mergesort")
    shown = ordered.head(op.limit)
    cols = [c for c in (op.columns or []) if c != op.metric]
    if not cols:
        cols = [c for c in df.columns if c != op.metric and ctx.types.get(c) in ("category", "text", "date")][:4]
    display = shown[cols + [op.metric]].copy()
    display.insert(0, "row", [int(i) + 2 for i in shown.index])
    word = "lowest" if op.sort == "asc" else "highest"
    ctx.steps.append(f"Sorted {len(df):,} rows by '{op.metric}' ({word} first) and kept the first {len(shown)}.")
    summary = {}
    if len(shown):
        summary[f"{word.capitalize()} {op.metric}"] = to_jsonable(shown.iloc[0][op.metric])
        summary["Spreadsheet row"] = int(shown.index[0]) + 2
    summary["Rows considered"] = len(df)
    chart = None
    if cols and len(display) > 1:
        label_col = cols[0]
        chart_df = display[[label_col, op.metric]].copy()
        chart_df[label_col] = chart_df[label_col].astype(str)
        chart = _chart("bar", chart_df, label_col, [op.metric])
    return {"summary": summary, "table": _table(display, len(display)), "chart": chart, "rows_used": len(df)}


def op_filter_rows(ctx: Ctx) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    if op.metric:
        df = df.sort_values(op.metric, ascending=(op.sort == "asc"), kind="mergesort", na_position="last")
        ctx.steps.append(f"Sorted by '{op.metric}'.")
    cols = op.columns or list(df.columns)
    display = df[cols].head(op.limit).copy()
    display.insert(0, "row", [int(i) + 2 for i in display.index])
    summary = {"Matching rows": len(df), "Rows in dataset": len(ctx.df)}
    if len(df) > op.limit:
        ctx.steps.append(f"Showing the first {op.limit} of {len(df):,} matching rows.")
    return {"summary": summary, "table": _table(display, len(df)), "chart": None, "rows_used": len(df)}


def op_time_series(ctx: Ctx) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    df = _drop_missing(ctx, df, [op.date_column] + ([op.metric] if op.metric and op.aggregation not in ("count", "nunique") else []))
    if df.empty:
        return {"summary": {"Periods": 0}, "table": None, "chart": None, "rows_used": 0}
    periods = _period_series(df[op.date_column], op.granularity)
    work = df.assign(_period=periods)
    label = value_label(op)
    if op.group_by:
        gcol = op.group_by[0]
        work = _group_labels(work, [gcol])
        series_vals = work.groupby(["_period", gcol])[op.metric].agg(op.aggregation) if op.metric else work.groupby(["_period", gcol]).size()
        totals = series_vals.groupby(level=1).sum().sort_values(ascending=False)
        top_groups = list(totals.index[:6])
        if len(totals) > 6:
            ctx.notes.append(f"Showing the 6 largest of {len(totals)} groups in '{gcol}'.")
        wide = series_vals.unstack(gcol)[top_groups]
        fill = 0 if op.aggregation in ("sum", "count") else np.nan
        full_index = pd.period_range(wide.index.min(), wide.index.max(), freq=FREQ[op.granularity])
        wide = wide.reindex(full_index).fillna(fill) if fill == 0 else wide.reindex(full_index)
        table = wide.reset_index().rename(columns={"index": "period"})
        table.columns = ["period"] + [str(c) for c in top_groups]
        table["period"] = [period_label(p, op.granularity) for p in full_index]
        ctx.steps.append(f"Grouped rows by {op.granularity} of '{op.date_column}' and by '{gcol}', then calculated the {AGG_LABEL[op.aggregation]}" + (f" of '{op.metric}'." if op.metric else " of rows."))
        summary = {"Periods": len(table), "Groups shown": len(top_groups)}
        chart = _chart(_chart_type(ctx, "line", {"line", "area", "bar"}), table, "period", [str(c) for c in top_groups], y_label=label)
        _partial_period_note(ctx, df[op.date_column], full_index[-1], op.granularity)
        return {"summary": summary, "table": _table(table), "chart": chart, "rows_used": len(df)}

    if op.metric:
        s = work.groupby("_period")[op.metric].agg(op.aggregation)
    else:
        s = work.groupby("_period").size()
    full_index = pd.period_range(s.index.min(), s.index.max(), freq=FREQ[op.granularity])
    if op.aggregation in ("sum", "count"):
        missing = len(full_index) - len(s)
        s = s.reindex(full_index, fill_value=0)
        if missing:
            ctx.notes.append(f"{missing} {op.granularity}(s) had no records and are shown as 0.")
    else:
        s = s.reindex(full_index)
    table = pd.DataFrame({"period": [period_label(p, op.granularity) for p in s.index], label: s.values})
    ctx.steps.append(f"Grouped rows by {op.granularity} of '{op.date_column}' ({len(table)} periods) and calculated the {AGG_LABEL[op.aggregation]}" + (f" of '{op.metric}'." if op.metric else " of rows."))
    valid = s.dropna()
    summary = {"Periods": len(table)}
    if not valid.empty:
        first_p, last_p = valid.index[0], valid.index[-1]
        summary[f"First period ({period_label(first_p, op.granularity)})"] = to_jsonable(valid.iloc[0])
        summary[f"Last period ({period_label(last_p, op.granularity)})"] = to_jsonable(valid.iloc[-1])
        if valid.iloc[0] not in (0, None):
            summary["Change from first to last period (%)"] = round(100 * (valid.iloc[-1] - valid.iloc[0]) / abs(valid.iloc[0]), 2)
        summary[f"Highest period ({period_label(valid.idxmax(), op.granularity)})"] = to_jsonable(valid.max())
        summary[f"Lowest period ({period_label(valid.idxmin(), op.granularity)})"] = to_jsonable(valid.min())
        if len(valid) >= 3:
            x = np.arange(len(valid))
            slope = float(np.polyfit(x, valid.values.astype(float), 1)[0])
            summary[f"Average change per {op.granularity} (trend line)"] = round(slope, 2)
    _partial_period_note(ctx, df[op.date_column], full_index[-1], op.granularity)
    chart = _chart(_chart_type(ctx, "line", {"line", "area", "bar"}), table, "period", [label])
    return {"summary": summary, "table": _table(table), "chart": chart, "rows_used": len(df)}


def _two_periods(ctx: Ctx, df: pd.DataFrame) -> tuple[pd.Series, pd.Period, pd.Period]:
    op = ctx.op
    periods = _period_series(df[op.date_column], op.granularity)
    available = sorted(periods.dropna().unique())
    if op.periods:
        a, b = (_parse_period(p, op.granularity) for p in op.periods)
        a, b = sorted([a, b])
        for p in (a, b):
            if p not in set(available):
                ctx.notes.append(f"There are no records for {period_label(p, op.granularity)}.")
    else:
        if len(available) < 2:
            raise AnalysisError(f"The data covers only one {op.granularity}, so there is nothing to compare it with.", code="insufficient_data")
        a, b = available[-2], available[-1]
        _partial_period_note(ctx, df[op.date_column], b, op.granularity)
        ctx.steps.append(f"Compared the latest {op.granularity} in the data ({period_label(b, op.granularity)}) with the one before ({period_label(a, op.granularity)}).")
    return periods, a, b


def _pct_change(prev, cur):
    if prev is None or cur is None or pd.isna(prev) or pd.isna(cur):
        return None
    if prev == 0:
        return None
    return round(100 * (cur - prev) / abs(prev), 2)


def op_compare_periods(ctx: Ctx) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    df = _drop_missing(ctx, df, [op.date_column] + ([op.metric] if op.metric and op.aggregation not in ("count", "nunique") else []))
    if df.empty:
        return {"summary": {}, "table": None, "chart": None, "rows_used": 0}
    periods, a, b = _two_periods(ctx, df)
    la, lb = period_label(a, op.granularity), period_label(b, op.granularity)
    label = value_label(op)
    work = df.assign(_period=periods)
    work = work[work["_period"].isin([a, b])]
    if op.periods:
        ctx.steps.append(f"Kept rows in {la} and {lb} ({len(work):,} rows).")

    def agg_frame(frame):
        return _agg(frame[op.metric] if op.metric else None, op.aggregation, len(frame))

    if op.group_by:
        labeled = _group_labels(work, op.group_by)
        key = op.group_by[0] if len(op.group_by) == 1 else " / ".join(op.group_by)
        if len(op.group_by) > 1:
            labeled[key] = labeled[op.group_by].agg(" / ".join, axis=1)
        rows = []
        for name, grp in labeled.groupby(key, sort=False):
            va = agg_frame(grp[grp["_period"] == a])
            vb = agg_frame(grp[grp["_period"] == b])
            if op.aggregation in ("sum", "count"):
                va = va if va is not None else 0
                vb = vb if vb is not None else 0
            change = (vb - va) if (va is not None and vb is not None) else None
            rows.append({key: name, la: va, lb: vb, "change": change, "change (%)": _pct_change(va, vb)})
        table = pd.DataFrame(rows).sort_values("change", ascending=(op.sort == "asc"), na_position="last").reset_index(drop=True)
        ctx.steps.append(f"Calculated the {AGG_LABEL[op.aggregation]}" + (f" of '{op.metric}'" if op.metric else " of rows") + f" for each '{key}' in both periods.")
        total_a, total_b = agg_frame(work[work["_period"] == a]), agg_frame(work[work["_period"] == b])
        summary = {f"{la} (all groups)": to_jsonable(total_a), f"{lb} (all groups)": to_jsonable(total_b),
                   "Change": to_jsonable(None if total_a is None or total_b is None else total_b - total_a),
                   "Change (%)": _pct_change(total_a, total_b), "Groups": len(table)}
        chart_df = table.head(op.limit)[[key, la, lb]]
        chart = _chart(_chart_type(ctx, "bar", {"bar"}), chart_df, key, [la, lb], y_label=label)
        return {"summary": summary, "table": _table(table.head(op.limit), len(table)), "chart": chart, "rows_used": len(work)}

    va = agg_frame(work[work["_period"] == a])
    vb = agg_frame(work[work["_period"] == b])
    if op.aggregation in ("sum", "count"):
        va = 0 if va is None else va
        vb = 0 if vb is None else vb
    change = None if va is None or vb is None else vb - va
    pct = _pct_change(va, vb)
    if va == 0 and change:
        ctx.notes.append(f"The {AGG_LABEL[op.aggregation]} in {la} was 0, so a percentage change can't be calculated.")
    ctx.steps.append(f"Calculated the {AGG_LABEL[op.aggregation]}" + (f" of '{op.metric}'" if op.metric else " of rows") + " for each period.")
    summary = {f"{label[0].upper() + label[1:]} in {la}": to_jsonable(va), f"{label[0].upper() + label[1:]} in {lb}": to_jsonable(vb),
               "Change": to_jsonable(change), "Change (%)": pct}
    table = pd.DataFrame({"period": [la, lb], label: [va, vb]})
    chart = _chart(_chart_type(ctx, "bar", {"bar"}), table, "period", [label])
    return {"summary": summary, "table": _table(table), "chart": chart, "rows_used": len(work)}


def op_trend_by_group(ctx: Ctx) -> dict:
    op = ctx.op
    result = op_compare_periods(ctx)
    table = result.get("table")
    if not table or not table["rows"]:
        return result
    cols = table["columns"]
    df = pd.DataFrame(table["rows"], columns=cols)
    # Recompute on the full group list (compare_periods truncated to limit).
    full = None
    if table["truncated"]:
        tmp_op = op.model_copy(update={"limit": 100})
        tmp_ctx = Ctx(df=ctx.df, types=ctx.types, op=tmp_op)
        full = op_compare_periods(tmp_ctx)["table"]
        df = pd.DataFrame(full["rows"], columns=full["columns"])
    key = cols[0]
    if op.direction == "declining":
        df = df[df["change"] < 0].sort_values("change", ascending=True)
        ctx.steps.append("Kept groups where the value went down.")
    elif op.direction == "growing":
        df = df[df["change"] > 0].sort_values("change", ascending=False)
        ctx.steps.append("Kept groups where the value went up.")
    else:
        df = df.sort_values("change", ascending=(op.sort == "asc"))
    total_groups = result["summary"].get("Groups", len(df))
    shown = df.head(op.limit)
    summary = {k: v for k, v in result["summary"].items() if k != "Groups"}
    summary["Groups compared"] = total_groups
    if op.direction == "declining":
        summary["Groups that declined"] = len(df)
    elif op.direction == "growing":
        summary["Groups that grew"] = len(df)
    if len(shown):
        first = shown.iloc[0]
        summary[f"Largest change ({first[key]})"] = to_jsonable(first["change"])
    periods = [c for c in cols if c not in (key, "change", "change (%)")]
    chart = _chart("bar", shown[[key, "change"]], key, ["change"]) if len(shown) else None
    result.update({"summary": summary, "table": _table(shown, len(df)), "chart": chart})
    if op.direction != "all" and df.empty:
        ctx.notes.append(f"No group {'declined' if op.direction == 'declining' else 'grew'} between {periods[0]} and {periods[1]}.")
    return result


def op_distribution(ctx: Ctx) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    col = op.metric
    dtype = ctx.types[col]
    s = df[col].dropna()
    missing = len(df) - len(s)
    if missing:
        ctx.notes.append(f"{missing:,} empty value{'s were' if missing != 1 else ' was'} left out.")
    if s.empty:
        return {"summary": {"Values": 0}, "table": None, "chart": None, "rows_used": 0}
    if dtype == "number":
        counts, edges = np.histogram(s.astype(float), bins=min(12, max(4, int(np.sqrt(len(s))))))
        labels = [f"{fmt(edges[i])} to {fmt(edges[i + 1])}" for i in range(len(counts))]
        table = pd.DataFrame({"range": labels, "count": counts})
        ctx.steps.append(f"Split {len(s):,} values of '{col}' into {len(counts)} equal-width ranges and counted each.")
        summary = {"Values": len(s), "Mean": to_jsonable(s.mean()), "Median": to_jsonable(s.median()),
                   "Minimum": to_jsonable(s.min()), "Maximum": to_jsonable(s.max()),
                   "Standard deviation": to_jsonable(s.std()) if len(s) > 1 else None,
                   "25th percentile": to_jsonable(s.quantile(0.25)), "75th percentile": to_jsonable(s.quantile(0.75))}
        chart = _chart("bar", table, "range", ["count"])
        return {"summary": summary, "table": _table(table), "chart": chart, "rows_used": len(s)}
    if dtype == "date":
        s = s.dt.to_period("M").map(lambda p: period_label(p, "month"))
    vc = s.astype(str).value_counts()
    table = pd.DataFrame({"value": vc.index, "count": vc.values})
    table["share (%)"] = (100 * table["count"] / table["count"].sum()).round(2)
    ctx.steps.append(f"Counted how often each value of '{col}' appears ({len(vc):,} distinct values).")
    summary = {"Values": len(s), "Distinct values": len(vc), "Most common": str(vc.index[0]),
               f"Count of '{vc.index[0]}'": int(vc.iloc[0]), f"Share of '{vc.index[0]}' (%)": float(table["share (%)"].iloc[0])}
    shown = table.head(op.limit)
    chart = _chart(_chart_type(ctx, "bar", {"bar", "pie"}), shown[["value", "count"]], "value", ["count"])
    return {"summary": summary, "table": _table(shown, len(table)), "chart": chart, "rows_used": len(s)}


def _strength(r: float) -> str:
    a = abs(r)
    if a < 0.1:
        return "negligible"
    if a < 0.3:
        return "weak"
    if a < 0.5:
        return "moderate"
    return "strong"


def op_correlation(ctx: Ctx) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    cols = op.columns
    sub = df[cols].astype(float)
    corr = sub.corr(method="pearson", min_periods=3)
    pairs = []
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            r = corr.loc[a, b]
            n = int(sub[[a, b]].dropna().shape[0])
            pairs.append({"column A": a, "column B": b, "correlation": to_jsonable(r), "strength": _strength(r) if pd.notna(r) else "n/a", "rows": n})
    pairs.sort(key=lambda p: abs(p["correlation"] or 0), reverse=True)
    ctx.steps.append(f"Calculated the Pearson correlation between {len(cols)} numeric columns using rows where both values are present.")
    table = pd.DataFrame(pairs)
    summary = {}
    if pairs:
        p = pairs[0]
        summary[f"Correlation between '{p['column A']}' and '{p['column B']}'"] = p["correlation"]
        summary["Strength"] = p["strength"]
        summary["Rows used"] = p["rows"]
    ctx.notes.append("Correlation shows whether two columns move together. It does not show that one causes the other.")
    chart = None
    if len(cols) == 2:
        pts = sub.dropna()
        if len(pts) > MAX_SCATTER_POINTS:
            pts = pts.sample(MAX_SCATTER_POINTS, random_state=0)
            ctx.notes.append(f"The chart shows a random sample of {MAX_SCATTER_POINTS} points.")
        chart = _chart("scatter", pts, cols[0], [cols[1]])
    return {"summary": summary, "table": _table(table), "chart": chart, "rows_used": int(sub.dropna(how="all").shape[0])}


def op_ratio(ctx: Ctx) -> dict:
    op = ctx.op
    df = apply_filters(ctx)
    df = _drop_missing(ctx, df, [op.numerator, op.denominator])
    label = f"{op.numerator} / {op.denominator} (%)"
    num_total, den_total = float(df[op.numerator].sum()), float(df[op.denominator].sum())
    overall = None if den_total == 0 else round(100 * num_total / den_total, 2)
    if den_total == 0:
        ctx.notes.append(f"The total of '{op.denominator}' is 0, so the ratio can't be calculated.")
    ctx.steps.append(f"Divided the total of '{op.numerator}' by the total of '{op.denominator}' and multiplied by 100.")
    summary = {"Overall ratio (%)": overall, f"Total {op.numerator}": to_jsonable(num_total), f"Total {op.denominator}": to_jsonable(den_total)}
    if not op.group_by:
        return {"summary": summary, "table": None, "chart": None, "rows_used": len(df)}
    labeled = _group_labels(df, op.group_by)
    key = " / ".join(op.group_by)
    if len(op.group_by) > 1:
        labeled[key] = labeled[op.group_by].agg(" / ".join, axis=1)
    g = labeled.groupby(key, sort=False)[[op.numerator, op.denominator]].sum().reset_index()
    zero = g[op.denominator] == 0
    g[label] = np.where(zero, np.nan, 100 * g[op.numerator] / g[op.denominator].replace(0, np.nan))
    g[label] = g[label].round(2)
    if zero.any():
        ctx.notes.append(f"{int(zero.sum())} group(s) have a total '{op.denominator}' of 0, so their ratio is shown as empty.")
    g = g.sort_values(label, ascending=(op.sort == "asc"), na_position="last").reset_index(drop=True)
    ctx.steps.append(f"Repeated the calculation for each '{key}' ({len(g)} groups).")
    first = g.dropna(subset=[label]).iloc[0] if g[label].notna().any() else None
    if first is not None:
        summary[f"{'Lowest' if op.sort == 'asc' else 'Highest'} ratio ({first[key]}) (%)"] = to_jsonable(first[label])
    summary["Groups"] = len(g)
    shown = g.head(op.limit)
    chart = _chart(_chart_type(ctx, "bar", {"bar"}), shown[[key, label]].dropna(), key, [label])
    return {"summary": summary, "table": _table(shown, len(g)), "chart": chart, "rows_used": len(df)}


def op_data_quality(ctx: Ctx) -> dict:
    report = ctx.quality_report or {}
    s = report.get("summary", {})
    issues = report.get("issues", [])
    ctx.steps.append("Read the data quality report built when the file was uploaded.")
    summary = {
        "Rows": s.get("rows"), "Missing cells": s.get("missing_cells"), "Missing cells (%)": s.get("missing_pct"),
        "Duplicate rows": s.get("duplicate_rows"), "Issues found": len(issues), "Quality score (out of 100)": s.get("score"),
    }
    table = pd.DataFrame([
        {"severity": i["severity"], "issue": i["title"], "column": i.get("column") or "", "count": i.get("count")}
        for i in issues
    ]) if issues else pd.DataFrame(columns=["severity", "issue", "column", "count"])
    return {"summary": summary, "table": _table(table), "chart": None, "rows_used": s.get("rows", len(ctx.df))}


def op_overview(ctx: Ctx) -> dict:
    df = ctx.df
    rows = []
    identifiers = ctx.identifiers
    for col in df.columns:
        if ctx.types.get(col) == "number" and col not in identifiers:
            s = df[col].dropna()
            if s.empty:
                continue
            rows.append({"column": col, "total": s.sum(), "average": s.mean(), "minimum": s.min(), "maximum": s.max(), "missing": int(df[col].isna().sum())})
    table = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["column", "total", "average", "minimum", "maximum", "missing"])
    summary = {"Rows": len(df), "Columns": len(df.columns), "Numeric columns": len(rows)}
    for col in df.columns:
        if ctx.types.get(col) == "date" and df[col].notna().any():
            summary[f"Earliest {col}"] = to_jsonable(df[col].min())
            summary[f"Latest {col}"] = to_jsonable(df[col].max())
            break
    cats = [c for c in df.columns if ctx.types.get(c) == "category"]
    for c in cats[:3]:
        summary[f"Distinct values in {c}"] = int(df[c].nunique())
    ctx.steps.append(f"Summarised {len(df):,} rows and {len(df.columns)} columns, with totals and ranges for each numeric column.")
    return {"summary": summary, "table": _table(table), "chart": None, "rows_used": len(df)}


DISPATCH = {
    "row_count": op_row_count,
    "summary_stat": op_summary_stat,
    "group_aggregate": op_group_aggregate,
    "top_n": op_top_n,
    "filter_rows": op_filter_rows,
    "time_series": op_time_series,
    "compare_periods": op_compare_periods,
    "trend_by_group": op_trend_by_group,
    "distribution": op_distribution,
    "correlation": op_correlation,
    "ratio": op_ratio,
    "data_quality": op_data_quality,
    "overview": op_overview,
}


def execute(op: AnalysisOperation, df: pd.DataFrame, types: dict[str, str], *, quality_report: dict | None = None,
            identifiers=None) -> dict:
    ctx = Ctx(df=df, types=types, op=op, quality_report=quality_report, identifiers=set(identifiers or []))
    try:
        out = DISPATCH[op.operation](ctx)
    except AnalysisError:
        raise
    except (KeyError, ValueError, TypeError, ZeroDivisionError) as exc:
        raise AnalysisError(
            "This calculation couldn't be completed with the selected columns. Try rephrasing or choosing different columns.",
            code="execution_failed",
        ) from exc
    out["calculation"] = ctx.steps
    out["notes"] = ctx.notes
    out["operation"] = op.operation
    out["summary"] = {k: to_jsonable(v) for k, v in (out.get("summary") or {}).items()}
    return out
