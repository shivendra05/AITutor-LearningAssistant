"""Business logic and state transitions for Practice Mode."""

from typing import Any

import streamlit as st

from config.settings import DIFFICULTY_LEVELS
from services.question_generator import generate_practice_question
from utils.progress_tracker import record_topic_attempt
from utils.question_memory import get_asked_questions, record_asked_question
from utils.scoring import evaluate_mcq_answer
from utils.session_state import reset_practice_state

_TOPIC_FEEDBACK = {
    "Variables": "A variable represents an unknown or changing value.",
    "Algebraic Expressions": "Identify each term, coefficient, and constant before simplifying.",
    "Linear Equations": "A linear equation has a variable whose highest power is one.",
    "Solving Equations": "Keep both sides balanced by doing the same operation to each side.",
    "Algebra Word Problems": "Translate the important quantities and relationships into an equation.",
}


def ensure_practice_topic(topic: str) -> None:
    """Reset practice state when the active topic changes."""
    if st.session_state.practice_topic != topic:
        reset_practice_state()
        st.session_state.practice_topic = topic


def get_effective_practice_difficulty(
    base_difficulty: str,
    auto_adjust: bool,
) -> str:
    """Return active Practice difficulty, initializing auto-progression if enabled."""
    if not auto_adjust:
        return base_difficulty

    if st.session_state.get("practice_difficulty") not in DIFFICULTY_LEVELS:
        st.session_state.practice_difficulty = base_difficulty
    return st.session_state.practice_difficulty


def _step_difficulty(current: str, delta: int) -> str:
    """Move difficulty up (+1) or down (-1) within DIFFICULTY_LEVELS."""
    idx = DIFFICULTY_LEVELS.index(current) if current in DIFFICULTY_LEVELS else 0
    next_idx = max(0, min(len(DIFFICULTY_LEVELS) - 1, idx + delta))
    return DIFFICULTY_LEVELS[next_idx]


def start_new_practice_question(
    topic: str,
    difficulty: str,
    level: str,
) -> dict[str, Any]:
    """Generate, remember, and store a new practice question in session state."""
    recent_questions = get_asked_questions(topic)
    question = generate_practice_question(
        topic=topic,
        difficulty=difficulty,
        level=level,
        recent_questions=recent_questions,
    )
    record_asked_question(topic, question["question"])
    st.session_state.practice_question = question
    st.session_state.practice_feedback = None
    st.session_state.practice_question_attempts = 0
    st.session_state.practice_show_hint = False
    st.session_state.practice_difficulty_notice = None
    return question


def submit_practice_answer(
    selected_index: int,
    auto_adjust: bool = False,
    base_difficulty: str = "Easy",
) -> dict[str, Any]:
    """Evaluate the selected practice answer, update accuracy, and adjust difficulty."""
    question = st.session_state.practice_question
    topic = st.session_state.practice_topic or ""
    evaluation = evaluate_mcq_answer(question, selected_index)

    st.session_state.practice_attempts += 1
    st.session_state.practice_question_attempts += 1
    question_attempts = st.session_state.practice_question_attempts
    if evaluation["is_correct"]:
        st.session_state.practice_score += 1
        st.session_state.practice_correct_streak += 1
        st.session_state.practice_wrong_streak = 0
    else:
        st.session_state.practice_wrong_streak += 1
        st.session_state.practice_correct_streak = 0

    current_diff = get_effective_practice_difficulty(base_difficulty, auto_adjust)
    if auto_adjust:
        if st.session_state.practice_correct_streak >= 3:
            new_diff = _step_difficulty(current_diff, +1)
            st.session_state.practice_correct_streak = 0
            if new_diff != current_diff:
                st.session_state.practice_difficulty = new_diff
                st.session_state.practice_difficulty_notice = (
                    f"Great 3-question streak! Difficulty stepped up to {new_diff}."
                )
        elif st.session_state.practice_wrong_streak >= 2:
            new_diff = _step_difficulty(current_diff, -1)
            st.session_state.practice_wrong_streak = 0
            if new_diff != current_diff:
                st.session_state.practice_difficulty = new_diff
                st.session_state.practice_difficulty_notice = (
                    f"Difficulty adjusted to {new_diff} to strengthen fundamentals."
                )

    record_topic_attempt(
        topic=topic,
        mode="practice",
        is_correct=evaluation["is_correct"],
    )

    st.session_state.practice_feedback = {
        "topic": topic,
        "is_correct": evaluation["is_correct"],
        "correct_answer": evaluation["correct_answer"],
        "explanation": evaluation["explanation"],
        "answer_revealed": evaluation["is_correct"] or question_attempts >= 2,
        "attempts_remaining": max(0, 2 - question_attempts),
        "topic_feedback": _TOPIC_FEEDBACK.get(
            topic,
            "Review the explanation and connect it to the selected Algebra topic.",
        ),
    }
    return st.session_state.practice_feedback


def advance_practice_question() -> None:
    """Clear the current practice question and feedback for the next round."""
    st.session_state.practice_question = None
    st.session_state.practice_feedback = None
    st.session_state.practice_show_hint = False
