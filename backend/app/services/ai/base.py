"""Provider-neutral interface for LLM calls.

Only the AI service layer talks to providers. Adding another provider means
implementing `LLMProvider.complete_json` and registering it in `factory.py`.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMResponse:
    content: dict
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0


class LLMProvider(Protocol):
    name: str
    model: str

    def complete_json(self, system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 1500) -> LLMResponse:
        """Return the model's reply parsed as a JSON object. Raises AIUnavailableError or AIResponseError."""
        ...


class AIResponseError(Exception):
    """The provider answered, but not with usable JSON."""
