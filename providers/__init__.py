"""Provider factory and exports."""

from __future__ import annotations

from providers.base_provider import BaseProvider, LLMRequest, LLMResponse
from providers.gemini_provider import GeminiProvider
from providers.mock_provider import MockProvider


def create_provider(
    provider_name: str,
    model_name: str | None = None,
    seed: int = 42,
    simulate_revision: bool = False,
) -> BaseProvider:
    """Instantiate mock or live LLM provider."""
    normalized = provider_name.strip().lower()
    if normalized == "mock":
        return MockProvider(
            model_name=model_name or "mock-deterministic-v1",
            seed=seed,
            simulate_revision=simulate_revision,
        )
    if normalized == "gemini":
        return GeminiProvider(model_name=model_name)
    raise ValueError(
        f"Unknown provider {provider_name!r}. "
        "Supported: 'mock' and 'gemini'."
    )


__all__ = [
    "BaseProvider",
    "LLMRequest",
    "LLMResponse",
    "MockProvider",
    "GeminiProvider",
    "create_provider",
]
