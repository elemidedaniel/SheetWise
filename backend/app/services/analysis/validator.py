"""Validate an AnalysisOperation against the actual columns of a sheet.

Column names from the LLM are matched case- and space-insensitively to the
real names. Anything that doesn't exist, or has the wrong type for the
requested calculation, is rejected with a message that lists what is available.
"""

import difflib

from app.core.errors import AnalysisError
from app.schemas.operations import AnalysisOperation

NUMERIC_AGGS = {"sum", "mean", "median", "std"}
ORDERABLE_AGGS = {"min", "max"}


class ColumnNotFound(AnalysisError):
    code = "column_not_found"


def _key(name: str) -> str:
    return " ".join(str(name).replace("_", " ").split()).lower()


class ColumnResolver:
    def __init__(self, schema: dict):
        self.types = {c["name"]: c["dtype"] for c in schema.get("columns", [])}
        self._lookup = {}
        for name in self.types:
            self._lookup.setdefault(name, name)
            self._lookup.setdefault(_key(name), name)

    def resolve(self, name: str | None, role: str = "column") -> str | None:
        if name is None:
            return None
        if name in self.types:
            return name
        hit = self._lookup.get(_key(name))
        if hit:
            return hit
        close = difflib.get_close_matches(_key(name), [_key(n) for n in self.types], n=3, cutoff=0.75)
        hint = ""
        if close:
            names = [self._lookup[c] for c in close]
            hint = " Did you mean " + " or ".join(f"'{n}'" for n in names) + "?"
        raise ColumnNotFound(
            f"The dataset has no column called '{name}'.{hint}",
            details={"missing_column": name, "role": role, "available_columns": list(self.types)},
        )

    def dtype(self, name: str) -> str:
        return self.types[name]


def _require_type(resolver: ColumnResolver, col: str, allowed: set[str], what: str) -> None:
    dtype = resolver.dtype(col)
    if dtype not in allowed:
        readable = {"number": "numeric", "date": "date", "category": "category", "text": "text", "boolean": "yes/no", "empty": "empty"}
        raise AnalysisError(
            f"'{col}' is a {readable.get(dtype, dtype)} column, so it can't be used {what}.",
            code="invalid_column_type",
            details={"column": col, "dtype": dtype},
        )


def validate_operation(op: AnalysisOperation, schema: dict) -> AnalysisOperation:
    r = ColumnResolver(schema)
    data = op.model_dump()

    data["metric"] = r.resolve(op.metric, "metric")
    data["date_column"] = r.resolve(op.date_column, "date column")
    data["numerator"] = r.resolve(op.numerator, "numerator")
    data["denominator"] = r.resolve(op.denominator, "denominator")
    data["group_by"] = [r.resolve(c, "group by") for c in op.group_by]
    data["columns"] = [r.resolve(c, "column") for c in op.columns]
    for f in data["filters"]:
        f["column"] = r.resolve(f["column"], "filter")

    if len(set(data["group_by"])) != len(data["group_by"]):
        raise AnalysisError("The same column appears twice in group_by.")

    metric = data["metric"]
    agg = op.aggregation
    if metric:
        _require_type(r, metric, {"number", "date", "category", "text", "boolean"}, "as a metric because it has no values")
        if op.operation in ("distribution",):
            pass
        elif agg in NUMERIC_AGGS:
            _require_type(r, metric, {"number"}, f"to calculate a {agg}")
        elif agg in ORDERABLE_AGGS:
            _require_type(r, metric, {"number", "date"}, f"to find the {agg}")
        if op.operation == "top_n" and not data["group_by"]:
            _require_type(r, metric, {"number", "date"}, "to rank records")
        if op.operation == "filter_rows":
            _require_type(r, metric, {"number", "date", "category", "text", "boolean"}, "for sorting")

    if data["date_column"]:
        _require_type(r, data["date_column"], {"date"}, "as a date")
    for col in data["group_by"]:
        _require_type(r, col, {"category", "text", "boolean", "date", "number"}, "for grouping")
    if op.operation == "correlation":
        for col in data["columns"]:
            _require_type(r, col, {"number"}, "in a correlation")
    if op.operation == "ratio":
        _require_type(r, data["numerator"], {"number"}, "as a numerator")
        _require_type(r, data["denominator"], {"number"}, "as a denominator")
        if data["numerator"] == data["denominator"]:
            raise AnalysisError("The numerator and denominator are the same column.")

    for f in data["filters"]:
        dtype = r.dtype(f["column"])
        if f["op"] in ("gt", "gte", "lt", "lte", "between") and dtype not in ("number", "date"):
            raise AnalysisError(
                f"'{f['column']}' isn't numeric or a date, so it can't be filtered with greater/less than.",
                code="invalid_filter",
            )
        if f["op"] == "contains" and dtype not in ("category", "text"):
            raise AnalysisError(f"'{f['column']}' isn't a text column, so 'contains' doesn't apply.", code="invalid_filter")
        if dtype == "number" and f["op"] not in ("is_null", "not_null", "contains"):
            values = f["value"] if isinstance(f["value"], list) else [f["value"]]
            for v in values:
                try:
                    float(str(v).replace(",", ""))
                except ValueError as exc:
                    raise AnalysisError(f"Filter value '{v}' isn't a number, but '{f['column']}' is numeric.", code="invalid_filter") from exc

    return AnalysisOperation.model_validate(data)
