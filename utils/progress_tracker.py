"""Persistent session progress tracking for strengths, weaknesses, and quiz history."""

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Literal

import streamlit as st

from config import settings
from config.settings import PASS_PERCENTAGE


def _empty_topic_record() -> dict[str, int]:
    """Return a fresh per-topic counters dictionary."""
    return {
        "practice_attempts": 0,
        "practice_correct": 0,
        "quiz_attempts": 0,
        "quiz_correct": 0,
    }


def load_performance_history(
    history_file: Path | None = None,
    quiz_history_file: Path | None = None,
) -> dict[str, Any]:
    """Load persisted topic performance and quiz history from JSON."""
    target = history_file or settings.PERFORMANCE_HISTORY_FILE
    if not target.exists():
        return {
            "topic_performance": {},
            "quiz_history": load_quiz_history(quiz_history_file),
        }

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise OSError(f"Could not read saved progress from {target}.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Saved progress in {target} is not valid JSON.") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Saved progress in {target} has an invalid structure.")

    topic_perf = raw.get("topic_performance", {})
    quiz_hist = raw.get("quiz_history", [])
    if not isinstance(topic_perf, dict) or not isinstance(quiz_hist, list):
        raise ValueError(f"Saved progress in {target} has an invalid structure.")
    if (quiz_history_file or settings.QUIZ_HISTORY_FILE).exists():
        quiz_hist = load_quiz_history(quiz_history_file)
    return {
        "topic_performance": topic_perf,
        "quiz_history": quiz_hist,
    }


def load_quiz_history(history_file: Path | None = None) -> list[dict[str, Any]]:
    """Load completed quiz records from their dedicated JSON history file."""
    target = history_file or settings.QUIZ_HISTORY_FILE
    if not target.exists():
        return []

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise OSError(f"Could not read quiz history from {target}.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Quiz history in {target} is not valid JSON.") from exc

    if not isinstance(raw, list) or not all(isinstance(item, dict) for item in raw):
        raise ValueError(f"Quiz history in {target} has an invalid structure.")
    return raw


def save_quiz_history(
    quiz_history: list[dict[str, Any]],
    history_file: Path | None = None,
) -> None:
    """Persist completed quiz records to their dedicated JSON history file."""
    target = history_file or settings.QUIZ_HISTORY_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(quiz_history, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def save_performance_history(
    topic_performance: dict[str, dict[str, int]],
    quiz_history: list[dict[str, Any]],
    history_file: Path | None = None,
) -> None:
    """Persist topic performance and quiz history to JSON."""
    target = history_file or settings.PERFORMANCE_HISTORY_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "topic_performance": topic_performance,
        "quiz_history": quiz_history,
    }
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def record_topic_attempt(
    topic: str,
    mode: Literal["practice", "quiz"],
    is_correct: bool,
    history_file: Path | None = None,
) -> None:
    """Record a single Practice or Quiz attempt and persist progress."""
    if not topic:
        return

    performance = st.session_state.setdefault("topic_performance", {})
    record = performance.setdefault(topic, _empty_topic_record())

    attempts_key = f"{mode}_attempts"
    correct_key = f"{mode}_correct"
    record[attempts_key] = record.get(attempts_key, 0) + 1
    if is_correct:
        record[correct_key] = record.get(correct_key, 0) + 1

    st.session_state.learning_recommendation = None
    save_performance_history(
        topic_performance=performance,
        quiz_history=st.session_state.get("quiz_history", []),
        history_file=history_file,
    )


def record_quiz_completion(
    student_name: str,
    topic: str,
    difficulty: str,
    level: str,
    score: int,
    total: int,
    pass_percentage: int = PASS_PERCENTAGE,
    history_file: Path | None = None,
    quiz_history_file: Path | None = None,
) -> dict[str, Any]:
    """Append a completed quiz summary entry and persist performance history."""
    safe_total = max(total, 1)
    percentage = round((score / safe_total) * 100, 1)
    now = datetime.now()
    entry = {
        "date": now.date().isoformat(),
        "timestamp": now.strftime("%Y-%m-%d %H:%M"),
        "student_name": student_name.strip() or "Learner",
        "topic": topic,
        "difficulty": difficulty,
        "level": level,
        "score": score,
        "total": total,
        "percentage": percentage,
        "passed": percentage >= pass_percentage,
    }

    quiz_history = st.session_state.setdefault("quiz_history", [])
    quiz_history.append(entry)
    save_performance_history(
        topic_performance=st.session_state.get("topic_performance", {}),
        quiz_history=quiz_history,
        history_file=history_file,
    )
    save_quiz_history(quiz_history, history_file=quiz_history_file)
    return entry


def build_fallback_recommendation(
    student_name: str,
    summary: dict[str, Any],
) -> dict[str, str]:
    """Create a deterministic study recommendation when AI output is unavailable."""
    display_name = student_name.strip() or "Learner"
    total_attempts = summary["total_attempts"]
    total_correct = summary["total_correct"]
    accuracy = summary["overall_accuracy"]
    recommended_topic = summary["recommended_next_topic"]

    if total_attempts == 0:
        return {
            "performance_summary": (
                f"Welcome, {display_name}! Start with Learn or Practice Mode "
                "to build your personalized Algebra progress profile."
            ),
            "recommended_next_lesson": recommended_topic,
            "reason": (
                "Variables are the foundation for all Class 8 Algebra topics."
            ),
            "study_tip": (
                "Read one worked example in Learn Mode before trying Practice questions."
            ),
        }

    if summary["needs_practice"]:
        weak_list = ", ".join(summary["needs_practice"])
        reason = (
            f"You scored {accuracy:.0f}% overall ({total_correct}/{total_attempts}), "
            f"and revisiting {weak_list} will strengthen your accuracy."
        )
        tip = (
            f"Switch to Learn Mode on {recommended_topic}, ask for a step-by-step "
            "example, and then solve 3 Easy practice questions."
        )
    elif summary["unattempted_topics"]:
        reason = (
            f"Great work so far ({total_correct}/{total_attempts} correct, "
            f"{accuracy:.0f}% accuracy)! You are ready to explore {recommended_topic}."
        )
        tip = (
            f"Start {recommended_topic} at Beginner/Easy to build confidence "
            "before taking the 5-question quiz."
        )
    else:
        reason = (
            f"Strong performance across all attempted topics "
            f"({total_correct}/{total_attempts} correct, {accuracy:.0f}% accuracy)!"
        )
        tip = (
            f"Try {recommended_topic} at Medium or Hard difficulty to challenge yourself."
        )

    return {
        "performance_summary": (
            f"{display_name}, you have answered {total_correct} out of "
            f"{total_attempts} questions correctly ({accuracy:.0f}% accuracy)."
        ),
        "recommended_next_lesson": recommended_topic,
        "reason": reason,
        "study_tip": tip,
    }
