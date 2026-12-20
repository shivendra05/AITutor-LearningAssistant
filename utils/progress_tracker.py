"""Persistent session progress tracking for strengths, weaknesses, and quiz history."""

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Literal

import streamlit as st

from config import settings
from config.settings import PASS_PERCENTAGE
from core.language import build_language_instruction


def _empty_topic_record() -> dict[str, int]:
    """Return a fresh per-topic counters dictionary."""
    return {
        "practice_attempts": 0,
        "practice_correct": 0,
        "quiz_attempts": 0,
        "quiz_correct": 0,
    }


def load_performance_history(
    history_file: Path | None = None,
    quiz_history_file: Path | None = None,
) -> dict[str, Any]:
    """Load persisted topic performance and quiz history from JSON."""
    target = history_file or settings.PERFORMANCE_HISTORY_FILE
    if not target.exists():
        return {
            "topic_performance": {},
            "quiz_history": load_quiz_history(quiz_history_file),
        }

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise OSError(f"Could not read saved progress from {target}.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Saved progress in {target} is not valid JSON.") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Saved progress in {target} has an invalid structure.")

    topic_perf = raw.get("topic_performance", {})
    quiz_hist = raw.get("quiz_history", [])
    if not isinstance(topic_perf, dict) or not isinstance(quiz_hist, list):
        raise ValueError(f"Saved progress in {target} has an invalid structure.")
    if (quiz_history_file or settings.QUIZ_HISTORY_FILE).exists():
        quiz_hist = load_quiz_history(quiz_history_file)
    return {
        "topic_performance": topic_perf,
        "quiz_history": quiz_hist,
    }


def load_quiz_history(history_file: Path | None = None) -> list[dict[str, Any]]:
    """Load completed quiz records from their dedicated JSON history file."""
    target = history_file or settings.QUIZ_HISTORY_FILE
    if not target.exists():
        return []

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise OSError(f"Could not read quiz history from {target}.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Quiz history in {target} is not valid JSON.") from exc

    if not isinstance(raw, list) or not all(isinstance(item, dict) for item in raw):
        raise ValueError(f"Quiz history in {target} has an invalid structure.")
    return raw


def save_quiz_history(
    quiz_history: list[dict[str, Any]],
    history_file: Path | None = None,
) -> None:
    """Persist completed quiz records to their dedicated JSON history file."""
    target = history_file or settings.QUIZ_HISTORY_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(quiz_history, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def save_performance_history(
    topic_performance: dict[str, dict[str, int]],
    quiz_history: list[dict[str, Any]],
    history_file: Path | None = None,
) -> None:
    """Persist topic performance and quiz history to JSON."""
    target = history_file or settings.PERFORMANCE_HISTORY_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "topic_performance": topic_performance,
        "quiz_history": quiz_history,
    }
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def record_topic_attempt(
    topic: str,
    mode: Literal["practice", "quiz"],
    is_correct: bool,
    history_file: Path | None = None,
) -> None:
    """Record a single Practice or Quiz attempt and persist progress."""
    if not topic:
        return

    performance = st.session_state.setdefault("topic_performance", {})
    record = performance.setdefault(topic, _empty_topic_record())

    attempts_key = f"{mode}_attempts"
    correct_key = f"{mode}_correct"
    record[attempts_key] = record.get(attempts_key, 0) + 1
    if is_correct:
        record[correct_key] = record.get(correct_key, 0) + 1

    st.session_state.learning_recommendation = None
    save_performance_history(
        topic_performance=performance,
        quiz_history=st.session_state.get("quiz_history", []),
        history_file=history_file,
    )


def record_quiz_completion(
    student_name: str,
    topic: str,
    difficulty: str,
    level: str,
    score: int,
    total: int,
    pass_percentage: int = PASS_PERCENTAGE,
    history_file: Path | None = None,
    quiz_history_file: Path | None = None,
) -> dict[str, Any]:
    """Append a completed quiz summary entry and persist performance history."""
    safe_total = max(total, 1)
    percentage = round((score / safe_total) * 100, 1)
    now = datetime.now()
    entry = {
        "date": now.date().isoformat(),
        "timestamp": now.strftime("%Y-%m-%d %H:%M"),
        "student_name": student_name.strip() or "Learner",
        "topic": topic,
        "difficulty": difficulty,
        "level": level,
        "score": score,
        "total": total,
        "percentage": percentage,
        "passed": percentage >= pass_percentage,
    }

    quiz_history = st.session_state.setdefault("quiz_history", [])
    quiz_history.append(entry)
    save_performance_history(
        topic_performance=st.session_state.get("topic_performance", {}),
        quiz_history=quiz_history,
        history_file=history_file,
    )
    save_quiz_history(quiz_history, history_file=quiz_history_file)
    return entry


def build_fallback_recommendation(
    student_name: str,
    summary: dict[str, Any],
    language: str = "English",
) -> dict[str, str]:
    """Create a deterministic study recommendation when AI output is unavailable."""
    build_language_instruction(language)
    display_name = student_name.strip() or "Learner"
    total_attempts = summary["total_attempts"]
    total_correct = summary["total_correct"]
    accuracy = summary["overall_accuracy"]
    recommended_topic = summary["recommended_next_topic"]

    if language != "English":
        return _build_translated_fallback_recommendation(
            language=language,
            display_name=display_name,
            total_attempts=total_attempts,
            total_correct=total_correct,
            accuracy=accuracy,
            recommended_topic=recommended_topic,
            has_weak_topics=bool(summary["needs_practice"]),
            has_unattempted_topics=bool(summary["unattempted_topics"]),
        )

    if total_attempts == 0:
        return {
            "performance_summary": (
                f"Welcome, {display_name}! Start with Learn or Practice Mode "
                "to build your personalized Algebra progress profile."
            ),
            "recommended_next_lesson": recommended_topic,
            "reason": (
                "Variables are the foundation for all Class 8 Algebra topics."
            ),
            "study_tip": (
                "Read one worked example in Learn Mode before trying Practice questions."
            ),
        }

    if summary["needs_practice"]:
        weak_list = ", ".join(summary["needs_practice"])
        reason = (
            f"You scored {accuracy:.0f}% overall ({total_correct}/{total_attempts}), "
            f"and revisiting {weak_list} will strengthen your accuracy."
        )
        tip = (
            f"Switch to Learn Mode on {recommended_topic}, ask for a step-by-step "
            "example, and then solve 3 Easy practice questions."
        )
    elif summary["unattempted_topics"]:
        reason = (
            f"Great work so far ({total_correct}/{total_attempts} correct, "
            f"{accuracy:.0f}% accuracy)! You are ready to explore {recommended_topic}."
        )
        tip = (
            f"Start {recommended_topic} at Beginner/Easy to build confidence "
            "before taking the 5-question quiz."
        )
    else:
        reason = (
            f"Strong performance across all attempted topics "
            f"({total_correct}/{total_attempts} correct, {accuracy:.0f}% accuracy)!"
        )
        tip = (
            f"Try {recommended_topic} at Medium or Hard difficulty to challenge yourself."
        )

    return {
        "performance_summary": (
            f"{display_name}, you have answered {total_correct} out of "
            f"{total_attempts} questions correctly ({accuracy:.0f}% accuracy)."
        ),
        "recommended_next_lesson": recommended_topic,
        "reason": reason,
        "study_tip": tip,
    }


_FALLBACK_COPY = {
    "Hindi": {
        "welcome": "स्वागत है, {name}! अपनी प्रगति शुरू करने के लिए Learn या Practice Mode चुनें।",
        "welcome_reason": "Variables कक्षा 8 के सभी बीजगणित विषयों की नींव हैं।",
        "welcome_tip": "Practice प्रश्नों से पहले Learn Mode में एक हल किया हुआ उदाहरण पढ़ें।",
        "summary": "{name}, आपने {total_correct} में से {total_attempts} प्रश्न सही किए ({accuracy:.0f}% सटीकता)।",
        "weak_reason": "आपकी कुल सटीकता {accuracy:.0f}% ({total_correct}/{total_attempts}) है। {topic} का अभ्यास करने से सुधार होगा।",
        "weak_tip": "Learn Mode में {topic} का चरण-दर-चरण उदाहरण माँगें, फिर 3 Easy प्रश्न हल करें।",
        "new_reason": "अच्छा काम ({total_correct}/{total_attempts} सही, {accuracy:.0f}%)! अब {topic} सीखें।",
        "new_tip": "5 प्रश्नों की क्विज़ से पहले {topic} को Beginner/Easy स्तर पर शुरू करें।",
        "strong_reason": "सभी अभ्यास किए गए विषयों में अच्छा प्रदर्शन ({total_correct}/{total_attempts} सही, {accuracy:.0f}%)!",
        "strong_tip": "अब खुद को चुनौती देने के लिए {topic} को Medium या Hard स्तर पर आज़माएँ।",
    },
    "Marathi": {
        "welcome": "स्वागत आहे, {name}! प्रगती सुरू करण्यासाठी Learn किंवा Practice Mode निवडा.",
        "welcome_reason": "Variables हा इयत्ता 8 च्या सर्व बीजगणित विषयांचा पाया आहे.",
        "welcome_tip": "Practice प्रश्न सोडवण्यापूर्वी Learn Mode मधील एक उदाहरण वाचा.",
        "summary": "{name}, तुम्ही {total_attempts} पैकी {total_correct} प्रश्न बरोबर सोडवले ({accuracy:.0f}% अचूकता).",
        "weak_reason": "तुमची एकूण अचूकता {accuracy:.0f}% ({total_correct}/{total_attempts}) आहे. {topic} चा सराव केल्याने सुधारणा होईल.",
        "weak_tip": "Learn Mode मध्ये {topic} चे टप्प्याटप्प्याने उदाहरण मागा, नंतर 3 Easy प्रश्न सोडवा.",
        "new_reason": "छान काम ({total_correct}/{total_attempts} बरोबर, {accuracy:.0f}%)! आता {topic} शिका.",
        "new_tip": "5 प्रश्नांच्या क्विझपूर्वी {topic} Beginner/Easy स्तरावर सुरू करा.",
        "strong_reason": "सराव केलेल्या सर्व विषयांत चांगली कामगिरी ({total_correct}/{total_attempts} बरोबर, {accuracy:.0f}%)!",
        "strong_tip": "आव्हानासाठी आता {topic} Medium किंवा Hard स्तरावर सोडवा.",
    },
    "Telugu": {
        "welcome": "స్వాగతం, {name}! మీ అభ్యాస పురోగతిని ప్రారంభించడానికి Learn లేదా Practice Mode ఎంచుకోండి.",
        "welcome_reason": "8వ తరగతి బీజగణితంలోని అన్ని అంశాలకు Variables పునాది.",
        "welcome_tip": "Practice ప్రశ్నలకు ముందు Learn Modeలో ఒక ఉదాహరణను చదవండి.",
        "summary": "{name}, మీరు {total_attempts}లో {total_correct} ప్రశ్నలకు సరైన సమాధానం ఇచ్చారు ({accuracy:.0f}% ఖచ్చితత్వం).",
        "weak_reason": "మీ మొత్తం ఖచ్చితత్వం {accuracy:.0f}% ({total_correct}/{total_attempts}). {topic}ను మళ్లీ అభ్యసిస్తే మెరుగుపడుతుంది.",
        "weak_tip": "Learn Modeలో {topic} దశలవారీ ఉదాహరణ అడిగి, తర్వాత 3 Easy ప్రశ్నలు పరిష్కరించండి.",
        "new_reason": "బాగా చేశారు ({total_correct}/{total_attempts} సరైనవి, {accuracy:.0f}%)! ఇప్పుడు {topic} నేర్చుకోండి.",
        "new_tip": "5 ప్రశ్నల క్విజ్‌కు ముందు {topic}ను Beginner/Easy స్థాయిలో ప్రారంభించండి.",
        "strong_reason": "అభ్యసించిన అన్ని అంశాల్లో మంచి ప్రదర్శన ({total_correct}/{total_attempts} సరైనవి, {accuracy:.0f}%)!",
        "strong_tip": "సవాలుగా ఉండేందుకు {topic}ను Medium లేదా Hard స్థాయిలో ప్రయత్నించండి.",
    },
}


def _build_translated_fallback_recommendation(
    language: str,
    display_name: str,
    total_attempts: int,
    total_correct: int,
    accuracy: float,
    recommended_topic: str,
    has_weak_topics: bool,
    has_unattempted_topics: bool,
) -> dict[str, str]:
    copy = _FALLBACK_COPY[language]
    values = {
        "name": display_name,
        "total_attempts": total_attempts,
        "total_correct": total_correct,
        "accuracy": accuracy,
        "topic": recommended_topic,
    }

    if total_attempts == 0:
        summary = copy["welcome"].format(**values)
        reason = copy["welcome_reason"]
        tip = copy["welcome_tip"]
    else:
        summary = copy["summary"].format(**values)
        if has_weak_topics:
            reason = copy["weak_reason"].format(**values)
            tip = copy["weak_tip"].format(**values)
        elif has_unattempted_topics:
            reason = copy["new_reason"].format(**values)
            tip = copy["new_tip"].format(**values)
        else:
            reason = copy["strong_reason"].format(**values)
            tip = copy["strong_tip"].format(**values)

    return {
        "performance_summary": summary,
        "recommended_next_lesson": recommended_topic,
        "reason": reason,
        "study_tip": tip,
    }
