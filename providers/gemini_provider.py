"""Google Gemini provider using the Generative Language REST API."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from providers.base_provider import BaseProvider, LLMRequest, LLMResponse


class GeminiProvider(BaseProvider):
    provider_name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
    ) -> None:
        self.api_key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is required for the Gemini provider."
            )
        self.model_name = model_name or os.environ.get(
            "GEMINI_MODEL", "gemini-3.5-flash-lite"
        )

    def generate(self, request: LLMRequest) -> LLMResponse:
        model = urllib.parse.quote(self.model_name, safe="")
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={urllib.parse.quote(self.api_key, safe='')}"
        )
        payload = {
            "systemInstruction": {
                "parts": [{"text": request.system_prompt}],
            },
            "contents": [
                {"role": "user", "parts": [{"text": request.user_prompt}]},
            ],
            "generationConfig": {"temperature": request.temperature},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                error_body = json.loads(detail)
            except json.JSONDecodeError:
                error_body = {}
            error = error_body.get("error", {}) if isinstance(error_body, dict) else {}
            details = error.get("details", []) if isinstance(error, dict) else []
            message = error.get("message", "") if isinstance(error, dict) else ""
            invalid_key = isinstance(details, list) and any(
                isinstance(item, dict) and item.get("reason") == "API_KEY_INVALID"
                for item in details
            )
            if invalid_key:
                raise RuntimeError(
                    "Gemini rejected GEMINI_API_KEY as invalid. Create or copy a valid "
                    "key in Google AI Studio, then replace the key in the sidebar or "
                    "Streamlit Secrets (App settings -> Secrets)."
                ) from exc
            if (
                exc.code == 404
                and isinstance(message, str)
                and "no longer available" in message.casefold()
            ):
                raise RuntimeError(
                    f"Gemini model {self.model_name!r} is no longer available. Clear "
                    "the sidebar model override and any `GEMINI_MODEL` environment "
                    "setting, or set either to `gemini-3.5-flash-lite`."
                ) from exc
            raise RuntimeError(f"Gemini API HTTP {exc.code}: {detail}") from exc

        candidates = body.get("candidates", [])
        if not candidates:
            raise RuntimeError("Gemini API returned no response candidates.")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "\n".join(
            part["text"] for part in parts if isinstance(part.get("text"), str)
        )
        if not text:
            raise RuntimeError("Gemini API returned an empty text response.")

        usage = body.get("usageMetadata", {})
        return LLMResponse(
            content=text,
            provider_name=self.provider_name,
            model_name=self.model_name,
            prompt_tokens=int(usage.get("promptTokenCount", 0)),
            completion_tokens=int(usage.get("candidatesTokenCount", 0)),
        )
