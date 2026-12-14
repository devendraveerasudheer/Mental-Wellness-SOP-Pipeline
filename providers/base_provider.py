"""Shared request and response contracts for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class LLMRequest:
    system_prompt: str
    user_prompt: str
    task_type: str
    chapter_id: str | None = None
    revision: int = 1
    temperature: float = 0.2
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMResponse:
    content: str
    provider_name: str
    model_name: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class BaseProvider(ABC):
    provider_name: str

    @abstractmethod
    def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate a response for a validated agent request."""
        raise NotImplementedError
