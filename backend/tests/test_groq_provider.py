import json

import httpx
import pytest

from app.core.errors import AIUnavailableError
from app.services.ai import groq_provider
from app.services.ai.base import AIResponseError
from app.services.ai.groq_provider import GroqProvider


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(groq_provider.time, "sleep", lambda s: None)


def make(handler, **kw):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GroqProvider(api_key="test", model=kw.pop("model", "openai/gpt-oss-120b"), base_url="https://api.groq.test/openai/v1",
                        client=client, max_retries=2, reasoning_effort="low", **kw)


def ok_body(content: dict):
    return {"model": "openai/gpt-oss-120b", "choices": [{"message": {"content": json.dumps(content)}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 40}}


def test_success_parses_json_and_usage():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json=ok_body({"status": "ok"}))

    resp = make(handler).complete_json("sys", "user")
    assert resp.content == {"status": "ok"}
    assert resp.prompt_tokens == 120 and resp.completion_tokens == 40
    assert seen["auth"] == "Bearer test"
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert seen["body"]["reasoning_effort"] == "low"


def test_reasoning_effort_only_for_models_that_take_it():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=ok_body({}))

    make(handler, model="qwen/qwen3.6-27b").complete_json("s", "u")
    assert "reasoning_effort" not in seen["body"]


def test_retries_transient_errors_then_succeeds():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, json={"error": "busy"})
        return httpx.Response(200, json=ok_body({"x": 1}))

    assert make(handler).complete_json("s", "u").content == {"x": 1}
    assert calls["n"] == 3


def test_gives_up_after_retries():
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(AIUnavailableError, match="didn't respond in time"):
        make(handler).complete_json("s", "u")


def test_bad_key_and_bad_model_messages():
    with pytest.raises(AIUnavailableError, match="rejected the API key"):
        make(lambda r: httpx.Response(401, json={})).complete_json("s", "u")
    with pytest.raises(AIUnavailableError, match="GROQ_MODEL"):
        make(lambda r: httpx.Response(404, json={})).complete_json("s", "u")


def test_non_json_reply_raises_response_error():
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "Sure! Here is your answer."}}]})

    with pytest.raises(AIResponseError):
        make(handler).complete_json("s", "u")


def test_missing_key_refuses_to_build():
    with pytest.raises(AIUnavailableError):
        GroqProvider(api_key="", model="m", base_url="https://x")
