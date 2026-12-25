import pandas as pd

from app.services.spreadsheet.inference import infer_column
from app.services.spreadsheet.parser import RawSheet, normalize_headers
from app.services.spreadsheet.profiler import profile_sheet
from app.services.spreadsheet.quality import build_quality_report


def s(values):
    return pd.Series(values, dtype=object)


def test_type_inference():
    assert infer_column(s(["1", "2.5", "-3"]))["dtype"] == "number"
    assert infer_column(s(["$1,200", "€30", "15%"]))["formatted_numbers"] is True
    assert infer_column(s(["2025-01-01", "2025-02-15", "2025-03-31"]))["dtype"] == "date"
    assert infer_column(s(["yes", "no", "Yes"]))["dtype"] == "boolean"
    assert infer_column(s(["A", "B", "A", "C"] * 10))["dtype"] == "category"
    assert infer_column(s([f"note {i}" for i in range(200)]))["dtype"] == "text"
    assert infer_column(s([None, None]))["dtype"] == "empty"
    spec = infer_column(s([str(i) for i in range(1000, 1100)]), "order_id")
    assert spec["identifier"] is True


def test_ambiguous_dates_are_flagged():
    spec = infer_column(s(["03/04/2025", "05/06/2025", "07/08/2025"]))
    assert spec["dtype"] == "date" and spec["ambiguous_format"] is True


def test_mixed_values_and_invalid_dates_reported():
    raw = pd.DataFrame({
        "amount": ["10", "20", "thirty", "40", "50", "60", "70", "80", "90", "100", "110", "120", "130", "140", "150", "160", "170", "180", "190", "200", "210"],
        "when": ["2025-01-01"] * 19 + ["not a date", "2025-02-30"],
    }, dtype=object)
    schema, typed = profile_sheet(RawSheet("S", 0, raw))
    cols = {c["name"]: c for c in schema["columns"]}
    assert cols["amount"]["dtype"] == "number" and cols["amount"]["invalid"] == 1
    assert cols["when"]["dtype"] == "date" and cols["when"]["invalid"] == 2
    report = build_quality_report(schema, raw, typed)
    types = {i["type"] for i in report["issues"]}
    assert "mixed_types" in types and "invalid_dates" in types
    bad = next(i for i in report["issues"] if i["type"] == "mixed_types")
    assert bad["examples"][0] == {"row": 4, "value": "thirty"}


def test_quality_checks_high_missing_outliers_whitespace():
    n = 40
    raw = pd.DataFrame({
        "value": [str(10 + i % 5) for i in range(n - 1)] + ["5000"],
        "notes": [None] * 30 + ["x"] * 10,
        "city": ["Lagos "] * 3 + ["Lagos"] * 37,
    }, dtype=object)
    schema, typed = profile_sheet(RawSheet("S", 0, raw))
    report = build_quality_report(schema, raw, typed)
    by_type = {i["type"]: i for i in report["issues"]}
    assert by_type["high_missing"]["column"] == "notes"
    assert by_type["outliers"]["count"] == 1 and by_type["outliers"]["examples"][0]["value"] == 5000
    assert by_type["whitespace"]["suggestion"]["action"] == "trim_whitespace"
    assert 0 <= report["summary"]["score"] < 100


def test_header_normalisation():
    names, changes = normalize_headers(["Sales", " sales ", None, "Total  Amount"])
    assert names == ["Sales", "sales_2", "column_3", "Total Amount"]
    reasons = {c["reason"] for c in changes}
    assert {"duplicate header", "empty header"} <= reasons
