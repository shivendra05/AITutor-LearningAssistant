"""Translation helpers for preserving and localizing tutor conversations."""

import json
from typing import Any

from config.settings import SUPPORTED_LANGUAGES
from core.prompts import build_conversation_translation_prompt
from core.question_validator import strip_markdown_code_fences
from services import gemini_service


def translate_conversation_texts(
    contents: list[str],
    source_language: str,
    target_language: str,
) -> list[str]:
    """Translate conversation entries and validate a complete ordered response."""
    if source_language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported source language: {source_language}")
    if target_language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported target language: {target_language}")
    if source_language == target_language:
        raise ValueError("Source and target languages must be different.")
    if not contents:
        return []

    prompt = build_conversation_translation_prompt(
        contents,
        source_language,
        target_language,
    )
    raw_response = gemini_service.generate_content(prompt)
    try:
        payload: Any = json.loads(strip_markdown_code_fences(raw_response))
    except (TypeError, ValueError) as exc:
        raise ValueError("The conversation translation was not valid JSON.") from exc

    translations = payload.get("translations") if isinstance(payload, dict) else None
    if not isinstance(translations, list) or len(translations) != len(contents):
        raise ValueError("The conversation translation did not include every message.")

    translated_by_id: dict[int, str] = {}
    for item in translations:
        if not isinstance(item, dict):
            raise ValueError("The conversation translation contained an invalid entry.")
        message_id = item.get("id")
        text = item.get("text")
        if (
            type(message_id) is not int
            or not 0 <= message_id < len(contents)
            or message_id in translated_by_id
            or not isinstance(text, str)
            or not text.strip()
        ):
            raise ValueError("The conversation translation contained an invalid entry.")
        translated_by_id[message_id] = text

    if len(translated_by_id) != len(contents):
        raise ValueError("The conversation translation did not include every message.")
    return [translated_by_id[index] for index in range(len(contents))]
