"""Groq provider using its OpenAI-compatible chat completions endpoint."""

import json
import logging
import random
import time

import httpx

from app.core.errors import AIUnavailableError
from app.services.ai.base import AIResponseError, LLMResponse

logger = logging.getLogger("sheetwise.ai")
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}


class GroqProvider:
    name = "groq"

    def __init__(self, api_key: str, model: str, base_url: str, timeout: float = 30.0, max_retries: int = 2,
                 reasoning_effort: str | None = None, client: httpx.Client | None = None):
        if not api_key:
            raise AIUnavailableError("AI analysis isn't configured. Add a GROQ_API_KEY to the server's environment.")
        self.model = model
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self._timeout = timeout
        self._max_retries = max_retries
        self._reasoning_effort = reasoning_effort
        self._client = client or httpx.Client(timeout=timeout)

    def _payload(self, system: str, user: str, temperature: float, max_tokens: int) -> dict:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": temperature,
            "max_completion_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        if self._reasoning_effort and self.model.startswith("openai/gpt-oss"):
            payload["reasoning_effort"] = self._reasoning_effort
        return payload

    def complete_json(self, system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 1500) -> LLMResponse:
        payload = self._payload(system, user, temperature, max_tokens)
        attempt = 0
        start = time.monotonic()
        while True:
            attempt += 1
            try:
                resp = self._client.post(self._url, headers=self._headers, json=payload, timeout=self._timeout)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                logger.warning("Groq request failed (%s), attempt %d", exc.__class__.__name__, attempt)
                if attempt <= self._max_retries:
                    self._sleep(attempt)
                    continue
                raise AIUnavailableError("The AI service didn't respond in time. Your question was kept, so you can try again.") from exc

            if resp.status_code in RETRY_STATUS and attempt <= self._max_retries:
                logger.warning("Groq returned %d, attempt %d", resp.status_code, attempt)
                retry_after = resp.headers.get("retry-after")
                self._sleep(attempt, float(retry_after) if retry_after and retry_after.replace(".", "").isdigit() else None)
                continue
            if resp.status_code == 401:
                raise AIUnavailableError("The AI service rejected the API key. Check GROQ_API_KEY on the server.")
            if resp.status_code == 404 or (resp.status_code == 400 and "model" in resp.text.lower() and "decommission" in resp.text.lower()):
                raise AIUnavailableError(f"The configured AI model '{self.model}' isn't available. Set GROQ_MODEL to a current Groq model.")
            if resp.status_code == 429:
                raise AIUnavailableError("The AI service is rate limiting requests right now. Wait a minute and try again.")
            if resp.status_code >= 400:
                logger.error("Groq error status %d", resp.status_code)
                raise AIUnavailableError("The AI service returned an error. Your question was kept, so you can try again.")
            break

        latency = int((time.monotonic() - start) * 1000)
        try:
            body = resp.json()
            message = body["choices"][0]["message"]
            text = message.get("content") or ""
            content = json.loads(text)
            if not isinstance(content, dict):
                raise ValueError("not an object")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIResponseError("The AI reply wasn't valid JSON.") from exc
        usage = body.get("usage") or {}
        return LLMResponse(
            content=content,
            model=body.get("model") or self.model,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            latency_ms=latency,
        )

    @staticmethod
    def _sleep(attempt: int, retry_after: float | None = None) -> None:
        delay = retry_after if retry_after is not None else min(8.0, 0.5 * 2 ** (attempt - 1)) + random.uniform(0, 0.25)
        time.sleep(min(delay, 10.0))
