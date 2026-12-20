"""Business logic and state transitions for Quiz Mode."""

from typing import Any

import streamlit as st

from config.settings import QUIZ_LENGTH
from services.question_generator import generate_quiz_questions
from utils.progress_tracker import record_quiz_completion, record_topic_attempt
from utils.question_memory import get_asked_questions, record_asked_questions
from utils.scoring import evaluate_mcq_answer


def start_quiz(
    topic: str,
    difficulty: str,
    level: str,
    quiz_length: int = QUIZ_LENGTH,
    language: str = "English",
) -> list[dict[str, Any]]:
    """Generate quiz questions and initialize active quiz session state."""
    recent_questions = get_asked_questions(topic)
    questions = generate_quiz_questions(
        topic=topic,
        difficulty=difficulty,
        level=level,
        quiz_length=quiz_length,
        recent_questions=recent_questions,
        language=language,
    )
    record_asked_questions(topic, questions)

    st.session_state.quiz_questions = questions
    st.session_state.quiz_index = 0
    st.session_state.quiz_score = 0
    st.session_state.quiz_feedback = None
    st.session_state.quiz_complete = False
    st.session_state.quiz_started = True
    st.session_state.quiz_topic = topic
    st.session_state.quiz_results = []
    return questions


def submit_quiz_answer(selected_index: int) -> dict[str, Any]:
    """Evaluate the current quiz question answer and update quiz results."""
    index = st.session_state.quiz_index
    question = st.session_state.quiz_questions[index]
    evaluation = evaluate_mcq_answer(question, selected_index)

    if evaluation["is_correct"]:
        st.session_state.quiz_score += 1

    record_topic_attempt(
        topic=st.session_state.quiz_topic or "",
        mode="quiz",
        is_correct=evaluation["is_correct"],
    )

    st.session_state.quiz_results.append(
        {
            "question": question["question"],
            "selected_index": selected_index,
            "correct_index": evaluation["correct_index"],
            "is_correct": evaluation["is_correct"],
        }
    )

    st.session_state.quiz_feedback = {
        "is_correct": evaluation["is_correct"],
        "correct_answer": evaluation["correct_answer"],
        "explanation": evaluation["explanation"],
    }
    return st.session_state.quiz_feedback


def advance_quiz_question(
    quiz_length: int = QUIZ_LENGTH,
    student_name: str = "",
    difficulty: str = "Easy",
    level: str = "Beginner",
) -> None:
    """Advance to the next quiz question or record completion."""
    if st.session_state.quiz_index + 1 < quiz_length:
        st.session_state.quiz_index += 1
        st.session_state.quiz_feedback = None
    else:
        st.session_state.quiz_complete = True
        record_quiz_completion(
            student_name=student_name,
            topic=st.session_state.quiz_topic or "",
            difficulty=difficulty,
            level=level,
            score=st.session_state.quiz_score,
            total=quiz_length,
        )
