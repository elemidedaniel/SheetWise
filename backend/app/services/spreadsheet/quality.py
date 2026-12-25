"""Data quality checks. Findings only: nothing here changes the data.

Each issue may carry a `suggestion` that the user can choose to apply through
the corrections service, which writes a new cleaned copy of the dataset.
"""

import pandas as pd

from app.utils.serialization import to_jsonable

HIGH_MISSING_PCT = 30.0
SEVERITY_WEIGHT = {"high": 12, "medium": 6, "low": 2, "info": 0}


def _issue(issue_id, type_, severity, title, description, *, column=None, count=None, examples=None, suggestion=None):
    return {
        "id": issue_id,
        "type": type_,
        "severity": severity,
        "column": column,
        "title": title,
        "description": description,
        "count": count,
        "examples": examples or [],
        "suggestion": suggestion,
    }


def _inconsistent_categories(s: pd.Series) -> list[dict]:
    """Groups of values that only differ by case or surrounding spaces."""
    v = s.dropna().astype(str)
    if v.empty:
        return []
    counts = v.value_counts()
    groups: dict[str, list[tuple[str, int]]] = {}
    for value, cnt in counts.items():
        key = " ".join(value.split()).lower()
        groups.setdefault(key, []).append((value, int(cnt)))
    out = []
    for variants in groups.values():
        if len(variants) > 1:
            # most frequent first; on a tie prefer a capitalised, already-trimmed spelling
            variants.sort(key=lambda t: (-t[1], not t[0][:1].isupper(), t[0] != t[0].strip()))
            out.append({"canonical": " ".join(variants[0][0].split()), "variants": [{"value": a, "count": b} for a, b in variants]})
    return out


def outlier_info(s: pd.Series) -> dict | None:
    v = s.dropna()
    if len(v) < 20:
        return None
    q1, q3 = v.quantile(0.25), v.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return None
    low, high = q1 - 3 * iqr, q3 + 3 * iqr
    mask = (v < low) | (v > high)
    count = int(mask.sum())
    if count == 0:
        return None
    extremes = v[mask].sort_values(key=lambda x: (x - v.median()).abs(), ascending=False).head(5)
    return {
        "count": count,
        "lower_bound": to_jsonable(low),
        "upper_bound": to_jsonable(high),
        "examples": [{"row": int(i) + 2, "value": to_jsonable(x)} for i, x in extremes.items()],
    }


def build_quality_report(schema: dict, raw: pd.DataFrame, typed: pd.DataFrame) -> dict:
    issues: list[dict] = []
    n_rows = len(typed)
    n_cells = n_rows * max(1, len(typed.columns))
    col_meta = {c["name"]: c for c in schema["columns"]}

    # Duplicate rows
    dup_mask = raw.duplicated(keep="first")
    dup_count = int(dup_mask.sum())
    if dup_count:
        rows = [int(i) + 2 for i in dup_mask[dup_mask].index[:5]]
        issues.append(_issue(
            "duplicates", "duplicate_rows", "medium" if dup_count / max(n_rows, 1) < 0.05 else "high",
            f"{dup_count:,} duplicate row{'s' if dup_count != 1 else ''}",
            "These rows are exact copies of an earlier row. Totals and counts include them unless you remove them.",
            count=dup_count, examples=[{"row": r} for r in rows],
            suggestion={"action": "remove_duplicates", "label": "Remove duplicate rows"},
        ))

    empty_cols = [c for c, m in col_meta.items() if m["dtype"] == "empty"]
    if empty_cols:
        issues.append(_issue(
            "empty_columns", "empty_column", "low",
            f"{len(empty_cols)} empty column{'s' if len(empty_cols) != 1 else ''}",
            "These columns have a header but no values.",
            count=len(empty_cols), examples=[{"column": c} for c in empty_cols[:10]],
            suggestion={"action": "drop_empty_columns", "label": "Drop empty columns", "columns": empty_cols},
        ))

    for name, meta in col_meta.items():
        dtype = meta["dtype"]
        if dtype == "empty":
            continue
        raw_col = raw[name]
        typed_col = typed[name]
        missing = meta["missing"] - meta.get("invalid", 0)
        missing_pct = round(100 * missing / n_rows, 2) if n_rows else 0
        if missing and missing_pct >= HIGH_MISSING_PCT:
            issues.append(_issue(
                f"missing:{name}", "high_missing", "high",
                f"'{name}' is {missing_pct}% empty",
                f"{missing:,} of {n_rows:,} rows have no value. Results that use this column are based on the remaining rows only.",
                column=name, count=missing,
                suggestion={"action": "drop_missing_rows", "label": f"Drop rows missing '{name}'", "columns": [name]},
            ))
        elif missing:
            sample_rows = [int(i) + 2 for i in raw_col[raw_col.isna()].index[:5]]
            issues.append(_issue(
                f"missing:{name}", "missing_values", "low" if missing_pct < 5 else "medium",
                f"{missing:,} missing value{'s' if missing != 1 else ''} in '{name}'",
                f"{missing_pct}% of rows are empty in this column.",
                column=name, count=missing, examples=[{"row": r} for r in sample_rows],
            ))

        invalid = meta.get("invalid", 0)
        if invalid and dtype in ("number", "date"):
            bad_mask = raw_col.notna() & typed_col.isna()
            examples = [{"row": int(i) + 2, "value": str(v)} for i, v in raw_col[bad_mask].head(5).items()]
            kind = "numbers" if dtype == "number" else "dates"
            issues.append(_issue(
                f"invalid:{name}", "invalid_dates" if dtype == "date" else "mixed_types", "medium",
                f"{invalid:,} value{'s' if invalid != 1 else ''} in '{name}' can't be read as {kind}",
                f"Most of this column is {kind}, but these entries aren't. They are left out of calculations.",
                column=name, count=invalid, examples=examples,
            ))

        spec = meta.get("spec", {})
        if dtype == "number" and spec.get("formatted_numbers"):
            issues.append(_issue(
                f"formatted:{name}", "formatted_numbers", "info",
                f"'{name}' contains currency symbols or thousands separators",
                "SheetWise reads these as plain numbers for calculations. The original file is unchanged.",
                column=name,
            ))
        if dtype == "date" and spec.get("ambiguous_format"):
            issues.append(_issue(
                f"ambiguous_date:{name}", "ambiguous_dates", "medium",
                f"Dates in '{name}' could be day-first or month-first",
                "Every value works both ways (for example 03/04/2025). SheetWise read them as day/month/year. "
                "If your file uses month/day/year, convert it to YYYY-MM-DD before uploading.",
                column=name,
            ))

        if dtype == "number" and not spec.get("identifier"):
            info = outlier_info(typed_col)
            if info:
                issues.append(_issue(
                    f"outliers:{name}", "outliers", "low",
                    f"{info['count']:,} unusual value{'s' if info['count'] != 1 else ''} in '{name}'",
                    f"Values outside {info['lower_bound']:,} to {info['upper_bound']:,} (3x the interquartile range). "
                    "They may be valid, but check them before relying on averages.",
                    column=name, count=info["count"], examples=info["examples"],
                ))

        if dtype in ("category", "text"):
            as_str = raw_col.dropna().astype(str)
            ws = int((as_str != as_str.str.strip()).sum())
            if ws:
                issues.append(_issue(
                    f"whitespace:{name}", "whitespace", "low",
                    f"{ws:,} value{'s' if ws != 1 else ''} in '{name}' have extra spaces",
                    "Leading or trailing spaces make identical labels count as different groups.",
                    column=name, count=ws,
                    suggestion={"action": "trim_whitespace", "label": f"Trim spaces in '{name}'", "columns": [name]},
                ))
        if dtype == "category":
            groups = _inconsistent_categories(typed_col)
            if groups:
                mapping = {}
                for g in groups:
                    for v in g["variants"]:
                        if v["value"] != g["canonical"]:
                            mapping[v["value"]] = g["canonical"]
                example_text = ", ".join(" / ".join(f"'{v['value']}'" for v in g["variants"]) for g in groups[:3])
                issues.append(_issue(
                    f"inconsistent:{name}", "inconsistent_categories", "medium",
                    f"Inconsistent labels in '{name}'",
                    f"Some values differ only in capitalisation or spacing: {example_text}. They are counted as separate groups.",
                    column=name, count=sum(len(g["variants"]) for g in groups),
                    examples=[{"canonical": g["canonical"], "variants": g["variants"]} for g in groups[:5]],
                    suggestion={
                        "action": "normalize_categories", "label": f"Merge variants in '{name}'",
                        "column": name, "mapping": mapping,
                    },
                ))

    for change in schema.get("header_changes", []):
        if change["reason"] in ("empty header", "duplicate header"):
            issues.append(_issue(
                f"header:{change['position']}", "header", "info",
                f"Column {change['position']} renamed to '{change['new']}'",
                f"The original header was {'empty' if change['reason'] == 'empty header' else 'a duplicate of another column'}.",
                column=change["new"],
            ))

    missing_cells = int(typed.isna().sum().sum())
    by_sev = {s: 0 for s in SEVERITY_WEIGHT}
    for issue in issues:
        by_sev[issue["severity"]] += 1
    score = 100 - sum(SEVERITY_WEIGHT[i["severity"]] for i in issues)
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    issues.sort(key=lambda i: order[i["severity"]])

    return {
        "summary": {
            "rows": n_rows,
            "columns": len(typed.columns),
            "missing_cells": missing_cells,
            "missing_pct": round(100 * missing_cells / n_cells, 2) if n_cells else 0,
            "duplicate_rows": dup_count,
            "issues_by_severity": by_sev,
            "score": max(0, min(100, score)),
        },
        "issues": issues,
    }
