from app.services.ai.factory import set_provider_override
from tests.conftest import SMALL_CSV, register, upload_bytes
from tests.fakes import FakeProvider


def test_users_cannot_see_each_others_data(client, auth, small_dataset):
    did = small_dataset["id"]
    set_provider_override(FakeProvider([{"status": "ok", "operation": {"operation": "row_count"}}], {"answer": "7 rows."}))
    a = client.post("/api/analysis/ask", headers=auth, json={"dataset_id": did, "question": "How many rows?"}).json()
    chart = client.post("/api/charts", headers=auth, json={"dataset_id": did, "title": "c",
                        "config": {"chart_type": "bar", "x_column": "region", "y_column": "sales"}}).json()

    other = register(client, "eve@example.com", "secret456", "Eve")
    assert client.get("/api/datasets", headers=other).json()["total"] == 0
    for method, url in [
        ("get", f"/api/datasets/{did}"), ("get", f"/api/datasets/{did}/preview"), ("delete", f"/api/datasets/{did}"),
        ("get", f"/api/datasets/{did}/insights"), ("get", f"/api/datasets/{did}/quality-report.pdf"),
        ("get", f"/api/analyses/{a['id']}"), ("delete", f"/api/analyses/{a['id']}"),
        ("get", f"/api/analyses/{a['id']}/export.csv"), ("get", f"/api/conversations/{a['conversation_id']}"),
        ("get", f"/api/charts/{chart['id']}"), ("delete", f"/api/charts/{chart['id']}"),
    ]:
        r = getattr(client, method)(url, headers=other)
        assert r.status_code == 404, (method, url, r.status_code)
    r = client.post("/api/analysis/ask", headers=other, json={"dataset_id": did, "question": "How many rows?"})
    assert r.status_code == 404
    r = client.post("/api/charts/preview", headers=other, json={"dataset_id": did, "config": {"chart_type": "bar", "x_column": "region", "y_column": "sales"}})
    assert r.status_code == 404
    r = client.post("/api/analysis/ask", headers=other, json={"dataset_id": did, "question": "rows", "conversation_id": a["conversation_id"]})
    assert r.status_code == 404
    # the owner still has everything
    assert client.get(f"/api/datasets/{did}", headers=auth).status_code == 200
    assert client.get(f"/api/charts/{chart['id']}", headers=auth).status_code == 200


def test_chart_preview_types(client, auth, sales_dataset):
    did = sales_dataset["id"]

    def preview(**config):
        return client.post("/api/charts/preview", headers=auth, json={"dataset_id": did, "config": config})

    r = preview(chart_type="bar", x_column="region", y_column="sales_amount", aggregation="sum")
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["type"] == "bar" and data["x_key"] == "region"
    assert {"type": "pie", "reason": data and r.json()["recommended_types"][1]["reason"]} in r.json()["recommended_types"]

    r = preview(chart_type="line", x_column="order_date", y_column="sales_amount", granularity="quarter")
    assert len(r.json()["data"]["data"]) == 6
    assert r.json()["recommended_types"][0]["type"] == "line"

    r = preview(chart_type="bar", x_column="category", y_column="sales_amount", group_column="region")
    d = r.json()["data"]
    assert len(d["y_keys"]) >= 4 and "Furniture" in [row["category"] for row in d["data"]]

    r = preview(chart_type="scatter", x_column="quantity", y_column="sales_amount")
    assert r.json()["data"]["type"] == "scatter" and len(r.json()["data"]["data"]) == 1000
    assert "random sample" in r.json()["notes"][0]

    r = preview(chart_type="pie", x_column="category", aggregation="count")
    assert r.status_code == 200


def test_chart_validation_errors(client, auth, small_dataset):
    did = small_dataset["id"]

    def preview(**config):
        return client.post("/api/charts/preview", headers=auth, json={"dataset_id": did, "config": config})

    assert preview(chart_type="scatter", x_column="region").status_code == 422
    r = preview(chart_type="scatter", x_column="region", y_column="sales")
    assert r.status_code == 422 and "numeric" in r.json()["error"]["message"]
    r = preview(chart_type="bar", x_column="missing_col", y_column="sales")
    assert r.status_code == 422 and r.json()["error"]["code"] == "column_not_found"
    r = preview(chart_type="bar", x_column="region", y_column="region", aggregation="mean")
    assert r.status_code == 422


def test_save_list_refresh_delete_chart(client, auth, small_dataset):
    did = small_dataset["id"]
    r = client.post("/api/charts", headers=auth, json={"dataset_id": did, "title": "Sales by region",
                    "config": {"chart_type": "bar", "x_column": "region", "y_column": "sales"}})
    assert r.status_code == 201, r.text
    chart = r.json()
    assert chart["chart_data"]["data"][0] == {"region": "North", "total sales": 450.0}
    assert len(client.get("/api/charts", headers=auth).json()) == 1
    assert client.get(f"/api/charts/{chart['id']}?refresh=true", headers=auth).status_code == 200
    # chart stays viewable after its dataset is deleted
    client.delete(f"/api/datasets/{did}", headers=auth)
    kept = client.get(f"/api/charts/{chart['id']}", headers=auth).json()
    assert kept["dataset_id"] is None and kept["chart_data"]["data"]
    assert client.delete(f"/api/charts/{chart['id']}", headers=auth).status_code == 204


def test_insights_are_backed_by_figures(client, auth, sales_dataset):
    r = client.get(f"/api/datasets/{sales_dataset['id']}/insights", headers=auth)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["metric"] == "sales_amount" and body["date_column"] == "order_date"
    assert body["narrative"] is None  # no AI key in tests
    cats = {i["category"] for i in body["insights"]}
    assert {"summary", "performance", "trend", "quality", "recommendation"} <= cats
    for insight in body["insights"]:
        if insight["category"] != "recommendation" or "labels" not in insight["title"]:
            assert insight["figures"], insight["title"]
    overview = body["insights"][0]
    assert overview["figures"]["Rows"] == 1599
    pdf = client.get(f"/api/datasets/{sales_dataset['id']}/insights/export.pdf", headers=auth)
    assert pdf.content[:4] == b"%PDF"


def test_insight_narrative_dropped_when_it_invents_numbers(client, auth, small_dataset):
    set_provider_override(FakeProvider([{}], {"summary": "Revenue grew 300% to 9,999,999."}))
    r = client.post(f"/api/datasets/{small_dataset['id']}/insights/refresh", headers=auth).json()
    assert r["narrative"] is None
    set_provider_override(FakeProvider([{}], {"summary": "The file has 7 rows. North leads."}))
    r = client.post(f"/api/datasets/{small_dataset['id']}/insights/refresh", headers=auth).json()
    assert r["narrative"] == "The file has 7 rows. North leads."


def test_dashboard_uses_real_numbers(client, auth):
    d = client.get("/api/dashboard", headers=auth).json()
    assert d["stats"]["datasets"] == 0 and d["recent_datasets"] == []
    upload_bytes(client, auth, "a.csv", SMALL_CSV)
    upload_bytes(client, auth, "b.csv", SMALL_CSV)
    d = client.get("/api/dashboard", headers=auth).json()
    assert d["stats"]["datasets"] == 2 and d["stats"]["rows_analyzed"] == 14
    assert d["user"]["full_name"] == "Ada Lovelace"


def test_health(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["database"] == "ok" and r["ai_configured"] is False


def test_errors_do_not_leak_internals(client, auth, monkeypatch):
    from app.services import datasets as svc

    def boom(*a, **k):
        raise RuntimeError("secret internal path /etc/passwd")

    monkeypatch.setattr(svc, "read_all_sheets", boom)
    r = upload_bytes(client, auth, "x.csv", SMALL_CSV)
    assert r.status_code == 422
    assert "/etc/passwd" not in r.text and "Traceback" not in r.text
