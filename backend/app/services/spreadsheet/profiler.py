"""Build the column schema and descriptive statistics for a sheet."""

import pandas as pd

from app.services.spreadsheet.inference import coerce_frame, infer_column
from app.services.spreadsheet.parser import RawSheet
from app.utils.serialization import to_jsonable


def numeric_stats(s: pd.Series) -> dict:
    v = s.dropna()
    if v.empty:
        return {"count": 0}
    return to_jsonable({
        "count": int(v.count()),
        "sum": float(v.sum()),
        "mean": float(v.mean()),
        "median": float(v.median()),
        "min": float(v.min()),
        "max": float(v.max()),
        "std": float(v.std()) if len(v) > 1 else 0.0,
        "q1": float(v.quantile(0.25)),
        "q3": float(v.quantile(0.75)),
        "zeros": int((v == 0).sum()),
        "negatives": int((v < 0).sum()),
    })


def categorical_stats(s: pd.Series, top: int = 10) -> dict:
    v = s.dropna().astype(str)
    if v.empty:
        return {"count": 0, "unique": 0, "top_values": []}
    counts = v.value_counts()
    total = int(v.count())
    return {
        "count": total,
        "unique": int(counts.size),
        "top_values": [
            {"value": str(k), "count": int(c), "pct": round(100 * int(c) / total, 2)} for k, c in counts.head(top).items()
        ],
    }


def date_stats(s: pd.Series) -> dict:
    v = s.dropna()
    if v.empty:
        return {"count": 0}
    return {
        "count": int(v.count()),
        "min": to_jsonable(v.min()),
        "max": to_jsonable(v.max()),
        "span_days": int((v.max() - v.min()).days),
        "unique": int(v.nunique()),
    }


def column_profile(name: str, raw: pd.Series, typed: pd.Series, spec: dict) -> dict:
    n = len(raw)
    missing = int(typed.isna().sum())
    dtype = spec["dtype"]
    if dtype == "number":
        stats = numeric_stats(typed)
    elif dtype == "date":
        stats = date_stats(typed)
    elif dtype in ("category", "text", "boolean"):
        stats = categorical_stats(typed)
    else:
        stats = {}
    samples = [to_jsonable(x) for x in typed.dropna().head(3).tolist()]
    raw_missing = int(raw.isna().sum())
    return {
        "name": name,
        "dtype": dtype,
        "spec": spec,
        "missing": missing,
        "missing_pct": round(100 * missing / n, 2) if n else 0.0,
        # values present in the file but unreadable as the detected type
        "invalid": max(0, missing - raw_missing),
        "unique": int(typed.nunique(dropna=True)),
        "sample_values": samples,
        "stats": stats,
    }


def profile_sheet(sheet: RawSheet) -> tuple[dict, pd.DataFrame]:
    """Return (schema_metadata, typed_frame)."""
    raw = sheet.frame
    specs = {col: infer_column(raw[col], col) for col in raw.columns}
    typed = coerce_frame(raw, specs)
    columns = [column_profile(col, raw[col], typed[col], specs[col]) for col in raw.columns]

    date_cols = [c for c in columns if c["dtype"] == "date" and c["stats"].get("count")]
    schema = {
        "row_count": int(len(raw)),
        "column_count": int(len(raw.columns)),
        "columns": columns,
        "header_changes": sheet.header_changes,
        "dropped_empty_rows": sheet.dropped_empty_rows,
        "dropped_unnamed_empty_columns": sheet.dropped_unnamed_empty_columns,
        "date_columns": [c["name"] for c in date_cols],
        "numeric_columns": [c["name"] for c in columns if c["dtype"] == "number" and not c["spec"].get("identifier")],
        "identifier_columns": [c["name"] for c in columns if c["spec"].get("identifier")],
        "categorical_columns": [c["name"] for c in columns if c["dtype"] in ("category", "boolean")],
    }
    return schema, typed


def specs_from_schema(schema: dict) -> dict[str, dict]:
    return {c["name"]: c.get("spec", {"dtype": c.get("dtype", "text")}) for c in schema.get("columns", [])}


def column_types(schema: dict) -> dict[str, str]:
    return {c["name"]: c["dtype"] for c in schema.get("columns", [])}
