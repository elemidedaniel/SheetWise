import io

import pandas as pd

from app.core.config import get_settings
from tests.conftest import SAMPLE_DIR, SMALL_CSV, upload_bytes


def test_csv_upload_profiles_dataset(client, auth, small_dataset):
    d = small_dataset
    assert d["file_type"] == "csv"
    assert d["row_count"] == 7 and d["column_count"] == 5
    schema = d["active_sheet"]["schema_metadata"]
    types = {c["name"]: c["dtype"] for c in schema["columns"]}
    assert types == {"date": "date", "region": "category", "product": "category", "sales": "number", "profit": "number"}
    sales = next(c for c in schema["columns"] if c["name"] == "sales")
    assert sales["missing"] == 2
    assert sales["stats"]["sum"] == 800
    report = d["active_sheet"]["quality_report"]
    assert report["summary"]["duplicate_rows"] == 1
    kinds = {i["type"] for i in report["issues"]}
    assert {"duplicate_rows", "missing_values", "inconsistent_categories"} <= kinds


def test_xlsx_upload_detects_sheets_and_skips_empty(client, auth):
    content = (SAMPLE_DIR / "store_report.xlsx").read_bytes()
    r = upload_bytes(client, auth, "store_report.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert r.status_code == 201, r.text
    d = r.json()
    names = [s["sheet_name"] for s in d["sheets"]]
    assert names == ["Sales 2025", "Targets"]  # empty "Notes" sheet skipped
    assert d["active_sheet"]["schema_metadata"]["skipped_sheets"][0]["sheet"] == "Notes"
    types = {c["name"]: c["dtype"] for c in d["active_sheet"]["schema_metadata"]["columns"]}
    assert types["order_date"] == "date"

    targets = d["sheets"][1]
    r = client.patch(f"/api/datasets/{d['id']}", headers=auth, json={"active_sheet_id": targets["id"]})
    assert r.status_code == 200
    assert r.json()["active_sheet"]["sheet_name"] == "Targets"
    assert r.json()["row_count"] == 24


def test_rejects_unsupported_and_empty_files(client, auth):
    r = upload_bytes(client, auth, "notes.txt", b"hello")
    assert r.status_code == 422 and "Unsupported file type" in r.json()["error"]["message"]
    r = upload_bytes(client, auth, "old.xls", b"\xd0\xcf\x11\xe0")
    assert ".xls" in r.json()["error"]["message"]
    r = upload_bytes(client, auth, "empty.csv", b"")
    assert r.status_code == 422 and "empty" in r.json()["error"]["message"].lower()
    r = upload_bytes(client, auth, "header_only.csv", b"a,b,c\n")
    assert r.status_code == 422 and "no data rows" in r.json()["error"]["message"]


def test_rejects_corrupt_files(client, auth):
    r = upload_bytes(client, auth, "fake.xlsx", b"this is not a zip file at all")
    assert r.status_code == 422 and "valid .xlsx" in r.json()["error"]["message"]
    r = upload_bytes(client, auth, "broken.xlsx", b"PK\x03\x04garbage-garbage-garbage")
    assert r.status_code == 422 and "can't be opened" in r.json()["error"]["message"]
    r = upload_bytes(client, auth, "binary.csv", b"a,b\n\x00\x01\x02")
    assert r.status_code == 422
    r = upload_bytes(client, auth, "ragged.csv", b"a,b\n1,2\n3,4,5,6\n")
    assert r.status_code == 422 and "malformed" in r.json()["error"]["message"]


def test_oversized_rows_are_rejected_not_truncated(client, auth, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_rows", 5)
    r = upload_bytes(client, auth, "big.csv", SMALL_CSV)
    assert r.status_code == 422
    assert "doesn't cut files short" in r.json()["error"]["message"]
    assert client.get("/api/datasets", headers=auth).json()["total"] == 0


def test_file_size_limit(client, auth, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    r = upload_bytes(client, auth, "small.csv", SMALL_CSV)
    assert r.status_code == 422 and "MB limit" in r.json()["error"]["message"]


def test_duplicate_and_empty_headers_are_renamed(client, auth):
    content = b"name,amount,amount,,\nA,1,2,x,\nB,3,4,y,\n"
    r = upload_bytes(client, auth, "headers.csv", content)
    assert r.status_code == 201, r.text
    cols = [c["name"] for c in r.json()["active_sheet"]["schema_metadata"]["columns"]]
    assert cols == ["name", "amount", "amount_2", "column_4"]  # fully empty unnamed trailing column dropped


def test_semicolon_delimiter_and_currency_values(client, auth):
    content = "item;price;when\nA;$1,200.50;03/04/2025\nB;$300;15/04/2025\nC;(50);20/04/2025\n".encode()
    r = upload_bytes(client, auth, "eu.csv", content)
    assert r.status_code == 201, r.text
    cols = {c["name"]: c for c in r.json()["active_sheet"]["schema_metadata"]["columns"]}
    assert cols["price"]["dtype"] == "number"
    assert cols["price"]["stats"]["sum"] == 1450.5
    assert cols["when"]["dtype"] == "date"
    assert cols["when"]["stats"]["min"] == "2025-04-03"  # day-first, since 15/04 can't be month-first


def test_preview_paginates_searches_and_sorts(client, auth, sales_dataset):
    did = sales_dataset["id"]
    r = client.get(f"/api/datasets/{did}/preview?page=2&page_size=25", headers=auth).json()
    assert r["page"] == 2 and len(r["rows"]) == 25 and r["total_rows"] == 1599
    assert r["row_numbers"][0] == 27
    r = client.get(f"/api/datasets/{did}/preview?search=Desk Lamp&page_size=200", headers=auth).json()
    assert 0 < r["filtered_rows"] < 1599
    prod_idx = [c["name"] for c in r["columns"]].index("product")
    assert all(row[prod_idx] == "Desk Lamp" for row in r["rows"])
    r = client.get(f"/api/datasets/{did}/preview?sort_by=sales_amount&sort_dir=desc&page_size=10", headers=auth).json()
    idx = [c["name"] for c in r["columns"]].index("sales_amount")
    values = [row[idx] for row in r["rows"]]
    assert values == sorted(values, reverse=True)


def test_list_search_rename_delete(client, auth, small_dataset):
    did = small_dataset["id"]
    assert client.get("/api/datasets?search=small", headers=auth).json()["total"] == 1
    assert client.get("/api/datasets?search=zzz", headers=auth).json()["total"] == 0
    r = client.patch(f"/api/datasets/{did}", headers=auth, json={"name": "Q1 sales"})
    assert r.json()["name"] == "Q1 sales"
    assert client.delete(f"/api/datasets/{did}", headers=auth).status_code == 204
    assert client.get(f"/api/datasets/{did}", headers=auth).status_code == 404


def test_corrections_create_a_new_dataset(client, auth, small_dataset):
    did = small_dataset["id"]
    issues = small_dataset["active_sheet"]["quality_report"]["issues"]
    merge = next(i for i in issues if i["type"] == "inconsistent_categories")["suggestion"]
    r = client.post(f"/api/datasets/{did}/corrections", headers=auth,
                    json={"actions": [{"action": "remove_duplicates"}, merge]})
    assert r.status_code == 201, r.text
    body = r.json()
    new = body["dataset"]
    assert new["row_count"] == 6 and new["parent_dataset_id"] == did
    assert any("duplicate" in line for line in body["applied"])
    region = next(c for c in new["active_sheet"]["schema_metadata"]["columns"] if c["name"] == "region")
    values = {v["value"] for v in region["stats"]["top_values"]}
    assert "south" not in values and "South" in values
    # original untouched
    assert client.get(f"/api/datasets/{did}", headers=auth).json()["row_count"] == 7


def test_rejects_unknown_correction(client, auth, small_dataset):
    r = client.post(f"/api/datasets/{small_dataset['id']}/corrections", headers=auth, json={"actions": [{"action": "rm -rf"}]})
    assert r.status_code == 422


def test_excel_with_dates_and_numbers_roundtrip(client, auth, tmp_path):
    df = pd.DataFrame({"When": pd.to_datetime(["2025-01-01", "2025-02-01"]), "Amount": [10.5, 20], "Flag": ["yes", "no"]})
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    r = upload_bytes(client, auth, "t.xlsx", buf.getvalue(), "application/octet-stream")
    assert r.status_code == 201, r.text
    types = {c["name"]: c["dtype"] for c in r.json()["active_sheet"]["schema_metadata"]["columns"]}
    assert types == {"When": "date", "Amount": "number", "Flag": "boolean"}
