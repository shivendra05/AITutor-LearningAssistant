"""Application settings and environment configuration for LearnMate AI."""

import os
from pathlib import Path
from dotenv import load_dotenv
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
QUESTION_HISTORY_FILE = DATA_DIR / "question_history.json"
QUIZ_HISTORY_FILE = DATA_DIR / "quiz_history.json"
PERFORMANCE_HISTORY_FILE = DATA_DIR / "performance_history.json"

APP_TITLE = "LearnMate AI"
APP_ICON = "📚"
APP_SUBTITLE = "Your Personal Class 8 Mathematics Tutor"
APP_DESCRIPTION = (
    "Learn Algebra step by step with explanations, "
    "practice questions and quizzes."
)
APP_FOOTER = "LearnMate AI | Class 8 Mathematics – Algebra | Capstone Project"

MODEL_NAME = "gemini-3.5-flash-lite"
PASS_PERCENTAGE = 60
STRONG_AREA_THRESHOLD = 70
QUIZ_LENGTH = 5
OPTIONS_COUNT = 4

TOPICS = [
    "Variables",
    "Algebraic Expressions",
    "Linear Equations",
    "Solving Equations",
    "Algebra Word Problems",
]

LEARNING_LEVELS = ["Beginner", "Intermediate", "Advanced"]
LEARNING_MODES = ["Learn", "Practice", "Quiz", "Progress"]
DIFFICULTY_LEVELS = ["Easy", "Medium", "Hard"]


def get_gemini_api_key() -> str | None:
    """Load Gemini API key from environment/.env or Streamlit secrets."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key and api_key.strip():
        return api_key.strip()

    try:
        secret_key = st.secrets.get("GEMINI_API_KEY")
    except StreamlitSecretNotFoundError:
        secret_key = None

    return secret_key.strip() if isinstance(secret_key, str) and secret_key.strip() else None
