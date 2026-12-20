"""Conversational tutor logic and Streamlit UI for Learn Mode."""

import hashlib
import re
import uuid
from html import escape
from typing import Any

import streamlit as st

from core.prompts import build_tutor_prompt
from modules.learning.visuals import (
    make_topic_visual_context,
    get_visual_ui_copy,
    render_visual_shortcuts,
    select_visual,
)
from services import gemini_service
from services import topic_classifier
from services.gemini_service import GeminiServiceError
from services.visual_service import make_question_visual_context, parse_tutor_response
from services.topic_classifier import should_suggest_topic
from services.question_generator import generate_practice_question
from utils.question_memory import get_asked_questions, record_asked_question
from utils.scoring import evaluate_mcq_answer

_STEP_HEADING = re.compile(
    r"(?:^|\s+)(?=(?:\*\*)?(?:Step|चरण|टप्पा|पायरी|దశ)\s+\d+\s*:"
    r"(?:\*\*)?)",
    flags=re.IGNORECASE,
)
_DUPLICATE_SECTION_HEADING = re.compile(
    r"(?im)^\s*(?:#{1,6}\s*)?(?:Question|Answer)(?:\s+\d+)?\s*:\s*"
)


def format_tutor_response(response: str) -> str:
    """Remove model-generated section labels and format numbered steps."""
    without_duplicate_headings = _DUPLICATE_SECTION_HEADING.sub(
        "",
        response.strip(),
    )
    return _STEP_HEADING.sub("\n\n", without_duplicate_headings).strip()


def generate_tutor_reply(
    student_name: str,
    level: str,
    topic: str,
    difficulty: str,
    mode: str,
    messages: list[dict[str, Any]],
    language: str = "English",
) -> str:
    """Generate a step-by-step tutor response from conversation history."""
    prompt = build_tutor_prompt(
        student_name=student_name,
        level=level,
        topic=topic,
        difficulty=difficulty,
        mode=mode,
        messages=messages,
        language=language,
    )
    return gemini_service.generate_content(prompt)


def render_learn_mode(
    student_name: str,
    level: str,
    topic: str,
    difficulty: str,
    mode: str = "Learn",
    language: str = "English",
    question: str | None = None,
    render_chat_input: bool = True,
) -> dict[str, Any]:
    """Render each Learn interaction as a grouped Question and Answer card."""
    st.subheader("Your Learning Conversation")

    if render_chat_input:
        question = st.chat_input("Ask your mathematics question here...")

    last_tutor_error = st.session_state.pop("last_tutor_error", None)
    if last_tutor_error:
        st.error(f"Tutor response could not be generated: {last_tutor_error}")

    pending_answer = st.session_state.get("pending_tutor_question")
    if pending_answer:
        if student_name.strip():
            st.session_state.pending_tutor_question = None
            _generate_tutor_answer(
                question=pending_answer["question"],
                topic=pending_answer["topic"],
                student_name=student_name,
                level=level,
                difficulty=difficulty,
                mode=mode,
                language=language,
            )
            st.rerun()
        else:
            st.warning("Please enter your name in Student Profile.")
    elif question:
        if not student_name.strip():
            st.warning("Please enter your name in Student Profile.")
        else:
            try:
                with st.spinner("Checking the question topic..."):
                    classification = topic_classifier.classify_student_question(
                        question,
                        topic,
                        language,
                    )
                if should_suggest_topic(classification, topic):
                    st.session_state.topic_detection_pending = {
                        "question": question,
                        "current_topic": topic,
                        "suggested_topic": classification["primary_topic"],
                        "reason": classification["reason"],
                    }
                    st.rerun()
                else:
                    _generate_tutor_answer(
                        question=question,
                        topic=topic,
                        student_name=student_name,
                        level=level,
                        difficulty=difficulty,
                        mode=mode,
                        language=language,
                    )
            except (GeminiServiceError, ValueError) as exc:
                st.error(f"Could not classify the question topic: {exc}")
                st.session_state.topic_detection_pending = {
                    "question": question,
                    "current_topic": topic,
                    "suggested_topic": None,
                    "reason": get_visual_ui_copy(language)["classifier_failed"],
                    "error": str(exc),
                }
                st.rerun()

    contexts = _render_conversation_cards(
        st.session_state.messages,
        language,
        student_name,
        level,
        difficulty,
        topic,
    )
    pending_suggestion = st.session_state.get("topic_detection_pending")
    if pending_suggestion:
        _render_topic_suggestion(pending_suggestion, language)
    return _select_learn_context(contexts, topic, language)


def _generate_tutor_answer(
    question: str,
    topic: str,
    student_name: str,
    level: str,
    difficulty: str,
    mode: str,
    language: str,
) -> bool:
    turn_id = uuid.uuid4().hex
    st.session_state.messages.append(
        {
            "role": "user",
            "content": question,
            "id": turn_id,
            "topic": topic,
            "translations": {language: question},
            "original_language": language,
            "content_language": language,
        }
    )
    with st.spinner("LearnMate AI is thinking..."):
        try:
            raw_response = generate_tutor_reply(
                student_name=student_name,
                level=level,
                topic=topic,
                difficulty=difficulty,
                mode=mode,
                messages=st.session_state.messages,
                language=language,
            )
            parsed = parse_tutor_response(raw_response, question)
            response = format_tutor_response(parsed["answer"])
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "id": turn_id,
                    "content": response,
                    "topic": topic,
                    "translations": {language: response},
                    "original_language": language,
                    "content_language": language,
                    **parsed,
                    "answer": response,
                }
            )
            select_visual(turn_id, "question")
            return True
        except (GeminiServiceError, ValueError) as exc:
            st.session_state.last_tutor_error = str(exc)
            return False


def _render_topic_suggestion(
    suggestion: dict[str, Any],
    language: str,
) -> None:
    labels = get_visual_ui_copy(language)
    with st.container(border=True):
        if suggestion.get("error"):
            st.error(f"Could not classify the question topic: {suggestion['error']}")
        _render_card_heading(labels["topic_check"], 20)
        _render_card_heading(f"{labels['question']}:", 18)
        st.markdown(suggestion["question"])
        suggested_topic = suggestion.get("suggested_topic")
        if suggested_topic:
            st.markdown(
                f"**{labels['suggested_topic']}:** {suggested_topic}"
            )
            st.markdown(suggestion["reason"])
        else:
            st.info(labels["no_topic"])
            st.caption(suggestion["reason"])

        with st.container(horizontal=True, wrap=True):
            if suggested_topic:
                st.button(
                    f"{labels['switch_to']} {suggested_topic}",
                    key=f"accept_topic_{hashlib.sha1(suggestion['question'].encode('utf-8')).hexdigest()[:12]}",
                    type="primary",
                    on_click=_accept_topic_suggestion,
                )
            st.button(
                labels["continue_current"],
                key=f"continue_topic_{hashlib.sha1(suggestion['question'].encode('utf-8')).hexdigest()[:12]}",
                on_click=_continue_with_current_topic,
            )


def _accept_topic_suggestion() -> None:
    suggestion = st.session_state.topic_detection_pending
    st.session_state.pending_tutor_question = {
        "question": suggestion["question"],
        "topic": suggestion["suggested_topic"],
    }
    st.session_state.topic_detection_pending = None
    st.session_state.preserve_conversation_on_topic_change = True
    st.session_state.selected_topic = suggestion["suggested_topic"]


def _continue_with_current_topic() -> None:
    suggestion = st.session_state.topic_detection_pending
    st.session_state.pending_tutor_question = {
        "question": suggestion["question"],
        "topic": suggestion["current_topic"],
    }
    st.session_state.topic_detection_pending = None


def _render_conversation_cards(
    messages: list[dict[str, Any]],
    language: str,
    student_name: str,
    level: str,
    difficulty: str,
    topic: str,
) -> dict[str, dict[str, Any]]:
    labels = get_visual_ui_copy(language)
    contexts: dict[str, dict[str, Any]] = {}
    turns = _conversation_turns(messages)

    for turn_number, (question_message, answer_message, source_id) in enumerate(
        turns,
        start=1,
    ):
        suffix = hashlib.sha1(source_id.encode("utf-8")).hexdigest()[:12]
        card_key = f"conversation_card_{suffix}"
        question_text_key = f"question_text_{suffix}"
        answer_text_key = f"answer_text_{suffix}"
        st.html(
            f"""
<style>
.st-key-{question_text_key} p,
.st-key-{answer_text_key} p {{
  font-size: 17px !important;
  line-height: 1.5 !important;
}}
.st-key-{question_text_key} strong,
.st-key-{answer_text_key} strong {{
  font-size: 18px !important;
}}
</style>
""",
        )
        with st.container(key=card_key, border=True):
            context: dict[str, Any] | None = None
            if question_message is not None:
                question_text = question_message["content"]
                context = (
                    _assistant_visual_context(
                        answer_message,
                        question_text,
                        source_id,
                        language,
                    )
                    if answer_message is not None
                    else _pending_question_context(
                        question_text,
                        source_id,
                    )
                )
                with st.chat_message("user", avatar=":material/person:"):
                    st.caption(student_name or "Student")
                    _render_card_heading(f"{labels['question']} {turn_number}", 20)
                    with st.container(key=question_text_key):
                        st.markdown(question_text)
                    render_visual_shortcuts(
                        dict(context, answer_visible=False),
                        language,
                        key_prefix=f"learn_question_{suffix}",
                    )

            if answer_message is not None:
                if context is None:
                    context = _assistant_visual_context(
                        answer_message,
                        _previous_user_question(messages, turn_number - 1),
                        source_id,
                        language,
                    )
                with st.chat_message("assistant", avatar=":material/school:"):
                    st.caption("AI Tutor")
                    _render_card_heading(f"{labels['answer']} {turn_number}", 20)
                    with st.container(key=answer_text_key):
                        st.markdown(format_tutor_response(answer_message["content"]))
                    render_visual_shortcuts(
                        context,
                        language,
                        key_prefix=f"learn_answer_{suffix}",
                    )
                    _render_quick_check(
                        source_id=source_id,
                        suffix=suffix,
                        answer_message=answer_message,
                        topic=topic,
                        difficulty=difficulty,
                        level=level,
                        language=language,
                    )

            if context is not None:
                contexts[source_id] = context

    return contexts


def _render_quick_check(
    source_id: str,
    suffix: str,
    answer_message: dict[str, Any],
    topic: str,
    difficulty: str,
    level: str,
    language: str,
) -> None:
    quick_checks = st.session_state.quick_checks
    quick_check = quick_checks.get(source_id)

    if quick_check is None:
        if st.button(
            "Try a Quick Check",
            key=f"quick_check_generate_{suffix}",
            icon=":material/quiz:",
        ):
            question_topic = answer_message.get("topic", topic)
            try:
                with st.spinner("Preparing a quick check..."):
                    question = generate_practice_question(
                        topic=question_topic,
                        difficulty=difficulty,
                        level=level,
                        recent_questions=get_asked_questions(question_topic),
                        language=language,
                    )
                    record_asked_question(question_topic, question["question"])
                quick_checks[source_id] = {
                    "question": question,
                    "result": None,
                }
                st.rerun()
            except (GeminiServiceError, ValueError, OSError) as exc:
                st.error(f"Could not prepare a quick check: {exc}")
        return

    question = quick_check["question"]
    with st.container(border=True):
        st.markdown("**Quick Check**")
        st.markdown(question["question"])
        result = quick_check.get("result")

        if result is not None:
            if result["is_correct"]:
                st.success("Correct! Great work.")
            else:
                st.error("Not quite. Review the answer and explanation.")
            st.markdown(f"**Correct answer:** {result['correct_answer']}")
            st.write(result["explanation"])
            return

        with st.form(f"quick_check_form_{suffix}"):
            selected = st.radio(
                "Choose your answer:",
                question["options"],
                index=None,
                key=f"quick_check_radio_{suffix}",
            )
            submitted = st.form_submit_button("Check Answer", type="primary")

        if submitted:
            if selected is None:
                st.warning("Please select an answer.")
                return

            selected_index = question["options"].index(selected)
            quick_check["result"] = evaluate_mcq_answer(
                question,
                selected_index,
            )
            st.rerun()


def _conversation_turns(
    messages: list[dict[str, Any]],
) -> list[tuple[dict[str, Any] | None, dict[str, Any] | None, str]]:
    turns: list[
        tuple[dict[str, Any] | None, dict[str, Any] | None, str]
    ] = []
    index = 0
    turn_number = 0
    while index < len(messages):
        message = messages[index]
        turn_number += 1
        if message["role"] == "user":
            answer_index = next(
                (
                    candidate_index
                    for candidate_index in range(index + 1, len(messages))
                    if messages[candidate_index]["role"] == "assistant"
                    and not any(
                        earlier["role"] == "user"
                        for earlier in messages[index + 1 : candidate_index]
                    )
                ),
                None,
            )
            answer = messages[answer_index] if answer_index is not None else None
            source_id = (
                message.get("id")
                or (answer.get("id") if answer else None)
                or f"learn-turn-{turn_number}"
            )
            turns.append((message, answer, source_id))
            index = answer_index + 1 if answer_index is not None else index + 1
        else:
            source_id = message.get("id") or f"learn-answer-{turn_number}"
            turns.append((None, message, source_id))
            index += 1

    return turns


def _render_card_heading(text: str, font_size: int) -> None:
    st.markdown(
        f"<div style='font-size:{font_size}px;font-weight:700;"
        f"line-height:1.35;margin:0.35rem 0 0.4rem;'>{escape(text)}</div>",
        unsafe_allow_html=True,
    )


def _previous_user_question(messages: list[dict[str, Any]], index: int) -> str:
    for message in reversed(messages[:index]):
        if message["role"] == "user":
            return message["content"]
    return ""


def _assistant_visual_context(
    message: dict[str, Any],
    question: str,
    source_id: str,
    language: str = "English",
) -> dict[str, Any]:
    visual_data = message
    original_language = message.get("original_language", language)
    content_language = message.get("content_language", original_language)
    if content_language != original_language or not all(
        key in message
        for key in ("visual_question", "visual_answer", "visual_steps")
    ):
        visual_data = parse_tutor_response(message.get("content", ""), question)
    record = {
        "question": question or "Student question",
        "options": ["Answer", "Option 2", "Option 3", "Option 4"],
        "answer_index": 0,
        "explanation": visual_data.get("answer", message.get("content", "")),
        "visual_question": visual_data["visual_question"],
        "visual_answer": visual_data["visual_answer"],
        "visual_steps": visual_data["visual_steps"],
        "visual_fallback": visual_data.get("visual_fallback", False),
    }
    return make_question_visual_context(source_id, record, answer_visible=True)


def _pending_question_context(
    question: str,
    source_id: str,
) -> dict[str, Any]:
    parsed = parse_tutor_response("", question)
    record = {
        "question": question,
        "options": ["Answer", "Option 2", "Option 3", "Option 4"],
        "answer_index": 0,
        "explanation": "",
        "visual_question": parsed["visual_question"],
        "visual_answer": parsed["visual_answer"],
        "visual_steps": parsed["visual_steps"],
        "visual_fallback": parsed["visual_fallback"],
    }
    return make_question_visual_context(source_id, record, answer_visible=False)


def _select_learn_context(
    contexts: dict[str, dict[str, Any]],
    topic: str,
    language: str,
) -> dict[str, Any]:
    selection = st.session_state.get("visual_selection")
    if isinstance(selection, dict) and selection.get("id") in contexts:
        context = contexts[selection["id"]]
    elif contexts:
        context = list(contexts.values())[-1]
    else:
        context = make_topic_visual_context(topic, language)
    st.session_state.active_visual_context = context
    return context
