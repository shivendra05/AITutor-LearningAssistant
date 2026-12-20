"""Streamlit UI for Quiz Mode."""

import streamlit as st

from config.settings import QUIZ_LENGTH
from modules.learning.visuals import render_visual_shortcuts
from services.gemini_service import GeminiServiceError
from services.visual_service import make_question_visual_context
from modules.quiz.quiz_engine import (
    advance_quiz_question,
    start_quiz,
    submit_quiz_answer,
)
from modules.quiz.quiz_results import render_quiz_results
from utils.session_state import reset_quiz_state


def render_quiz(
    student_name: str,
    topic: str,
    difficulty: str,
    level: str,
    quiz_length: int = QUIZ_LENGTH,
    language: str = "English",
) -> None:
    """Render the interactive Quiz Mode workflow."""
    if not student_name.strip():
        st.warning("Please enter your name in Student Profile.")
        return

    if (
        st.session_state.quiz_started
        and not st.session_state.quiz_complete
        and st.session_state.quiz_topic != topic
    ):
        st.warning(f"Your active quiz is for {st.session_state.quiz_topic}.")
        if st.button("Restart quiz with new topic", key="restart_quiz_topic_btn"):
            reset_quiz_state()
            st.rerun()
        return

    st.subheader("📝 Mathematics Quiz")

    if not st.session_state.quiz_started:
        st.info(
            f"Topic: {topic} | Difficulty: {difficulty} | Questions: {quiz_length}"
        )

        if st.button("🚀 Start Quiz", type="primary", key="start_quiz_btn"):
            with st.spinner("LearnMate AI is preparing your quiz..."):
                try:
                    start_quiz(
                        topic,
                        difficulty,
                        level,
                        quiz_length=quiz_length,
                        language=language,
                    )
                    st.rerun()
                except (GeminiServiceError, ValueError, OSError) as exc:
                    st.error(f"Could not generate quiz: {exc}")
        return

    if st.session_state.quiz_complete:
        render_quiz_results(
            student_name=student_name,
            level=level,
            quiz_length=quiz_length,
            language=language,
        )
        return

    index = st.session_state.quiz_index
    total = len(st.session_state.quiz_questions) or quiz_length
    question = st.session_state.quiz_questions[index]

    st.progress((index + 1) / total, text=f"Question {index + 1} of {total}")
    st.markdown(f"### {question['question']}")
    visual_context = make_question_visual_context(
        f"quiz:{st.session_state.quiz_topic}:{index}",
        question,
        st.session_state.quiz_feedback is not None,
    )
    st.session_state.active_visual_context = visual_context
    render_visual_shortcuts(visual_context, language, key_prefix="quiz_visual")

    if st.session_state.quiz_feedback is None:
        with st.form(key=f"quiz_form_{index}"):
            selected_option = st.radio(
                "Choose your answer:",
                question["options"],
                index=None,
                key=f"quiz_radio_{index}",
            )
            submitted = st.form_submit_button("Submit Answer", type="primary")

            if submitted:
                if selected_option is None:
                    st.warning("Please select an answer first.")
                else:
                    selected_index = question["options"].index(selected_option)
                    submit_quiz_answer(selected_index)
                    st.rerun()
        return

    feedback = st.session_state.quiz_feedback
    if feedback["is_correct"]:
        st.success("✅ Correct answer!")
    else:
        st.error("❌ Incorrect answer.")

    st.markdown(f"**Correct answer:** {feedback['correct_answer']}")
    st.info(f"**Explanation:** {feedback['explanation']}")
    st.caption(f"Current Score: {st.session_state.quiz_score}/{total}")

    if st.button("Next Question →", type="primary", key="next_quiz_btn"):
        advance_quiz_question(
            quiz_length=total,
            student_name=student_name,
            difficulty=difficulty,
            level=level,
        )
        st.rerun()
