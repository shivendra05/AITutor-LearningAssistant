"""Student portal landing page and profile settings."""

from html import escape

import streamlit as st

from config.settings import APP_FOOTER
from modules.performance import summarize_topic_performance

student_name = st.session_state.student_name.strip()
summary = summarize_topic_performance(st.session_state.topic_performance)

st.html(
    """
<style>
div.st-key-portal-header {
  border: 1px solid #BFDBFE !important;
  border-top: 4px solid #2563EB !important;
  border-radius: 0.75rem;
  background: linear-gradient(110deg, #EFF6FF 0%, #F5F3FF 100%) !important;
  padding: 0.45rem 0.8rem;
}
</style>
"""
)
with st.container(border=True, key="portal-header"):
    header_title, header_welcome = st.columns(
        [2, 1],
        vertical_alignment="center",
    )
    header_title.markdown(
        """
<div style="font-size:1.8rem;font-weight:750;line-height:1.1;color:#1E3A8A;">
Student Portal
</div>
<div style="font-size:0.95rem;color:#475569;margin-top:0.25rem;">
Your Learning Journey, Our Support
</div>
""",
        unsafe_allow_html=True,
    )
    display_name = escape(student_name or "Student")
    header_welcome.markdown(
        f"<div style='text-align:right;font-size:1rem;font-weight:650;"
        f"color:#1E293B;'>Welcome, {display_name}!</div>",
        unsafe_allow_html=True,
    )

st.subheader("Student Profile")

with st.container(border=True):
    profile_col, score_col = st.columns([2, 1], vertical_alignment="center")
    with profile_col:
        st.text_input(
            "Student name",
            key="student_name",
            max_chars=60,
            persist_state="session",
            help="Enter your name in English. It will not be translated.",
        )
        st.caption(f"Class: {st.session_state.student_class}")
    with score_col:
        st.metric(
            "Overall Accuracy",
            f"{summary['overall_accuracy']:.0f}%",
            border=True,
            help="Based on recorded Practice and Quiz answers.",
        )
        st.caption(f"{summary['total_attempts']} questions answered")

    parent_col, siblings_col, address_col = st.columns(3)
    parent_col.text_input(
        "Parent / guardian details",
        key="parent_details",
        max_chars=120,
        persist_state="session",
    )
    siblings_col.text_input(
        "Siblings details",
        key="siblings_details",
        max_chars=120,
        persist_state="session",
    )
    address_col.text_input(
        "Address",
        key="student_address",
        max_chars=200,
        persist_state="session",
    )

st.markdown("### Continue Learning")
with st.container(horizontal=True, wrap=True):
    st.page_link(
        "app_pages/ai_tutor.py",
        label="Open AI Tutor",
        icon=":material/school:",
        help="Continue with Learn, Practice, or Quiz.",
    )
    st.page_link(
        "app_pages/progress.py",
        label="View Progress / Performance",
        icon=":material/monitoring:",
    )

st.markdown("### Student Records")
with st.container(horizontal=True, wrap=True):
    with st.container(border=True):
        st.markdown("#### Sports")
        sports = st.session_state.sports_records
        if sports:
            for record in sports[-3:]:
                st.markdown(f"- **{record['name']}** · {record['year']}")
        else:
            st.caption("No sports records added yet.")
        st.page_link(
            "app_pages/sports.py",
            label="View Sports · Add New",
            icon=":material/sports_soccer:",
        )

    with st.container(border=True):
        st.markdown("#### Certificates")
        certificates = st.session_state.certificates
        if certificates:
            for record in certificates[-3:]:
                st.markdown(f"- **{record['name']}** · {record['year']}")
        else:
            st.caption("No certificates added yet.")
        st.page_link(
            "app_pages/certificates.py",
            label="View Certificates · Add New",
            icon=":material/workspace_premium:",
        )

with st.bottom:
    st.caption(APP_FOOTER)
