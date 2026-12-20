"""Student certificates and awards page."""

import streamlit as st

from config.settings import APP_FOOTER

st.subheader("Certificates")
st.caption("Add and review certificates, awards, and other recognitions.")

if st.button(
    "Add New",
    key="add_certificate_btn",
    icon=":material/add:",
    type="primary",
):
    st.session_state.show_certificate_form = True

if st.session_state.show_certificate_form:
    with st.form("certificate_record_form"):
        name = st.text_input(
            "Certificate or award",
            max_chars=100,
            key="certificate_name_input",
        )
        issuer = st.text_input(
            "Awarded by (optional)",
            max_chars=100,
            key="certificate_issuer_input",
        )
        year = st.number_input(
            "Year",
            min_value=2000,
            max_value=2100,
            value=2026,
            key="certificate_year_input",
        )
        submitted = st.form_submit_button("Save Certificate")

    if submitted:
        if not name.strip():
            st.error("Enter a certificate or award name.")
        else:
            st.session_state.certificates.append(
                {
                    "name": name.strip(),
                    "issuer": issuer.strip(),
                    "year": int(year),
                }
            )
            st.session_state.show_certificate_form = False
            st.rerun()

if st.session_state.certificates:
    for record in reversed(st.session_state.certificates):
        with st.container(border=True):
            st.markdown(f"### {record['name']}")
            st.caption(f"{record['year']}")
            if record["issuer"]:
                st.write(f"Awarded by {record['issuer']}")
else:
    st.info("No certificates yet. Select **Add New** to enter one.")

with st.bottom:
    st.caption(APP_FOOTER)
