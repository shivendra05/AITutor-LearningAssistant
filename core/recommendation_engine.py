"""Personalized learning recommendation generator with deterministic fallback."""

from typing import Any

from core.prompts import build_recommendation_prompt
from core.question_validator import parse_json_response, validate_recommendation
from services import gemini_service


def generate_learning_recommendation(
    student_name: str,
    level: str,
    summary: dict[str, Any],
    language: str = "English",
) -> dict[str, str]:
    """Generate a personalized study recommendation from tracked performance."""
    prompt = build_recommendation_prompt(
        student_name=student_name,
        level=level,
        summary=summary,
        language=language,
    )
    raw_response = gemini_service.generate_content(prompt)
    parsed = parse_json_response(raw_response)
    recommendation = validate_recommendation(parsed)
    suggested_topic = summary.get("recommended_next_topic")
    if recommendation["recommended_next_lesson"] != suggested_topic:
        raise ValueError(
            "AI recommendation did not match the next topic selected from performance."
        )
    return recommendation
