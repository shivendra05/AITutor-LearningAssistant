"""Scoring and answer evaluation helpers for Practice and Quiz modes."""

from typing import Any

from config.settings import PASS_PERCENTAGE


def evaluate_mcq_answer(
    question: dict[str, Any],
    selected_index: int,
) -> dict[str, Any]:
    """Evaluate a selected multiple-choice option against the correct answer."""
    correct_index = question["answer_index"]
    is_correct = selected_index == correct_index

    return {
        "is_correct": is_correct,
        "selected_index": selected_index,
        "correct_index": correct_index,
        "correct_answer": question["options"][correct_index],
        "explanation": question["explanation"],
    }


def calculate_quiz_summary(
    correct: int,
    total: int,
    pass_percentage: int = PASS_PERCENTAGE,
) -> dict[str, Any]:
    """Compute quiz totals, percentage score, and pass/fail status."""
    safe_total = max(total, 0)
    incorrect = max(safe_total - correct, 0)
    percentage = (correct / safe_total) * 100 if safe_total > 0 else 0.0

    return {
        "correct": correct,
        "total": safe_total,
        "incorrect": incorrect,
        "percentage": percentage,
        "passed": percentage >= pass_percentage,
    }
