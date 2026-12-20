"""Question generation with Python validation, deduplication, and shuffling."""

from typing import Any

from config.settings import QUIZ_LENGTH
from core.prompts import (
    EQUATION_VERIFICATION_TOPICS,
    build_practice_question_prompt,
    build_quiz_prompt,
)
from core.question_validator import (
    QuestionVerificationError,
    parse_json_response,
    shuffle_question_options,
    validate_question,
    validate_quiz_questions,
    verify_algebra_answer,
)
from services import gemini_service
from services.visual_service import build_question_visuals
from utils.question_memory import is_duplicate_question

def generate_practice_question(
    topic: str,
    difficulty: str,
    level: str,
    recent_questions: list[str] | None = None,
    max_retries: int = 2,
    language: str = "English",
) -> dict[str, Any]:
    """Generate a validated, deduplicated, option-shuffled practice question."""
    avoid_list = list(recent_questions or [])
    last_verification_error: QuestionVerificationError | None = None
    verification_feedback: str | None = None

    for _ in range(max_retries + 1):
        prompt = build_practice_question_prompt(
            topic=topic,
            difficulty=difficulty,
            level=level,
            recent_questions=avoid_list,
            verification_feedback=verification_feedback,
            language=language,
        )
        raw_response = gemini_service.generate_content(prompt)
        raw_question = parse_json_response(raw_response)
        question = validate_question(raw_question)
        if topic in EQUATION_VERIFICATION_TOPICS:
            try:
                verify_algebra_answer(question, required=True)
            except QuestionVerificationError as exc:
                last_verification_error = exc
                verification_feedback = str(exc)
                continue
        else:
            question.pop("verification", None)

        if not is_duplicate_question(question["question"], avoid_list):
            question.update(build_question_visuals(raw_question, question))
            return shuffle_question_options(question)
        avoid_list.append(question["question"])

    if last_verification_error is not None:
        raise last_verification_error
    raise ValueError(
        "Could not generate a unique practice question after all retry attempts."
    )


def _has_quiz_duplicates(
    questions: list[dict[str, Any]],
    recent_questions: list[str],
) -> bool:
    """Return True if any quiz question repeats history or another question in the batch."""
    seen = list(recent_questions)
    for question in questions:
        text = question["question"]
        if is_duplicate_question(text, seen):
            return True
        seen.append(text)
    return False


def generate_quiz_questions(
    topic: str,
    difficulty: str,
    level: str,
    quiz_length: int = QUIZ_LENGTH,
    recent_questions: list[str] | None = None,
    max_retries: int = 1,
    language: str = "English",
) -> list[dict[str, Any]]:
    """Generate a validated, deduplicated, option-shuffled quiz in one JSON response."""
    avoid_list = list(recent_questions or [])
    last_verification_error: QuestionVerificationError | None = None
    verification_feedback: str | None = None

    for _ in range(max_retries + 1):
        prompt = build_quiz_prompt(
            topic=topic,
            difficulty=difficulty,
            level=level,
            quiz_length=quiz_length,
            recent_questions=avoid_list,
            verification_feedback=verification_feedback,
            language=language,
        )
        raw_response = gemini_service.generate_content(prompt)
        raw_payload = parse_json_response(raw_response)
        questions = validate_quiz_questions(
            raw_payload,
            expected_length=quiz_length,
        )

        if topic in EQUATION_VERIFICATION_TOPICS:
            try:
                for question in questions:
                    verify_algebra_answer(question, required=True)
            except QuestionVerificationError as exc:
                last_verification_error = exc
                verification_feedback = str(exc)
                continue
        else:
            for question in questions:
                question.pop("verification", None)

        if not _has_quiz_duplicates(questions, avoid_list):
            raw_questions = raw_payload.get("questions", [])
            for question, raw_question in zip(questions, raw_questions):
                question.update(build_question_visuals(raw_question, question))
            return [shuffle_question_options(question) for question in questions]
        avoid_list.extend(question["question"] for question in questions)

    if last_verification_error is not None:
        raise last_verification_error
    raise ValueError(
        "Could not generate a quiz with unique questions after all retry attempts."
    )
