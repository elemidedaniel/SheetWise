"""Fake LLM providers for tests. No network calls."""

from app.core.errors import AIUnavailableError
from app.services.ai.base import AIResponseError, LLMResponse


class FakeProvider:
    name = "fake"
    model = "fake-model"

    def __init__(self, intents, explanation=None):
        self.intents = list(intents)
        self.explanation = explanation or {"answer": "Done.", "findings": []}
        self.calls = []

    def complete_json(self, system, user, *, temperature=0.0, max_tokens=1500):
        self.calls.append((system, user))
        if "structured analysis request" in system:
            item = self.intents.pop(0) if len(self.intents) > 1 else self.intents[0]
        else:
            item = self.explanation
        if isinstance(item, Exception):
            raise item
        if callable(item):
            item = item(user)
        return LLMResponse(content=item, model=self.model, prompt_tokens=100, completion_tokens=30, latency_ms=5)


def failing(message="down"):
    return AIUnavailableError(message)


def bad_json():
    return AIResponseError("bad json")
