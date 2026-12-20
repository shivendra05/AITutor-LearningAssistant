"""Classify student questions and decide whether another Algebra topic fits better."""

from typing import Any

from config.settings import TOPICS
from core.prompts import build_topic_classification_prompt
from core.question_validator import parse_json_response
from services import gemini_service

CONFIDENT_TOPIC_THRESHOLD = 0.75
_QUESTION_TYPES = {
    "definition",
    "identify",
    "simplify",
    "equation_structure",
    "solve_equation",
    "word_problem",
    "other",
}


def validate_topic_classification(data: Any) -> dict[str, Any]:
    """Validate the classifier output before it can affect selected topic state."""
    if not isinstance(data, dict):
        raise ValueError("Invalid topic-classification response.")

    subject = data.get("subject")
    topic = data.get("primary_topic")
    question_type = data.get("question_type")
    compatible = data.get("compatible_with_selected_topic")
    confidence = data.get("confidence")
    reason = data.get("reason")

    if not isinstance(subject, str) or subject not in {"Mathematics", "Other"}:
        raise ValueError("Topic classifier returned an unsupported subject.")
    if topic is not None and topic not in TOPICS:
        raise ValueError("Topic classifier returned an unsupported Algebra topic.")
    if subject == "Mathematics" and topic is None:
        raise ValueError("Topic classifier did not identify an Algebra topic.")
    if subject == "Other" and (topic is not None or compatible):
        raise ValueError("Out-of-scope classification has inconsistent topic data.")
    if not isinstance(question_type, str) or question_type not in _QUESTION_TYPES:
        raise ValueError("Topic classifier returned an unsupported question type.")
    if not isinstance(compatible, bool):
        raise ValueError("Topic compatibility must be a boolean.")
    if (
        not isinstance(confidence, (int, float))
        or isinstance(confidence, bool)
        or not 0 <= confidence <= 1
    ):
        raise ValueError("Topic-classification confidence must be from zero to one.")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
        raise ValueError("Topic-classification reason must contain 1 to 500 characters.")

    return {
        "subject": subject,
        "primary_topic": topic,
        "question_type": question_type,
        "compatible_with_selected_topic": compatible,
        "confidence": float(confidence),
        "reason": reason.strip(),
    }


def classify_student_question(
    question: str,
    selected_topic: str,
    language: str = "English",
) -> dict[str, Any]:
    """Classify a student's learning goal independently from answer generation."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("A non-empty student question is required for classification.")
    if selected_topic not in TOPICS:
        raise ValueError(f"Unsupported selected topic: {selected_topic}")

    prompt = build_topic_classification_prompt(question, selected_topic, language)
    raw_response = gemini_service.generate_content(prompt)
    return validate_topic_classification(parse_json_response(raw_response))


def should_suggest_topic(
    classification: dict[str, Any],
    selected_topic: str,
) -> bool:
    """Return whether a confident, incompatible question merits a topic suggestion."""
    return bool(
        classification["subject"] == "Mathematics"
        and classification["primary_topic"] != selected_topic
        and not classification["compatible_with_selected_topic"]
        and classification["confidence"] >= CONFIDENT_TOPIC_THRESHOLD
    )
