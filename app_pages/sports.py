"""Student sports record page."""

import streamlit as st

from config.settings import APP_FOOTER

st.subheader("Sports")
st.caption("Add and review your sports activities and achievements.")

if st.button(
    "Add New",
    key="add_sport_btn",
    icon=":material/add:",
    type="primary",
):
    st.session_state.show_sport_form = True

if st.session_state.show_sport_form:
    with st.form("sport_record_form"):
        name = st.text_input(
            "Sport or activity",
            max_chars=80,
            key="sport_name_input",
        )
        achievement = st.text_input(
            "Achievement (optional)",
            max_chars=120,
            key="sport_achievement_input",
        )
        year = st.number_input(
            "Year",
            min_value=2000,
            max_value=2100,
            value=2026,
            key="sport_year_input",
        )
        submitted = st.form_submit_button("Save Sport")

    if submitted:
        if not name.strip():
            st.error("Enter a sport or activity name.")
        else:
            st.session_state.sports_records.append(
                {
                    "name": name.strip(),
                    "achievement": achievement.strip(),
                    "year": int(year),
                }
            )
            st.session_state.show_sport_form = False
            st.rerun()

if st.session_state.sports_records:
    for index, record in enumerate(reversed(st.session_state.sports_records), start=1):
        with st.container(border=True):
            st.markdown(f"### {record['name']}")
            st.caption(f"{record['year']}")
            if record["achievement"]:
                st.write(record["achievement"])
else:
    st.info("No sports records yet. Select **Add New** to enter one.")

with st.bottom:
    st.caption(APP_FOOTER)
