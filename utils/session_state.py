"""Session state initialization and reset helpers for LearnMate AI."""

import copy
from typing import Any

import streamlit as st

from utils.progress_tracker import (
    load_performance_history,
    save_quiz_history,
    save_performance_history,
)

SESSION_DEFAULTS: dict[str, Any] = {
    "messages": [],
    "student_name": "",
    "quiz_questions": [],
    "quiz_index": 0,
    "quiz_score": 0,
    "quiz_feedback": None,
    "quiz_complete": False,
    "quiz_started": False,
    "quiz_topic": None,
    "quiz_results": [],
    "practice_question": None,
    "practice_feedback": None,
    "practice_score": 0,
    "practice_attempts": 0,
    "practice_question_attempts": 0,
    "practice_topic": None,
    "practice_show_hint": False,
    "practice_correct_streak": 0,
    "practice_wrong_streak": 0,
    "practice_difficulty": None,
    "practice_difficulty_notice": None,
    "asked_questions": {},
    "topic_performance": {},
    "quiz_history": [],
    "learning_recommendation": None,
}


def init_session_state() -> None:
    """Initialize session state keys and load persisted progress once per session."""
    for key, value in SESSION_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = copy.deepcopy(value)

    if not st.session_state.get("_progress_loaded"):
        persisted = load_performance_history()
        if not st.session_state.topic_performance:
            st.session_state.topic_performance = persisted["topic_performance"]
        if not st.session_state.quiz_history:
            st.session_state.quiz_history = persisted["quiz_history"]
        st.session_state._progress_loaded = True


def reset_quiz_state() -> None:
    """Reset all quiz-related session state keys."""
    st.session_state.quiz_questions = []
    st.session_state.quiz_index = 0
    st.session_state.quiz_score = 0
    st.session_state.quiz_feedback = None
    st.session_state.quiz_complete = False
    st.session_state.quiz_started = False
    st.session_state.quiz_topic = None
    st.session_state.quiz_results = []


def reset_practice_state() -> None:
    """Reset all practice-related session state keys."""
    st.session_state.practice_question = None
    st.session_state.practice_feedback = None
    st.session_state.practice_score = 0
    st.session_state.practice_attempts = 0
    st.session_state.practice_question_attempts = 0
    st.session_state.practice_topic = None
    st.session_state.practice_show_hint = False
    st.session_state.practice_correct_streak = 0
    st.session_state.practice_wrong_streak = 0
    st.session_state.practice_difficulty = None
    st.session_state.practice_difficulty_notice = None


def reset_conversation_state() -> None:
    """Reset tutor conversation history and active practice/quiz sessions."""
    st.session_state.messages = []
    reset_quiz_state()
    reset_practice_state()


def reset_progress_state() -> None:
    """Clear session and persisted topic performance, quiz history, and advice."""
    st.session_state.topic_performance = {}
    st.session_state.quiz_history = []
    st.session_state.learning_recommendation = None
    save_performance_history(topic_performance={}, quiz_history=[])
    save_quiz_history([])
