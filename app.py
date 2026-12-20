"""Main Streamlit entry point for LearnMate AI."""

import streamlit as st

from config.settings import (
    APP_ICON,
    APP_TITLE,
    AVAILABLE_SUBJECTS,
    SUBJECTS,
    get_gemini_api_key,
)
from utils.session_state import init_session_state

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
)

if not get_gemini_api_key():
    st.error(
        "AI service credentials are missing. Check the model API key in .env "
        "or Streamlit Community Cloud secrets."
    )
    st.stop()

try:
    init_session_state()
except (OSError, ValueError) as exc:
    st.error(f"Could not load saved learning progress: {exc}")
    st.stop()

st.sidebar.markdown(
    """
<div style="font-size:1.45rem;font-weight:750;line-height:1.2;
color:#F8FAFC;padding:0.65rem 0 0.25rem;">
LearnMate AI
</div>
<div style="font-size:0.9rem;color:#CBD5E1;padding-bottom:0.7rem;">
Learn · Practice · Quiz
</div>
""",
    unsafe_allow_html=True,
)

st.sidebar.markdown("#### MAIN MENU")
page_specs = [
    (
        "app_pages/student_profile.py",
        "Student Profile",
        ":material/account_circle:",
        "Student portal overview and learning profile.",
        True,
    ),
    (
        "app_pages/ai_tutor.py",
        "AI Tutor",
        ":material/school:",
        "Learn, practice, and take quizzes with your tutor.",
        False,
    ),
    (
        "app_pages/progress.py",
        "Progress / Performance",
        ":material/monitoring:",
        "Review learning performance and recommendations.",
        False,
    ),
    (
        "app_pages/sports.py",
        "Sports",
        ":material/sports_soccer:",
        "Add and review sports activities.",
        False,
    ),
    (
        "app_pages/certificates.py",
        "Certificates",
        ":material/workspace_premium:",
        "Add and review certificates and awards.",
        False,
    ),
]
pages = [
    st.Page(
        path,
        title=title,
        icon=icon,
        default=is_default,
        help=help_text,
    )
    for path, title, icon, help_text, is_default in page_specs
]
navigation = st.navigation(pages, position="hidden")
for path, title, icon, help_text, _ in page_specs:
    st.sidebar.page_link(
        path,
        label=title,
        icon=icon,
        help=help_text,
    )

if st.session_state.selected_subject not in AVAILABLE_SUBJECTS:
    st.session_state.selected_subject = "Mathematics"

st.sidebar.markdown("#### CHOOSE YOUR SUBJECT")
st.sidebar.caption("Select a subject to start learning")
for subject in SUBJECTS:
    is_available = subject in AVAILABLE_SUBJECTS
    if st.sidebar.button(
        subject,
        key=f"sidebar_subject_{subject.lower()}",
        type="primary" if st.session_state.selected_subject == subject else "secondary",
        disabled=not is_available,
        width="stretch",
        help=(
            None
            if is_available
            else f"{subject} tutoring will be enabled in a later milestone."
        ),
    ):
        st.session_state.selected_subject = subject
        st.rerun()

navigation.run()
