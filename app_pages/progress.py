"""Progress dashboard page."""

import streamlit as st

from config.settings import APP_FOOTER
from modules.learning.progress import render_progress_dashboard

render_progress_dashboard(
    student_name=st.session_state.student_name,
    level=st.session_state.learning_level,
    language=st.session_state.selected_language,
)

with st.bottom:
    st.caption(APP_FOOTER)
