"""CSV export with protection against spreadsheet formula injection."""

import csv
import io

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        # A leading apostrophe stops Excel/Sheets from evaluating the cell as a formula.
        return "'" + text
    return text


def table_to_csv(columns: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([safe_cell(c) for c in columns])
    for row in rows:
        writer.writerow([safe_cell(v) for v in row])
    return buf.getvalue()


def analysis_to_csv(analysis) -> str:
    result = analysis.computed_result or {}
    table = result.get("table")
    if table and table.get("rows"):
        return table_to_csv(table["columns"], table["rows"])
    summary = result.get("summary") or {}
    return table_to_csv(["metric", "value"], [[k, v] for k, v in summary.items()])
