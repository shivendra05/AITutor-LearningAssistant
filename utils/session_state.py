"""Session state initialization and reset helpers for LearnMate AI."""

import copy
from typing import Any

import streamlit as st

from utils.progress_tracker import (
    load_performance_history,
    save_quiz_history,
    save_performance_history,
)
from services.gemini_service import GeminiServiceError
from services.translation_service import translate_conversation_texts

SESSION_DEFAULTS: dict[str, Any] = {
    "messages": [],
    "student_name": "",
    "student_class": "Class 8",
    "parent_details": "",
    "siblings_details": "",
    "student_address": "",
    "selected_language": "English",
    "conversation_language": "English",
    "language_translation_error": None,
    "learning_level": "Beginner",
    "selected_topic": "Variables",
    "selected_subject": "Mathematics",
    "learning_mode": "Learn",
    "difficulty": "Easy",
    "previous_topic": None,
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
    "quick_checks": {},
    "sports_records": [],
    "certificates": [],
    "show_sport_form": False,
    "show_certificate_form": False,
    "topic_performance": {},
    "quiz_history": [],
    "learning_recommendation": None,
    "visual_selection": None,
    "visual_explanation": None,
    "active_visual_context": None,
    "topic_detection_pending": None,
    "pending_tutor_question": None,
    "preserve_conversation_on_topic_change": False,
    "last_tutor_error": None,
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
    st.session_state.visual_selection = None
    st.session_state.visual_explanation = None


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
    st.session_state.visual_selection = None
    st.session_state.visual_explanation = None


def reset_conversation_state() -> None:
    """Reset tutor conversation history and active practice/quiz sessions."""
    st.session_state.messages = []
    st.session_state.quick_checks = {}
    st.session_state.topic_detection_pending = None
    st.session_state.pending_tutor_question = None
    st.session_state.preserve_conversation_on_topic_change = False
    st.session_state.last_tutor_error = None
    st.session_state.visual_selection = None
    st.session_state.visual_explanation = None
    st.session_state.active_visual_context = None
    reset_quiz_state()
    reset_practice_state()


def handle_learning_language_change() -> None:
    """Translate the existing Learn conversation without resetting learning state."""
    source_language = st.session_state.get(
        "conversation_language",
        st.session_state.selected_language,
    )
    target_language = st.session_state.selected_language
    st.session_state.language_translation_error = None
    if source_language == target_language:
        return

    messages = st.session_state.messages
    if not messages:
        st.session_state.conversation_language = target_language
        return

    staged: list[tuple[dict[str, Any], dict[str, str], str, str]] = []
    pending_indices: list[int] = []
    pending_contents: list[str] = []
    for index, message in enumerate(messages):
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            st.session_state.selected_language = source_language
            st.session_state.language_translation_error = (
                "The conversation was kept, but one message could not be translated."
            )
            return

        translations_value = message.get("translations", {})
        if not isinstance(translations_value, dict) or any(
            not isinstance(key, str)
            or not isinstance(value, str)
            or not value.strip()
            for key, value in translations_value.items()
        ):
            st.session_state.selected_language = source_language
            st.session_state.language_translation_error = (
                "The conversation was kept, but its translation data was invalid."
            )
            return
        translations = dict(translations_value)
        translations.setdefault(source_language, content)
        translated = translations.get(target_language)
        if translated is None:
            pending_indices.append(index)
            pending_contents.append(content)
        staged.append(
            (
                message,
                translations,
                translated if translated is not None else "",
                message.get("original_language", source_language),
            )
        )

    try:
        translated_contents = translate_conversation_texts(
            pending_contents,
            source_language,
            target_language,
        )
    except (GeminiServiceError, ValueError) as exc:
        st.session_state.selected_language = source_language
        st.session_state.language_translation_error = (
            f"Your conversation was kept, but translation to {target_language} "
            f"failed: {exc}"
        )
        return

    for index, translated in zip(pending_indices, translated_contents):
        message, translations, _, original_language = staged[index]
        translations[target_language] = translated
        staged[index] = (message, translations, translated, original_language)

    for message, translations, translated, original_language in staged:
        message["translations"] = translations
        message["original_language"] = original_language
        message["content_language"] = target_language
        message["content"] = translated
        if message.get("role") == "assistant" and "answer" in message:
            message["answer"] = translated

    st.session_state.conversation_language = target_language


def reset_progress_state() -> None:
    """Clear session and persisted topic performance, quiz history, and advice."""
    st.session_state.topic_performance = {}
    st.session_state.quiz_history = []
    st.session_state.learning_recommendation = None
    save_performance_history(topic_performance={}, quiz_history=[])
    save_quiz_history([])
