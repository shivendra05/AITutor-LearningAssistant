"""Shared language support for AI prompts and visual learning labels."""

from config.settings import SUPPORTED_LANGUAGES

LANGUAGE_NATIVE_NAMES = {
    "English": "English",
    "Hindi": "हिन्दी",
    "Marathi": "मराठी",
    "Telugu": "తెలుగు",
}

_LANGUAGE_INSTRUCTIONS = {
    "English": "Write all student-facing content in English.",
    "Hindi": "Write all student-facing content in Hindi (हिन्दी).",
    "Marathi": "Write all student-facing content in Marathi (मराठी).",
    "Telugu": "Write all student-facing content in Telugu (తెలుగు).",
}

_TOPIC_FEEDBACK = {
    "English": {
        "Variables": "A variable represents an unknown or changing value.",
        "Algebraic Expressions": "Identify each term, coefficient, and constant before simplifying.",
        "Linear Equations": "A linear equation has a variable whose highest power is one.",
        "Solving Equations": "Keep both sides balanced by doing the same operation to each side.",
        "Algebra Word Problems": "Translate the important quantities and relationships into an equation.",
    },
    "Hindi": {
        "Variables": "चर किसी अज्ञात या बदलते मान को दर्शाता है।",
        "Algebraic Expressions": "सरल करने से पहले प्रत्येक पद, गुणांक और स्थिरांक पहचानें।",
        "Linear Equations": "रैखिक समीकरण में चर की सबसे बड़ी घात एक होती है।",
        "Solving Equations": "संतुलन बनाए रखने के लिए दोनों पक्षों पर एक ही क्रिया करें।",
        "Algebra Word Problems": "महत्वपूर्ण राशियों और उनके संबंधों को समीकरण में बदलें।",
    },
    "Marathi": {
        "Variables": "चल अज्ञात किंवा बदलणारी किंमत दर्शवतो.",
        "Algebraic Expressions": "साधे करण्यापूर्वी प्रत्येक पद, गुणांक आणि स्थिरांक ओळखा.",
        "Linear Equations": "रेषीय समीकरणात चलाची सर्वाधिक घात एक असते.",
        "Solving Equations": "समतोल राखण्यासाठी दोन्ही बाजूंवर एकच क्रिया करा.",
        "Algebra Word Problems": "महत्त्वाच्या राशी आणि त्यांचे संबंध समीकरणात मांडा.",
    },
    "Telugu": {
        "Variables": "చరరాశి తెలియని లేదా మారే విలువను సూచిస్తుంది.",
        "Algebraic Expressions": "సరళీకరించే ముందు ప్రతి పదం, గుణకం, స్థిరాంకాన్ని గుర్తించండి.",
        "Linear Equations": "సరళ సమీకరణంలో చరరాశి యొక్క అత్యధిక ఘాతం ఒకటి.",
        "Solving Equations": "సమతుల్యత కోసం రెండు వైపులా ఒకే చర్య చేయండి.",
        "Algebra Word Problems": "ముఖ్యమైన పరిమాణాలు, వాటి సంబంధాలను సమీకరణంగా మార్చండి.",
    },
}

def build_language_instruction(language: str) -> str:
    """Return a consistent output-language rule or reject unsupported languages."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported learning language: {language}")
    return (
        f"OUTPUT LANGUAGE: {_LANGUAGE_INSTRUCTIONS[language]} "
        "Use this language for every student-facing question, answer choice, "
        "hint, explanation, feedback, and recommendation. Keep required JSON "
        "keys, canonical topic names, and mathematical notation unchanged. "
        "Keep the student's name exactly as provided; do not translate or "
        "transliterate it."
    )


def get_topic_feedback(topic: str, language: str) -> str:
    """Return a short topic reminder in the selected learning language."""
    build_language_instruction(language)
    return _TOPIC_FEEDBACK[language].get(
        topic,
        "Review the explanation and connect it to the selected Algebra topic.",
    )
