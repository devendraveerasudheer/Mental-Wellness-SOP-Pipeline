"""Creates a concise, non-diagnostic response to a personal wellness statement."""

from __future__ import annotations

from prompts import load_prompt
from providers.base_provider import BaseProvider, LLMRequest

MAX_STATEMENT_LENGTH = 3000
MAX_RESPONSE_WORDS = 120


class WellnessResponseAgent:
    """Uses a configured provider to reflect a possible concern without diagnosing."""

    def __init__(self, provider: BaseProvider) -> None:
        self.provider = provider

    def respond(self, statement: str) -> str:
        cleaned_statement = statement.strip()
        if not cleaned_statement:
            raise ValueError("A statement is required.")
        if len(cleaned_statement) > MAX_STATEMENT_LENGTH:
            raise ValueError(
                f"The statement must be {MAX_STATEMENT_LENGTH} characters or fewer."
            )

        response = self.provider.generate(
            LLMRequest(
                system_prompt=load_prompt("wellness_response_prompt.txt"),
                user_prompt=(
                    "Respond to this statement without treating it as a clinical "
                    "assessment:\n\n"
                    f"{cleaned_statement}"
                ),
                task_type="wellness_response",
                temperature=0.2,
            )
        )
        content = response.content.strip()
        if not content:
            raise RuntimeError("The provider returned an empty response.")
        if len(content.split()) > MAX_RESPONSE_WORDS:
            raise RuntimeError(
                f"The provider response exceeded the {MAX_RESPONSE_WORDS}-word limit."
            )
        return content
