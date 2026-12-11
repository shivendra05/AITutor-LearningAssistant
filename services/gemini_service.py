"""Gemini API client wrapper and content generation helper."""

import time

from google import genai
import streamlit as st

from config.settings import MODEL_NAME, get_gemini_api_key

_TRANSIENT_MARKERS = ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED")


class GeminiServiceError(RuntimeError):
    """Raised when a Gemini request cannot be completed."""


@st.cache_resource
def get_gemini_client(api_key: str) -> genai.Client:
    """Create and cache a Gemini API client for the provided API key."""
    return genai.Client(api_key=api_key)


def _is_transient_error(exc: Exception) -> bool:
    """Return True when the exception looks like a temporary rate/load error."""
    message = str(exc).upper()
    return any(marker in message for marker in _TRANSIENT_MARKERS)


def generate_content(
    prompt: str,
    api_key: str | None = None,
    model_name: str = MODEL_NAME,
    max_attempts: int = 3,
    retry_delay: float = 1.5,
) -> str:
    """Send a prompt to Gemini with brief retries on transient 429/503 errors."""
    resolved_key = api_key or get_gemini_api_key()
    if not resolved_key:
        raise ValueError(
            "Gemini API key not found. Configure GEMINI_API_KEY in .env or Streamlit secrets."
        )
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least one.")
    if retry_delay < 0:
        raise ValueError("retry_delay cannot be negative.")

    try:
        client = get_gemini_client(resolved_key)
    except Exception as exc:
        raise GeminiServiceError(f"Could not initialize Gemini: {exc}") from exc
    for attempt in range(max_attempts):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            generated_text = (response.text or "").strip()
            if not generated_text:
                raise GeminiServiceError("Gemini returned an empty response.")
            return generated_text
        except Exception as exc:
            if isinstance(exc, GeminiServiceError):
                raise
            if attempt < max_attempts - 1 and _is_transient_error(exc):
                time.sleep(retry_delay * (attempt + 1))
                continue
            raise GeminiServiceError(f"Gemini request failed: {exc}") from exc

    raise GeminiServiceError("Gemini request failed after all retry attempts.")
