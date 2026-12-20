"""AI Tutor page with topic, level, and learning-mode controls."""

import streamlit as st

from config.settings import (
    APP_FOOTER,
    AVAILABLE_SUBJECTS,
    DIFFICULTY_LEVELS,
    LEARNING_LEVELS,
    LEARNING_MODES,
    SUPPORTED_LANGUAGES,
    TOPICS,
)
from core.language import LANGUAGE_NATIVE_NAMES
from modules.learning.tutor import render_learn_mode
from modules.learning.visuals import make_topic_visual_context, render_visual_panel
from modules.practice.practice import render_practice
from modules.quiz.quiz import render_quiz
from utils.session_state import (
    handle_learning_language_change,
    reset_conversation_state,
    reset_practice_state,
    reset_quiz_state,
)


def _format_language_name(language: str) -> str:
    """Show a supported language by its native name."""
    return LANGUAGE_NATIVE_NAMES.get(language, language)


def _handle_topic_change(topic: str) -> None:
    previous_topic = st.session_state.previous_topic
    if previous_topic is None:
        st.session_state.previous_topic = topic
        return

    if previous_topic == topic:
        return

    preserve_conversation = st.session_state.pop(
        "preserve_conversation_on_topic_change",
        False,
    )
    if preserve_conversation:
        for message in st.session_state.messages:
            message.setdefault("topic", previous_topic)
    else:
        st.session_state.messages = []
        st.session_state.quick_checks = {}
        st.session_state.topic_detection_pending = None
        st.session_state.pending_tutor_question = None
        st.session_state.last_tutor_error = None

    reset_quiz_state()
    reset_practice_state()
    st.session_state.previous_topic = topic
    st.info(
        f"Your learning topic has changed to {topic}. "
        "Let's start learning this topic!"
    )


if st.session_state.learning_mode not in LEARNING_MODES:
    st.session_state.learning_mode = "Learn"

selected_subject = st.session_state.selected_subject
if selected_subject not in AVAILABLE_SUBJECTS:
    selected_subject = "Mathematics"
    st.session_state.selected_subject = selected_subject
student_class = st.session_state.student_class

st.subheader(f"AI Tutor · {student_class} {selected_subject}")

st.html(
    """
<style>
div.st-key-tutor-controls {
  border: 1px solid #93C5FD;
  border-top: 4px solid #2563EB;
  border-radius: 0.75rem;
  background: linear-gradient(110deg, #EFF6FF 0%, #F5F3FF 100%);
  padding: 0.65rem 0.85rem 0.4rem;
  margin-bottom: 0.75rem;
}
</style>
"""
)
with st.container(key="tutor-controls"):
    topic_col, level_col, difficulty_col = st.columns(
        [1.25, 0.9, 0.95],
        vertical_alignment="bottom",
    )
    topic = topic_col.selectbox(
        "Topic",
        TOPICS,
        key="selected_topic",
        persist_state="session",
    )
    level = level_col.selectbox(
        "Level",
        LEARNING_LEVELS,
        key="learning_level",
        persist_state="session",
    )
    difficulty = difficulty_col.selectbox(
        "Difficulty",
        DIFFICULTY_LEVELS,
        key="difficulty",
        persist_state="session",
    )

    mode_col, language_col, clear_col = st.columns(
        [1.8, 1.1, 0.65],
        vertical_alignment="bottom",
    )
    mode = mode_col.segmented_control(
        "Learning mode",
        LEARNING_MODES,
        key="learning_mode",
        persist_state="session",
        label_visibility="visible",
        help="Switch between Learn, Practice, and Quiz.",
    )
    language = language_col.selectbox(
        "Language",
        SUPPORTED_LANGUAGES,
        format_func=_format_language_name,
        key="selected_language",
        persist_state="session",
        on_change=handle_learning_language_change,
        help="Tutor questions, answers, and learning content use this language.",
    )
    if clear_col.button(
        "Clear",
        key="clear_conversation_btn",
        icon=":material/delete_sweep:",
        help="Clear the conversation and active practice or quiz.",
        width="stretch",
    ):
        reset_conversation_state()
        st.rerun()

translation_error = st.session_state.pop("language_translation_error", None)
if translation_error:
    st.error(translation_error)

_handle_topic_change(topic)
student_name = st.session_state.student_name
st.session_state.active_visual_context = make_topic_visual_context(topic, language)

if mode == "Quiz":
    content_col, visual_col = st.columns(
        [1.6, 1],
        gap="large",
        vertical_alignment="top",
    )
    with content_col:
        render_quiz(
            student_name=student_name,
            topic=topic,
            difficulty=difficulty,
            level=level,
            language=language,
        )
    with visual_col:
        render_visual_panel(
            st.session_state.active_visual_context,
            language=language,
        )
elif mode == "Practice":
    content_col, visual_col = st.columns(
        [1.6, 1],
        gap="large",
        vertical_alignment="top",
    )
    with content_col:
        render_practice(
            student_name=student_name,
            topic=topic,
            difficulty=difficulty,
            level=level,
            language=language,
        )
    with visual_col:
        render_visual_panel(
            st.session_state.active_visual_context,
            language=language,
        )
else:
    if not student_name.strip():
        st.warning("Please enter your name in Student Profile.")
    topic_decision_pending = bool(
        st.session_state.get("topic_detection_pending")
        or st.session_state.get("pending_tutor_question")
    )
    learn_question = st.chat_input(
        "Ask your mathematics question here...",
        disabled=topic_decision_pending or not student_name.strip(),
    )
    content_col, visual_col = st.columns(
        [1.6, 1],
        gap="large",
        vertical_alignment="top",
    )
    with content_col:
        st.session_state.active_visual_context = render_learn_mode(
            student_name=student_name,
            level=level,
            topic=topic,
            difficulty=difficulty,
            mode=mode or "Learn",
            language=language,
            question=learn_question,
            render_chat_input=False,
        )
    with visual_col:
        render_visual_panel(
            st.session_state.active_visual_context,
            language=language,
        )

with st.bottom:
    st.caption(APP_FOOTER)
