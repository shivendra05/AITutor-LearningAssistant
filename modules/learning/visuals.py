"""Local, language-neutral algebra diagrams for the Visual Learning Assistant."""

import hashlib
from html import escape
from typing import Any

import streamlit as st

from config.settings import SUPPORTED_LANGUAGES, TOPICS
from core.prompts import build_visual_explanation_prompt
from services import gemini_service
from services.gemini_service import GeminiServiceError
from services.visual_service import build_visual_svg

_VISUAL_COPY = {
    "English": {
        "description": {
            "Variables": "The letter x stands for an unknown or changing value.",
            "Algebraic Expressions": "Three x-tiles and two unit tiles make 3x + 2.",
            "Linear Equations": "An equation keeps both sides of the balance equal.",
            "Solving Equations": "Subtract 3 from both sides to find x = 4.",
            "Algebra Word Problems": "Turn the story into an equation, then find the unknown.",
        },
    },
    "Hindi": {
        "description": {
            "Variables": "x अक्षर किसी अज्ञात या बदलते मान को दर्शाता है।",
            "Algebraic Expressions": "तीन x-टाइल और दो इकाई-टाइल मिलकर 3x + 2 बनाते हैं।",
            "Linear Equations": "समीकरण में संतुलन के दोनों पक्ष बराबर रहते हैं।",
            "Solving Equations": "x = 4 पाने के लिए दोनों पक्षों से 3 घटाएँ।",
            "Algebra Word Problems": "कहानी को समीकरण में बदलें और अज्ञात मान खोजें।",
        },
    },
    "Marathi": {
        "description": {
            "Variables": "x हे अक्षर अज्ञात किंवा बदलणारी किंमत दर्शवते.",
            "Algebraic Expressions": "तीन x-टाइल आणि दोन एकक-टाइल मिळून 3x + 2 होतात.",
            "Linear Equations": "समीकरणात तराजूच्या दोन्ही बाजू समान राहतात.",
            "Solving Equations": "x = 4 शोधण्यासाठी दोन्ही बाजूंमधून 3 वजा करा.",
            "Algebra Word Problems": "कथेचे समीकरणात रूपांतर करा आणि अज्ञात किंमत शोधा.",
        },
    },
    "Telugu": {
        "description": {
            "Variables": "x అనే అక్షరం తెలియని లేదా మారే విలువను సూచిస్తుంది.",
            "Algebraic Expressions": "మూడు x టైల్స్, రెండు యూనిట్ టైల్స్ కలిపి 3x + 2 అవుతాయి.",
            "Linear Equations": "సమీకరణంలో త్రాసు రెండు వైపులా సమానంగా ఉంటాయి.",
            "Solving Equations": "x = 4 కనుగొనడానికి రెండు వైపులా 3 తీసివేయండి.",
            "Algebra Word Problems": "కథను సమీకరణంగా మార్చి, తెలియని విలువను కనుగొనండి.",
        },
    },
}

_DIAGRAMS = {
    "Variables": """
      <circle cx="205" cy="170" r="76" fill="#DBEAFE" stroke="#1565C0" stroke-width="4"/>
      <text x="205" y="195" text-anchor="middle" font-size="76" font-weight="700" fill="#0D47A1">x</text>
      <path d="M310 170h105m-22-22 22 22-22 22" fill="none" stroke="#475569" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="515" cy="170" r="76" fill="#FFEDD5" stroke="#EA580C" stroke-width="4"/>
      <text x="515" y="195" text-anchor="middle" font-size="76" font-weight="700" fill="#9A3412">?</text>
    """,
    "Algebraic Expressions": """
      <rect x="70" y="90" width="115" height="90" rx="14" fill="#DBEAFE" stroke="#1565C0" stroke-width="3"/>
      <rect x="205" y="90" width="115" height="90" rx="14" fill="#DBEAFE" stroke="#1565C0" stroke-width="3"/>
      <rect x="340" y="90" width="115" height="90" rx="14" fill="#DBEAFE" stroke="#1565C0" stroke-width="3"/>
      <text x="127" y="150" text-anchor="middle" font-size="48" font-weight="700" fill="#0D47A1">x</text>
      <text x="262" y="150" text-anchor="middle" font-size="48" font-weight="700" fill="#0D47A1">x</text>
      <text x="397" y="150" text-anchor="middle" font-size="48" font-weight="700" fill="#0D47A1">x</text>
      <rect x="485" y="90" width="76" height="90" rx="12" fill="#FFEDD5" stroke="#EA580C" stroke-width="3"/>
      <rect x="574" y="90" width="76" height="90" rx="12" fill="#FFEDD5" stroke="#EA580C" stroke-width="3"/>
      <text x="360" y="270" text-anchor="middle" font-size="64" font-weight="700" fill="#1E293B">3x + 2</text>
    """,
    "Linear Equations": """
      <path d="M360 105 310 280h100z" fill="#E2E8F0" stroke="#475569" stroke-width="4" stroke-linejoin="round"/>
      <path d="M130 105h460" stroke="#334155" stroke-width="8" stroke-linecap="round"/>
      <path d="M190 115v62m-95 0h190l-28 55H123z" fill="#DBEAFE" stroke="#1565C0" stroke-width="4" stroke-linejoin="round"/>
      <path d="M530 115v62m-95 0h190l-28 55H463z" fill="#FFEDD5" stroke="#EA580C" stroke-width="4" stroke-linejoin="round"/>
      <text x="190" y="158" text-anchor="middle" font-size="38" font-weight="700" fill="#0D47A1">2x + 3</text>
      <text x="530" y="158" text-anchor="middle" font-size="42" font-weight="700" fill="#9A3412">11</text>
    """,
    "Solving Equations": """
      <rect x="55" y="105" width="245" height="112" rx="20" fill="#DBEAFE" stroke="#1565C0" stroke-width="4"/>
      <text x="177" y="177" text-anchor="middle" font-size="52" font-weight="700" fill="#0D47A1">x + 3 = 7</text>
      <path d="M325 160h65m-23-23 23 23-23 23" fill="none" stroke="#475569" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
      <rect x="420" y="105" width="245" height="112" rx="20" fill="#FFEDD5" stroke="#EA580C" stroke-width="4"/>
      <text x="542" y="177" text-anchor="middle" font-size="58" font-weight="700" fill="#9A3412">x = 4</text>
      <path d="M120 275h160m-160 0 22-18m-22 18 22 18M440 275h160m-160 0 22-18m-22 18 22 18" fill="none" stroke="#64748B" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
    """,
    "Algebra Word Problems": """
      <path d="M80 105h105v145H80z" fill="#DBEAFE" stroke="#1565C0" stroke-width="4" stroke-linejoin="round"/>
      <path d="M102 142h62m-62 28h62m-62 28h46" stroke="#0D47A1" stroke-width="5" stroke-linecap="round"/>
      <path d="M220 175h74m-23-23 23 23-23 23" fill="none" stroke="#475569" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
      <rect x="315" y="105" width="190" height="145" rx="18" fill="#FFEDD5" stroke="#EA580C" stroke-width="4"/>
      <text x="410" y="190" text-anchor="middle" font-size="44" font-weight="700" fill="#334155">3x + 2 = 14</text>
      <path d="M525 175h62m-23-23 23 23-23 23" fill="none" stroke="#475569" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="635" cy="175" r="58" fill="#DCFCE7" stroke="#15803D" stroke-width="4"/>
      <text x="635" y="192" text-anchor="middle" font-size="48" font-weight="700" fill="#166534">x=4</text>
    """,
}

_VISUAL_UI = {
    "English": {
        "question": "Question",
        "answer": "Answer",
        "steps": "Step visuals",
        "all": "All visuals",
        "show_question": "Show question visual",
        "show_answer": "Show answer visual",
        "show_step": "Show visual ↓",
        "show_all": "View all visuals",
        "previous": "← Previous step",
        "next": "Next step →",
        "explain": "Explain this diagram",
        "fallback": "Using a simple visual fallback because detailed visual data was unavailable.",
        "topic_check": "Topic suggestion",
        "suggested_topic": "Suggested topic",
        "switch_to": "Switch to",
        "continue_current": "Continue with current topic",
        "no_topic": "No supported Algebra topic was identified.",
        "classifier_failed": "Could not check the topic. You can continue with the current topic.",
    },
    "Hindi": {
        "question": "प्रश्न",
        "answer": "उत्तर",
        "steps": "चरण के दृश्य",
        "all": "सभी दृश्य",
        "show_question": "प्रश्न का दृश्य देखें",
        "show_answer": "उत्तर का दृश्य देखें",
        "show_step": "दृश्य देखें ↓",
        "show_all": "सभी दृश्य देखें",
        "previous": "← पिछला चरण",
        "next": "अगला चरण →",
        "explain": "इस चित्र को समझाएँ",
        "fallback": "विस्तृत दृश्य उपलब्ध नहीं था, इसलिए सरल दृश्य दिखाया जा रहा है।",
        "topic_check": "विषय का सुझाव",
        "suggested_topic": "सुझाया गया विषय",
        "switch_to": "इस विषय पर जाएँ",
        "continue_current": "वर्तमान विषय जारी रखें",
        "no_topic": "कोई उपयुक्त बीजगणित विषय नहीं मिला।",
        "classifier_failed": "विषय की जाँच नहीं हो सकी। आप वर्तमान विषय जारी रख सकते हैं।",
    },
    "Marathi": {
        "question": "प्रश्न",
        "answer": "उत्तर",
        "steps": "टप्प्यांची दृश्ये",
        "all": "सर्व दृश्ये",
        "show_question": "प्रश्नाचे दृश्य पहा",
        "show_answer": "उत्तराचे दृश्य पहा",
        "show_step": "दृश्य पहा ↓",
        "show_all": "सर्व दृश्ये पहा",
        "previous": "← मागील टप्पा",
        "next": "पुढील टप्पा →",
        "explain": "हे चित्र समजावून सांगा",
        "fallback": "तपशीलवार दृश्य उपलब्ध नसल्याने साधे दृश्य दाखवत आहोत.",
        "topic_check": "विषयाची सूचना",
        "suggested_topic": "सुचवलेला विषय",
        "switch_to": "या विषयाकडे वळा",
        "continue_current": "सध्याचा विषय सुरू ठेवा",
        "no_topic": "योग्य बीजगणित विषय ओळखता आला नाही.",
        "classifier_failed": "विषय तपासता आला नाही. तुम्ही सध्याचा विषय सुरू ठेवू शकता.",
    },
    "Telugu": {
        "question": "ప్రశ్న",
        "answer": "సమాధానం",
        "steps": "దశల దృశ్యాలు",
        "all": "అన్ని దృశ్యాలు",
        "show_question": "ప్రశ్న దృశ్యాన్ని చూపించు",
        "show_answer": "సమాధాన దృశ్యాన్ని చూపించు",
        "show_step": "దృశ్యాన్ని చూపించు ↓",
        "show_all": "అన్ని దృశ్యాలను చూపించు",
        "previous": "← మునుపటి దశ",
        "next": "తదుపరి దశ →",
        "explain": "ఈ చిత్రాన్ని వివరించు",
        "fallback": "వివరమైన దృశ్య సమాచారం అందుబాటులో లేదు, కాబట్టి సరళమైన దృశ్యాన్ని చూపిస్తున్నాం.",
        "topic_check": "విషయ సూచన",
        "suggested_topic": "సూచించిన విషయం",
        "switch_to": "ఈ విషయానికి మారండి",
        "continue_current": "ప్రస్తుత విషయాన్ని కొనసాగించండి",
        "no_topic": "సరిపోయే బీజగణిత విషయం గుర్తించబడలేదు.",
        "classifier_failed": "విషయాన్ని తనిఖీ చేయలేకపోయాం. ప్రస్తుత విషయాన్ని కొనసాగించవచ్చు.",
    },
}


def get_visual_ui_copy(language: str) -> dict[str, str]:
    """Return visual and conversation labels for a supported language."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported learning language: {language}")
    return _VISUAL_UI[language]


def build_topic_diagram(topic: str) -> str:
    """Return a self-contained SVG illustration for one supported algebra topic."""
    if topic not in TOPICS:
        raise ValueError(f"Unsupported visual-learning topic: {topic}")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="360" '
        'viewBox="0 0 720 360">'
        '<rect width="720" height="360" rx="24" fill="#FFFFFF"/>'
        f"{_DIAGRAMS[topic]}</svg>"
    )


def get_topic_description(topic: str, language: str) -> str:
    """Return a localized description for a supported topic visual."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported learning language: {language}")
    if topic not in TOPICS:
        raise ValueError(f"Unsupported visual-learning topic: {topic}")
    return _VISUAL_COPY[language]["description"][topic]


def make_topic_visual_context(
    topic: str,
    language: str,
) -> dict[str, Any]:
    """Return a lightweight visual context when no question is active."""
    description = get_topic_description(topic, language)
    return {
        "id": f"topic:{topic}:{language}",
        "question": {
            "title": topic,
            "description": description,
            "formula": "",
            "items": [{"kind": "concept", "label": "x", "count": 1}],
            "svg": build_topic_diagram(topic),
        },
        "answer": None,
        "steps": [],
        "answer_visible": False,
        "fallback": False,
    }


def select_visual(source_id: str, view: str, step_index: int = 0) -> None:
    """Persist the visual selection made from a learning module."""
    st.session_state.visual_selection = {
        "id": source_id,
        "view": view,
        "step_index": step_index,
    }


def _widget_suffix(source_id: str) -> str:
    return hashlib.sha1(source_id.encode("utf-8")).hexdigest()[:12]


def render_visual_shortcuts(
    context: dict[str, Any],
    language: str = "English",
    key_prefix: str = "visual_shortcut",
) -> None:
    """Render left-column controls for selecting synchronized visual views."""
    labels = _VISUAL_UI.get(language, _VISUAL_UI["English"])
    source_id = context["id"]
    suffix = f"{key_prefix}_{_widget_suffix(source_id)}"
    with st.container(horizontal=True, wrap=True):
        st.button(
            labels["show_question"],
            key=f"{suffix}_question",
            on_click=select_visual,
            args=(source_id, "question", 0),
        )
        if context.get("answer_visible"):
            st.button(
                labels["show_answer"],
                key=f"{suffix}_answer",
                on_click=select_visual,
                args=(source_id, "answer", 0),
            )
            for index in range(len(context.get("steps", []))):
                st.button(
                    labels["show_step"],
                    key=f"{suffix}_step_{index}",
                    on_click=select_visual,
                    args=(source_id, "step", index),
                )
            st.button(
                labels["show_all"],
                key=f"{suffix}_all",
                on_click=select_visual,
                args=(source_id, "all", 0),
            )


def _render_visual_card(
    visual: dict[str, Any],
    key: str,
    language: str,
) -> None:
    svg = visual.get("svg") or build_visual_svg(visual)
    st.image(
        svg,
        width="stretch",
        alt=f"{visual['title']}: {visual['description']}",
    )
    st.markdown(
        "<div style='font-size:17px;line-height:1.45;margin:0.25rem 0 0.75rem;'>"
        f"{escape(visual['description'])}</div>",
        unsafe_allow_html=True,
    )
    explanation_key = f"{key}:{language}"
    saved = st.session_state.get("visual_explanation")
    if isinstance(saved, dict) and saved.get("key") == explanation_key:
        st.info(saved["text"])
    labels = _VISUAL_UI.get(language, _VISUAL_UI["English"])
    if st.button(labels["explain"], key=f"explain_{_widget_suffix(explanation_key)}"):
        with st.spinner("Explaining the diagram..."):
            try:
                explanation = gemini_service.generate_content(
                    build_visual_explanation_prompt(
                        student_name=st.session_state.get("student_name", ""),
                        level=st.session_state.get("learning_level", "Beginner"),
                        topic=st.session_state.get("selected_topic", ""),
                        language=language,
                        visual=visual,
                        is_solution=key.split(":")[-1] != "question",
                    )
                )
                st.session_state.visual_explanation = {
                    "key": explanation_key,
                    "text": explanation,
                }
                st.rerun()
            except (GeminiServiceError, ValueError) as exc:
                st.error(f"Diagram explanation failed: {exc}")


def render_visual_panel(
    context: dict[str, Any] | None,
    language: str = "English",
) -> None:
    """Render the visual selected by the learning conversation or question."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported learning language: {language}")
    if context is None:
        return

    labels = _VISUAL_UI[language]
    source_id = context["id"]
    selection = st.session_state.get("visual_selection")
    if not isinstance(selection, dict) or selection.get("id") != source_id:
        select_visual(source_id, "question")
        selection = st.session_state.visual_selection

    views = [("question", labels["question"])]
    if context.get("answer_visible"):
        views.extend(
            [
                ("answer", labels["answer"]),
                ("step", labels["steps"]),
                ("all", labels["all"]),
            ]
        )
    with st.container(horizontal=True, wrap=True):
        for view, label in views:
            st.button(
                label,
                key=f"panel_{_widget_suffix(source_id)}_{view}",
                type="primary" if selection.get("view") == view else "secondary",
                on_click=select_visual,
                args=(source_id, view, 0),
            )

    view = selection.get("view", "question")
    if view != "question" and not context.get("answer_visible"):
        view = "question"
        select_visual(source_id, "question")
    steps = context.get("steps", [])

    if view == "all":
        visuals = [context["question"], context["answer"], *steps]
        for index, visual in enumerate(visuals):
            _render_visual_card(visual, f"{source_id}:all:{index}", language)
    elif view == "answer":
        _render_visual_card(context["answer"], f"{source_id}:answer", language)
    elif view == "step" and steps:
        step_index = min(max(selection.get("step_index", 0), 0), len(steps) - 1)
        with st.container(horizontal=True):
            st.button(
                labels["previous"],
                key=f"panel_{_widget_suffix(source_id)}_previous",
                disabled=step_index == 0,
                on_click=select_visual,
                args=(source_id, "step", step_index - 1),
            )
            st.caption(f"{step_index + 1} / {len(steps)}")
            st.button(
                labels["next"],
                key=f"panel_{_widget_suffix(source_id)}_next",
                disabled=step_index >= len(steps) - 1,
                on_click=select_visual,
                args=(source_id, "step", step_index + 1),
            )
        _render_visual_card(
            steps[step_index],
            f"{source_id}:step:{step_index}",
            language,
        )
    else:
        _render_visual_card(context["question"], f"{source_id}:question", language)

    if context.get("fallback"):
        st.caption(labels["fallback"])


def render_visual_guide(topic: str, language: str = "English") -> None:
    """Render a topic-specific diagram with the explanation in the selected language."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported learning language: {language}")

    svg = build_topic_diagram(topic)
    copy = _VISUAL_COPY[language]
    with st.container():
        st.image(
            svg,
            width="stretch",
            alt=f"{topic}: {copy['description'][topic]}",
        )
        st.caption(copy["description"][topic])
