import unittest

from agents.wellness_response_agent import WellnessResponseAgent
from providers.base_provider import BaseProvider, LLMRequest, LLMResponse
from providers.mock_provider import MockProvider


class RecordingProvider(BaseProvider):
    provider_name = "test"

    def __init__(self, content: str) -> None:
        self.content = content
        self.request = None

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.request = request
        return LLMResponse(
            content=self.content,
            provider_name=self.provider_name,
            model_name="test-model",
        )


class WellnessResponseAgentTests(unittest.TestCase):
    def test_sends_statement_as_wellness_response_and_returns_concise_content(self) -> None:
        provider = RecordingProvider("**Possible concern:** Stress.\n\n**Optional next step:** Pause.")

        result = WellnessResponseAgent(provider).respond("I have been feeling overwhelmed.")

        self.assertEqual(result, provider.content)
        self.assertEqual(provider.request.task_type, "wellness_response")
        self.assertIn("I have been feeling overwhelmed.", provider.request.user_prompt)
        self.assertNotIn("SOP", result)

    def test_rejects_empty_or_oversized_statement(self) -> None:
        provider = RecordingProvider("unused")
        agent = WellnessResponseAgent(provider)

        with self.assertRaises(ValueError):
            agent.respond("  ")
        with self.assertRaises(ValueError):
            agent.respond("x" * 3001)
        self.assertIsNone(provider.request)

    def test_rejects_empty_provider_response(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "empty response"):
            WellnessResponseAgent(RecordingProvider("  ")).respond("I feel anxious.")

    def test_rejects_provider_response_that_is_too_long(self) -> None:
        long_response = "word " * 121
        with self.assertRaisesRegex(RuntimeError, "120-word limit"):
            WellnessResponseAgent(RecordingProvider(long_response)).respond("I feel anxious.")

    def test_mock_provider_tailors_reflection_to_statement_keywords(self) -> None:
        agent = WellnessResponseAgent(MockProvider())

        stress_response = agent.respond("I feel overwhelmed by work deadlines.")
        lonely_response = agent.respond("I have been feeling lonely lately.")

        self.assertIn("demands stack up", stress_response)
        self.assertIn("one small task", stress_response)
        self.assertIn("need for more connection", lonely_response)
        self.assertIn("someone you trust", lonely_response)
        self.assertNotEqual(stress_response, lonely_response)

    def test_mock_provider_uses_cautious_fallback_without_matching_keywords(self) -> None:
        response = WellnessResponseAgent(MockProvider()).respond(
            "I am not sure what to make of today."
        )

        self.assertIn("not enough detail", response)
        self.assertIn("one thing you need", response)

    def test_mock_provider_prioritizes_immediate_safety_guidance(self) -> None:
        response = WellnessResponseAgent(MockProvider()).respond(
            "I am thinking about hurting myself."
        )

        self.assertIn("local emergency services", response)
        self.assertIn("trusted person nearby", response)


if __name__ == "__main__":
    unittest.main()
