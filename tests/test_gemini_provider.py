import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from providers.base_provider import LLMRequest
from providers.gemini_provider import GeminiProvider


class GeminiProviderTests(unittest.TestCase):
    def test_default_model_uses_the_recommended_current_model(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            provider = GeminiProvider(api_key="test-key")

        self.assertEqual(provider.model_name, "gemini-3.5-flash-lite")

    def test_invalid_api_key_error_explains_how_to_fix_configuration(self) -> None:
        body = json.dumps(
            {
                "error": {
                    "code": 400,
                    "message": "API key not valid. Please pass a valid API key.",
                    "details": [{"reason": "API_KEY_INVALID"}],
                }
            }
        ).encode()
        http_error = HTTPError(
            "https://example.invalid",
            400,
            "Bad Request",
            hdrs=None,
            fp=io.BytesIO(body),
        )
        request = LLMRequest(
            system_prompt="Be supportive.",
            user_prompt="I feel stressed.",
            task_type="wellness_response",
        )

        with patch("urllib.request.urlopen", side_effect=http_error):
            with self.assertRaisesRegex(RuntimeError, "Google AI Studio") as raised:
                GeminiProvider(api_key="invalid-key").generate(request)

        self.assertIn("Streamlit Secrets", str(raised.exception))
        self.assertNotIn("invalid-key", str(raised.exception))

    def test_unavailable_model_error_explains_override_fix(self) -> None:
        body = json.dumps(
            {
                "error": {
                    "code": 404,
                    "message": "This model is no longer available to new users.",
                    "status": "NOT_FOUND",
                }
            }
        ).encode()
        http_error = HTTPError(
            "https://example.invalid",
            404,
            "Not Found",
            hdrs=None,
            fp=io.BytesIO(body),
        )
        request = LLMRequest(
            system_prompt="Be supportive.",
            user_prompt="I feel stressed.",
            task_type="wellness_response",
        )

        with patch("urllib.request.urlopen", side_effect=http_error):
            with self.assertRaisesRegex(RuntimeError, "GEMINI_MODEL") as raised:
                GeminiProvider(api_key="test-key", model_name="gemini-2.5-flash").generate(
                    request
                )

        self.assertIn("gemini-3.5-flash-lite", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
