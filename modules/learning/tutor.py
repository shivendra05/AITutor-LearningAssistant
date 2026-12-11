"""Conversational tutor logic and Streamlit UI for Learn Mode."""

import streamlit as st

from core.prompts import build_tutor_prompt
from services import gemini_service
from services.gemini_service import GeminiServiceError


def generate_tutor_reply(
    student_name: str,
    level: str,
    topic: str,
    difficulty: str,
    mode: str,
    messages: list[dict[str, str]],
) -> str:
    """Generate a step-by-step tutor response from conversation history."""
    prompt = build_tutor_prompt(
        student_name=student_name,
        level=level,
        topic=topic,
        difficulty=difficulty,
        mode=mode,
        messages=messages,
    )
    return gemini_service.generate_content(prompt)


def render_learn_mode(
    student_name: str,
    level: str,
    topic: str,
    difficulty: str,
    mode: str = "Learn",
) -> None:
    """Render the interactive Learn Mode chat interface."""
    st.subheader("Your Learning Conversation")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask your mathematics question here...")
    if not question:
        return

    if not student_name.strip():
        st.warning("Please enter your name in the sidebar.")
        return

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("LearnMate AI is thinking..."):
            try:
                response = generate_tutor_reply(
                    student_name=student_name,
                    level=level,
                    topic=topic,
                    difficulty=difficulty,
                    mode=mode,
                    messages=st.session_state.messages,
                )
                st.markdown(response)
                st.session_state.messages.append(
                    {"role": "assistant", "content": response}
                )
            except (GeminiServiceError, ValueError) as exc:
                st.error(f"Gemini connection error: {exc}")
