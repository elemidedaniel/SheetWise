
from app.services.ai.factory import set_provider_override
from tests.conftest import upload_bytes
from tests.fakes import FakeProvider, bad_json, failing

TOTAL_SALES = {"status": "ok", "title": "Total sales", "operation": {"operation": "summary_stat", "metric": "sales", "aggregation": "sum"}}


def ask(client, auth, dataset_id, question="What were total sales?", **extra):
    return client.post("/api/analysis/ask", headers=auth, json={"dataset_id": dataset_id, "question": question, **extra})


def test_ai_not_configured_returns_503_and_saves_nothing(client, auth, small_dataset):
    r = ask(client, auth, small_dataset["id"])
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "ai_unavailable"
    assert "GROQ_API_KEY" in r.json()["error"]["message"]
    assert client.get("/api/analyses", headers=auth).json()["total"] == 0
    assert client.get("/api/analysis/status").json()["ai_enabled"] is False


def test_full_pipeline_with_verified_explanation(client, auth, small_dataset):
    fake = FakeProvider([TOTAL_SALES], {"answer": "Total sales were 800, from 5 rows.", "findings": ["Total: 800"],
                                         "possible_explanations": ["Seasonal demand may play a part."]})
    set_provider_override(fake)
    r = ask(client, auth, small_dataset["id"])
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["execution_status"] == "completed"
    assert a["computed_result"]["summary"]["Total sales"] == 800
    assert a["explanation_source"] == "ai"
    assert a["ai_explanation"]["answer"] == "Total sales were 800, from 5 rows."
    assert any("left out" in l for l in a["ai_explanation"]["limitations"])  # engine notes always shown
    assert a["prompt_tokens"] == 200 and a["completion_tokens"] == 60
    assert a["conversation_id"] is not None
    # the explanation prompt only carries computed results
    explain_prompt = fake.calls[1][1]
    assert '"Total sales": 800' in explain_prompt


def test_invented_numbers_are_replaced(client, auth, small_dataset):
    set_provider_override(FakeProvider([TOTAL_SALES], {"answer": "Sales were 800, up 42% on last year's 563."}))
    a = ask(client, auth, small_dataset["id"]).json()
    assert a["explanation_source"] == "template"
    assert "800" in a["ai_explanation"]["answer"]
    assert "42%" not in a["ai_explanation"]["answer"]
    assert any("aren't in the computed result" in l for l in a["ai_explanation"]["limitations"])


def test_unknown_column_after_retry_becomes_unanswerable(client, auth, small_dataset):
    bad = {"status": "ok", "operation": {"operation": "summary_stat", "metric": "marketing_spend"}}
    fake = FakeProvider([bad, bad])
    set_provider_override(fake)
    a = ask(client, auth, small_dataset["id"], "What was marketing spend?").json()
    assert a["execution_status"] == "unanswerable"
    assert "no column called 'marketing_spend'" in a["ai_explanation"]["answer"]
    assert a["computed_result"] is None
    # the model was given a second chance with the list of columns
    assert "Available columns: date, region, product, sales, profit" in fake.calls[1][1]


def test_repair_loop_recovers_from_bad_json(client, auth, small_dataset):
    set_provider_override(FakeProvider([bad_json(), TOTAL_SALES], {"answer": "800 in total."}))
    a = ask(client, auth, small_dataset["id"]).json()
    assert a["execution_status"] == "completed"


def test_clarification_and_unanswerable(client, auth, small_dataset):
    set_provider_override(FakeProvider([{"status": "clarify", "clarification_question": "Sales or profit?"}]))
    a = ask(client, auth, small_dataset["id"], "Show me the numbers").json()
    assert a["execution_status"] == "clarification" and a["ai_explanation"]["answer"] == "Sales or profit?"

    set_provider_override(FakeProvider([{"status": "unanswerable", "reason": "There is no cost data.", "missing": ["cost column"]}]))
    a = ask(client, auth, small_dataset["id"], "What were costs?").json()
    assert a["execution_status"] == "unanswerable"
    assert a["ai_explanation"]["limitations"] == ["Missing from the data: cost column"]


def test_invalid_operation_from_model_fails_safely(client, auth, small_dataset):
    evil = {"status": "ok", "operation": {"operation": "python", "code": "__import__('os').system('rm -rf /')"}}
    set_provider_override(FakeProvider([evil, evil]))
    a = ask(client, auth, small_dataset["id"]).json()
    assert a["execution_status"] == "failed"
    assert a["computed_result"] is None


def test_provider_outage_keeps_nothing(client, auth, small_dataset):
    set_provider_override(FakeProvider([failing("The AI service didn't respond in time.")]))
    r = ask(client, auth, small_dataset["id"])
    assert r.status_code == 503
    assert client.get("/api/analyses", headers=auth).json()["total"] == 0
    assert client.get("/api/conversations", headers=auth).json() == []


def test_explanation_outage_still_returns_verified_numbers(client, auth, small_dataset):
    set_provider_override(FakeProvider([TOTAL_SALES], failing()))
    a = ask(client, auth, small_dataset["id"]).json()
    assert a["execution_status"] == "completed"
    assert a["explanation_source"] == "template"
    assert a["computed_result"]["summary"]["Total sales"] == 800


def test_conversation_follow_up_includes_history(client, auth, small_dataset):
    fake = FakeProvider([TOTAL_SALES], {"answer": "800."})
    set_provider_override(fake)
    first = ask(client, auth, small_dataset["id"]).json()
    second = ask(client, auth, small_dataset["id"], "And by region?", conversation_id=first["conversation_id"]).json()
    assert second["conversation_id"] == first["conversation_id"]
    intent_prompt = fake.calls[2][1]
    assert "Earlier questions" in intent_prompt and "What were total sales?" in intent_prompt
    conv = client.get(f"/api/conversations/{first['conversation_id']}", headers=auth).json()
    assert len(conv["analyses"]) == 2


def test_history_list_get_delete(client, auth, small_dataset):
    set_provider_override(FakeProvider([TOTAL_SALES], {"answer": "800."}))
    a = ask(client, auth, small_dataset["id"]).json()
    items = client.get("/api/analyses", headers=auth).json()
    assert items["total"] == 1 and items["items"][0]["answer"] == "800."
    assert client.get(f"/api/analyses?dataset_id={small_dataset['id']}&status=completed", headers=auth).json()["total"] == 1
    assert client.get("/api/analyses?search=nothing-like-this", headers=auth).json()["total"] == 0
    assert client.get(f"/api/analyses/{a['id']}", headers=auth).status_code == 200
    assert client.delete(f"/api/analyses/{a['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/analyses/{a['id']}", headers=auth).status_code == 404


def test_deleting_dataset_keeps_history(client, auth, small_dataset):
    set_provider_override(FakeProvider([TOTAL_SALES], {"answer": "800."}))
    a = ask(client, auth, small_dataset["id"]).json()
    client.delete(f"/api/datasets/{small_dataset['id']}", headers=auth)
    kept = client.get(f"/api/analyses/{a['id']}", headers=auth).json()
    assert kept["dataset_id"] is None and kept["dataset_name"] == "small"
    assert kept["computed_result"]["summary"]["Total sales"] == 800


def test_run_operation_without_ai_and_save(client, auth, small_dataset):
    r = client.post("/api/analysis/run", headers=auth, json={
        "dataset_id": small_dataset["id"], "save": True, "question": "Sales by region",
        "operation": {"operation": "group_aggregate", "group_by": ["region"], "metric": "sales"}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["result"]["summary"]["Highest group"] == "North"
    saved = client.get(f"/api/analyses/{body['analysis_id']}", headers=auth).json()
    assert saved["explanation_source"] == "template" and "North" in saved["ai_explanation"]["answer"]


def test_run_operation_rejects_unknown_column(client, auth, small_dataset):
    r = client.post("/api/analysis/run", headers=auth, json={
        "dataset_id": small_dataset["id"], "operation": {"operation": "summary_stat", "metric": "nope"}})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "column_not_found"
    assert "region" in r.json()["error"]["details"]["available_columns"]


def test_exports(client, auth):
    csv = b"name,amount\n=HYPERLINK(\"http://evil\"),5\n+cmd,7\nok,-3\n"
    d = upload_bytes(client, auth, "inj.csv", csv).json()
    r = client.post("/api/analysis/run", headers=auth, json={
        "dataset_id": d["id"], "save": True, "operation": {"operation": "filter_rows", "limit": 10}})
    aid = r.json()["analysis_id"]
    out = client.get(f"/api/analyses/{aid}/export.csv", headers=auth)
    assert out.status_code == 200 and out.headers["content-type"].startswith("text/csv")
    text = out.text
    assert "'=HYPERLINK" in text and "'+cmd" in text
    assert ",-3" in text  # real negative numbers are left alone
    pdf = client.get(f"/api/analyses/{aid}/export.pdf", headers=auth)
    assert pdf.content[:4] == b"%PDF"
    q = client.get(f"/api/datasets/{d['id']}/quality-report.pdf", headers=auth)
    assert q.content[:4] == b"%PDF" and "attachment" in q.headers["content-disposition"]


def test_conversation_pdf(client, auth, small_dataset):
    set_provider_override(FakeProvider([TOTAL_SALES], {"answer": "800."}))
    a = ask(client, auth, small_dataset["id"]).json()
    r = client.get(f"/api/conversations/{a['conversation_id']}/export.pdf", headers=auth)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"


def test_rate_limit_on_ai(client, auth, small_dataset, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "rate_limit_ai_per_minute", 2)
    set_provider_override(FakeProvider([TOTAL_SALES], {"answer": "800."}))
    assert ask(client, auth, small_dataset["id"]).status_code == 201
    assert ask(client, auth, small_dataset["id"]).status_code == 201
    r = ask(client, auth, small_dataset["id"])
    assert r.status_code == 429 and "retry_after" in r.json()["error"]["details"]


def test_question_validation(client, auth, small_dataset):
    r = client.post("/api/analysis/ask", headers=auth, json={"dataset_id": small_dataset["id"], "question": " "})
    assert r.status_code == 422
