"""Streamlit entry point for the mental wellness check-in."""

from __future__ import annotations

import os

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from agents.wellness_response_agent import WellnessResponseAgent
from environment import load_env_file
from providers import BaseProvider, GeminiProvider, MockProvider

PROVIDER_SECRET_NAMES = {
    "gemini": "GEMINI_API_KEY",
}


def _configured_secret(name: str) -> str:
    try:
        secret = str(st.secrets.get(name, "")).strip()
    except StreamlitSecretNotFoundError:
        secret = ""
    return secret or os.environ.get(name, "").strip()


def _create_provider(name: str, api_key: str, model_name: str | None) -> BaseProvider:
    if name == "mock":
        return MockProvider()
    if name == "gemini":
        return GeminiProvider(api_key=api_key, model_name=model_name)
    raise ValueError(f"Unsupported provider: {name!r}. Choose Gemini or mock.")


def _render_emergency_contact(title: str, description: str, number: str) -> None:
    with st.container(border=True):
        details_column, call_column = st.columns([2, 1], vertical_alignment="center")
        with details_column:
            st.markdown(f"**{title}**")
            st.caption(description)
        with call_column:
            st.link_button(f"Call {number}", f"tel:{number}")


def main() -> None:
    load_env_file()
    st.set_page_config(
        page_title="Mental Wellness Check-In",
        page_icon="💬",
        layout="centered",
    )
    st.title("Mental Wellness Check-In")
    st.write(
        "Describe what has been on your mind. You’ll receive a brief, non-diagnostic "
        "reflection and, if useful, an optional general coping suggestion."
    )
    st.info(
        "This tool cannot diagnose a mental-health condition or replace professional care. "
        "Avoid entering names or identifying details."
    )
    with st.sidebar:
        st.header("AI provider")
        provider_options = ["mock", "gemini"]
        configured_provider = next(
            (
                provider
                for provider, secret_name in PROVIDER_SECRET_NAMES.items()
                if _configured_secret(secret_name)
            ),
            "mock",
        )
        provider_name = st.selectbox(
            "Provider",
            options=provider_options,
            index=provider_options.index(configured_provider),
        )
        api_key = ""
        model_name = None
        if provider_name != "mock":
            secret_name = PROVIDER_SECRET_NAMES[provider_name]
            api_key = _configured_secret(secret_name)
            api_key = st.text_input(
                f"{secret_name} (optional if configured in Secrets)",
                value="",
                type="password",
            ) or api_key
            model_name = st.text_input("Model override (optional)", value="").strip() or None

        if provider_name == "mock":
            st.caption(
                "Mock mode uses simple keyword matching to offer a general reflection. "
                "It is not AI and may miss context or nuance; choose a configured live "
                "provider for a more tailored response."
            )
        else:
            st.caption(
                "Your statement is sent to the selected AI provider for this response "
                "and is not saved by this app."
            )

        st.divider()
        st.subheader("Support in India")
        _render_emergency_contact(
            "India Emergency",
            "24/7 national emergency response",
            "112",
        )
        _render_emergency_contact(
            "Tele-MANAS",
            "24/7 mental health tele-support",
            "14416",
        )
        st.caption(
            "For immediate danger in India, call 112. Outside India, contact your "
            "local emergency services."
        )

    with st.form("wellness_check_in"):
        statement = st.text_area(
            "What would you like to share?",
            placeholder="Write a few sentences about how you have been feeling...",
            max_chars=3000,
            height=160,
        )
        submitted = st.form_submit_button("Get a brief reflection", type="primary")

    if submitted:
        if not statement.strip():
            st.error("Enter a statement so the app can respond.")
        elif provider_name != "mock" and not api_key:
            st.error(f"Configure `{PROVIDER_SECRET_NAMES[provider_name]}` or enter an API key.")
        else:
            try:
                provider = _create_provider(provider_name, api_key, model_name)
                with st.spinner("Preparing a brief response..."):
                    response = WellnessResponseAgent(provider).respond(statement)
                st.subheader("A brief reflection")
                st.markdown(response)
                if provider_name == "mock":
                    st.caption(
                        "Mock response uses simple keyword matching and may miss context."
                    )
                st.caption(
                    "If you may hurt yourself or someone else, or are in immediate danger, "
                    "contact local emergency services or a trusted person nearby now."
                )
            except (OSError, RuntimeError, ValueError) as exc:
                st.error(f"The response could not be generated: {exc}")


if __name__ == "__main__":
    main()
