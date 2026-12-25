from app.core.config import get_settings
from app.core.errors import AIUnavailableError
from app.services.ai.base import LLMProvider

_override: LLMProvider | None = None


def set_provider_override(provider: LLMProvider | None) -> None:
    """Used by tests and evaluations to inject a fake provider."""
    global _override
    _override = provider


def ai_available() -> bool:
    return _override is not None or get_settings().ai_enabled


def get_provider() -> LLMProvider:
    if _override is not None:
        return _override
    settings = get_settings()
    if settings.ai_provider != "groq":
        raise AIUnavailableError(f"Unknown AI provider '{settings.ai_provider}'.")
    if not settings.groq_api_key:
        raise AIUnavailableError(
            "AI analysis isn't configured on this server. Uploading, previews, quality reports and charts still work. "
            "To enable questions, add GROQ_API_KEY to the backend environment."
        )
    from app.services.ai.groq_provider import GroqProvider

    return GroqProvider(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        base_url=settings.groq_base_url,
        timeout=settings.ai_timeout_seconds,
        max_retries=settings.ai_max_retries,
        reasoning_effort=settings.groq_reasoning_effort,
    )


def estimate_cost(prompt_tokens: int, completion_tokens: int) -> float:
    s = get_settings()
    return round(
        prompt_tokens / 1e6 * s.ai_input_cost_per_million + completion_tokens / 1e6 * s.ai_output_cost_per_million, 6
    )
