"""Quiz summary, question review, and personalized recommendation UI."""

import streamlit as st

from config.settings import PASS_PERCENTAGE, QUIZ_LENGTH
from core.recommendation_engine import generate_learning_recommendation
from modules.performance import summarize_topic_performance
from services.gemini_service import GeminiServiceError
from utils.progress_tracker import build_fallback_recommendation
from utils.scoring import calculate_quiz_summary
from utils.session_state import reset_quiz_state


def render_quiz_results(
    student_name: str,
    level: str = "Beginner",
    pass_percentage: int = PASS_PERCENTAGE,
    quiz_length: int = QUIZ_LENGTH,
    language: str = "English",
) -> None:
    """Render the completed quiz score breakdown, review, and next-lesson advice."""
    summary = calculate_quiz_summary(
        correct=st.session_state.quiz_score,
        total=quiz_length,
        pass_percentage=pass_percentage,
    )
    correct = summary["correct"]
    total = summary["total"]
    incorrect = summary["incorrect"]
    percentage = summary["percentage"]
    passed = summary["passed"]

    st.divider()
    st.subheader("🏆 Quiz Results")

    if passed:
        st.success("🎉 PASSED – Excellent work!")
    else:
        st.error("❌ NOT PASSED – Keep practising!")

    st.metric("Final Quiz Score", f"{correct}/{total}", border=True)
    st.progress(percentage / 100, text=f"{percentage:.0f}% achieved")

    col1, col2 = st.columns(2)
    with col1:
        st.metric("✅ Correct Answers", correct, border=True, height="stretch")
    with col2:
        st.metric("❌ Incorrect Answers", incorrect, border=True, height="stretch")

    st.caption(f"Passing criteria: {pass_percentage}%")
    st.divider()

    st.subheader("📘 Performance Feedback")
    if percentage == 100:
        st.success(
            f"Outstanding, {student_name}! "
            "You answered every question correctly."
        )
    elif passed:
        st.info(
            f"Well done, {student_name}! "
            "You passed the quiz. Keep improving."
        )
    else:
        st.warning(
            f"Good effort, {student_name}! "
            "Review the explanations and practise again."
        )

    st.subheader("Question Review")
    for idx, result in enumerate(st.session_state.quiz_results):
        status_label = "Correct ✅" if result["is_correct"] else "Incorrect ❌"
        with st.expander(f"Question {idx + 1} - {status_label}"):
            st.write(result["question"])
            question_data = st.session_state.quiz_questions[idx]
            st.write(
                "**Your answer:**",
                question_data["options"][result["selected_index"]],
            )
            st.write(
                "**Correct answer:**",
                question_data["options"][result["correct_index"]],
            )
            st.write("**Explanation:**", question_data["explanation"])

    st.divider()
    _render_quiz_recommendation(
        student_name=student_name,
        level=level,
        language=language,
    )

    st.divider()
    if st.button("🔄 Start New Quiz", type="primary", key="start_new_quiz_btn"):
        reset_quiz_state()
        st.rerun()


def _render_quiz_recommendation(
    student_name: str,
    level: str,
    language: str = "English",
) -> None:
    """Render session performance highlights and next-lesson recommendation."""
    session_summary = summarize_topic_performance(
        st.session_state.get("topic_performance", {})
    )

    if st.session_state.get("learning_recommendation") is None:
        if session_summary["total_attempts"] == 0:
            st.session_state.learning_recommendation = build_fallback_recommendation(
                student_name,
                session_summary,
                language,
            )
        else:
            with st.spinner("Preparing your personalized learning recommendation..."):
                try:
                    st.session_state.learning_recommendation = (
                        generate_learning_recommendation(
                            student_name=student_name,
                            level=level,
                            summary=session_summary,
                            language=language,
                        )
                    )
                except (GeminiServiceError, ValueError, OSError) as exc:
                    st.warning(
                        f"AI recommendation unavailable; showing a study suggestion instead. {exc}"
                    )
                    st.session_state.learning_recommendation = build_fallback_recommendation(
                        student_name,
                        session_summary,
                        language,
                    )

    recommendation = st.session_state.learning_recommendation

    st.subheader("🎯 Personalized Learning Recommendation")
    with st.container(border=True):
        st.write(recommendation["performance_summary"])

        strong_text = (
            ", ".join(session_summary["strong_areas"]) or "Keep practising to build strong areas"
        )
        weak_text = (
            ", ".join(session_summary["needs_practice"]) or "None right now"
        )

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**💪 Strong Areas:** {strong_text}")
        with col2:
            st.markdown(f"**📌 Needs Improvement:** {weak_text}")

        st.info(
            recommendation["reason"],
            title=f"Recommended next lesson: {recommendation['recommended_next_lesson']}",
            icon=":material/school:",
        )
        st.caption(f"Study tip: {recommendation['study_tip']}")
