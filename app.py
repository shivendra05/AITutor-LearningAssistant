"""Main Streamlit entry point for LearnMate AI."""

import streamlit as st

from config.settings import (
    APP_DESCRIPTION,
    APP_FOOTER,
    APP_ICON,
    APP_SUBTITLE,
    APP_TITLE,
    DIFFICULTY_LEVELS,
    LEARNING_LEVELS,
    LEARNING_MODES,
    TOPICS,
    get_gemini_api_key,
)
from modules.learning.progress import render_progress_dashboard
from modules.learning.tutor import render_learn_mode
from modules.performance import summarize_topic_performance
from modules.practice.practice import render_practice
from modules.quiz.quiz import render_quiz
from utils.session_state import (
    init_session_state,
    reset_conversation_state,
    reset_practice_state,
    reset_quiz_state,
)

# ==========================================
# 1. PAGE CONFIGURATION & API KEY CHECK
# ==========================================

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
)

if not get_gemini_api_key():
    st.error(
        "Gemini API key not found. Configure GEMINI_API_KEY in .env "
        "or in Streamlit Community Cloud secrets."
    )
    st.stop()

try:
    init_session_state()
except (OSError, ValueError) as exc:
    st.error(f"Could not load saved learning progress: {exc}")
    st.stop()

# ==========================================
# 2. SIDEBAR CONTROLS
# ==========================================

st.sidebar.title(f"{APP_ICON} {APP_TITLE}")
st.sidebar.subheader("Student Profile")

student_name = st.sidebar.text_input(
    "Your name",
    key="student_name",
)

level = st.sidebar.selectbox(
    "Learning level",
    LEARNING_LEVELS,
    key="learning_level",
)

topic = st.sidebar.selectbox(
    "Choose an Algebra topic",
    TOPICS,
    key="selected_topic",
)

if "previous_topic" not in st.session_state:
    st.session_state.previous_topic = topic

if st.session_state.previous_topic != topic:
    reset_quiz_state()
    reset_practice_state()
    st.session_state.messages = []
    st.session_state.previous_topic = topic
    st.info(
        f"Your learning topic has changed to {topic}. "
        "Let's start learning this topic!"
    )

mode = st.sidebar.radio(
    "Learning mode",
    LEARNING_MODES,
    key="learning_mode",
)
st.sidebar.caption("Switch between Learn, Practice, Quiz, and Progress here.")

difficulty = st.sidebar.select_slider(
    "Difficulty",
    options=DIFFICULTY_LEVELS,
    value="Easy",
    key="difficulty",
)

if st.sidebar.button("Clear conversation", key="clear_conversation_btn"):
    reset_conversation_state()
    st.rerun()

# ==========================================
# 3. MAIN PAGE HEADER
# ==========================================

st.title(APP_TITLE, icon=":material/school:")
st.subheader(APP_SUBTITLE)
st.write(APP_DESCRIPTION)

summary = summarize_topic_performance(st.session_state.topic_performance)
with st.grid(3):
    st.metric(
        "Questions answered",
        summary["total_attempts"],
        border=True,
        help="All recorded Practice and Quiz answers.",
    )
    st.metric(
        "Accuracy",
        f"{summary['overall_accuracy']:.0f}%",
        border=True,
        help="Correct answers divided by all recorded answers.",
    )
    st.metric(
        "Topics to revisit",
        len(summary["needs_practice"]),
        border=True,
        help="Topics with accuracy below the 70% strong-area threshold.",
    )

if summary["needs_practice"]:
    st.caption("Topics to revisit: " + ", ".join(summary["needs_practice"]))
else:
    st.caption("No weak topics identified yet. Keep learning to build your progress profile.")
st.caption(f"Current topic: {topic} · Mode: {mode}")

# ==========================================
# 4. LEARNING MODE ROUTING
# ==========================================

if mode == "Quiz":
    st.info(
        "📝 Quiz Mode: Complete five questions "
        "and receive your calculated results."
    )
    render_quiz(
        student_name=student_name,
        topic=topic,
        difficulty=difficulty,
        level=level,
    )
elif mode == "Practice":
    st.info(
        "✍️ Practice Mode: Solve one question "
        "at a time and receive instant feedback."
    )
    render_practice(
        student_name=student_name,
        topic=topic,
        difficulty=difficulty,
        level=level,
    )
elif mode == "Progress":
    st.info(
        "📊 Progress Mode: Review your strengths, areas needing practice, "
        "and personalized next-lesson recommendations."
    )
    render_progress_dashboard(
        student_name=student_name,
        level=level,
    )
else:
    st.info(
        "📖 Learn Mode: Understand concepts "
        "through simple explanations."
    )
    render_learn_mode(
        student_name=student_name,
        level=level,
        topic=topic,
        difficulty=difficulty,
        mode=mode,
    )

# ==========================================
# 5. FOOTER
# ==========================================

st.divider()
st.caption(APP_FOOTER)
