"""Streamlit UI for Practice Mode."""

import streamlit as st

from modules.learning.visuals import render_visual_shortcuts
from services.gemini_service import GeminiServiceError
from services.visual_service import make_question_visual_context
from modules.practice.practice_engine import (
    ensure_practice_topic,
    get_effective_practice_difficulty,
    start_new_practice_question,
    submit_practice_answer,
)


def _render_practice_stats() -> None:
    """Render Practice Mode score, attempts, and accuracy metrics."""
    attempts = st.session_state.practice_attempts
    score = st.session_state.practice_score
    accuracy = (score / attempts) * 100 if attempts > 0 else 0.0

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Practice Score", score, border=True, height="stretch")
    with col2:
        st.metric("Attempts", attempts, border=True, height="stretch")
    with col3:
        st.metric("Accuracy", f"{accuracy:.0f}%", border=True, height="stretch")


def render_practice(
    student_name: str,
    topic: str,
    difficulty: str,
    level: str,
    language: str = "English",
) -> None:
    """Render the interactive Practice Mode interface."""
    st.subheader("✍️ Practice Mode")
    if not student_name.strip():
        st.warning("Please enter your name in Student Profile.")
        return

    ensure_practice_topic(topic)

    auto_adjust = st.toggle(
        "Auto-adjust difficulty based on streak",
        key="practice_auto_difficulty",
        help="Steps difficulty up after 2 correct answers in a row or down after 2 mistakes.",
    )
    active_difficulty = get_effective_practice_difficulty(difficulty, auto_adjust)

    _render_practice_stats()

    if st.session_state.get("practice_difficulty_notice"):
        st.info(
            st.session_state.practice_difficulty_notice,
            icon=":material/trending_up:",
        )

    if st.session_state.practice_question is None:
        st.info(f"Topic: {topic} | Difficulty: {active_difficulty}")

        if st.button(
            "Generate Practice Question",
            type="primary",
            key="generate_practice_btn",
        ):
            with st.spinner("Preparing your question..."):
                try:
                    start_new_practice_question(
                        topic,
                        active_difficulty,
                        level,
                        language=language,
                    )
                    st.rerun()
                except (GeminiServiceError, ValueError, OSError) as exc:
                    st.error(f"Question generation failed: {exc}")
        return

    question = st.session_state.practice_question
    st.markdown(f"### {question['question']}")
    feedback = st.session_state.practice_feedback
    answer_visible = feedback is not None and feedback["answer_revealed"]
    visual_context = make_question_visual_context(
        f"practice:{topic}:{question['question']}",
        question,
        answer_visible,
    )
    st.session_state.active_visual_context = visual_context
    render_visual_shortcuts(visual_context, language, key_prefix="practice_visual")
    hint_text = question.get("hint") or (
        f"Focus on the core rule of {topic} and eliminate options that do not fit."
    )

    if feedback is None or not feedback["answer_revealed"]:
        if feedback is not None:
            st.warning("Not quite. Use the hint and try once more before the answer is revealed.")
            st.caption(feedback["topic_feedback"])
        elif not st.session_state.practice_show_hint:
            if not st.button(
                "Show Hint",
                icon=":material/lightbulb:",
                key="show_practice_hint_btn",
            ):
                return
            st.session_state.practice_show_hint = True

        st.info(
            hint_text,
            title="Hint",
            icon=":material/lightbulb:",
        )

        attempt = st.session_state.practice_question_attempts
        with st.form(f"practice_answer_form_{attempt}"):
            selected = st.radio(
                "Choose your answer:",
                range(len(question["options"])),
                format_func=lambda i: question["options"][i],
                index=None,
                key=f"practice_answer_radio_{attempt}",
            )
            submitted = st.form_submit_button(
                "Check Answer",
                type="primary",
            )

            if submitted:
                if selected is None:
                    st.warning("Please select an answer.")
                else:
                    submit_practice_answer(
                        selected,
                        auto_adjust=auto_adjust,
                        base_difficulty=difficulty,
                    )
                    st.rerun()
        return

    if feedback["is_correct"]:
        st.success(
            f"Correct! Excellent work on {feedback['topic']}!",
        )
    else:
        st.error(
            f"Not quite right on {feedback['topic']}. Review the explanation and try another!",
        )

    st.write("**Correct answer:**", feedback["correct_answer"])
    st.info(feedback["explanation"], title="Explanation")
    st.caption(feedback["topic_feedback"])

    if st.button("Next Question", type="primary", key="next_practice_btn"):
        with st.spinner("Preparing your next question..."):
            try:
                start_new_practice_question(
                    topic,
                    active_difficulty,
                    level,
                    language=language,
                )
                st.rerun()
            except (GeminiServiceError, ValueError, OSError) as exc:
                st.error(f"Question generation failed: {exc}")
