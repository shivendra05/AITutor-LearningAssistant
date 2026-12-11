"""Persistent and session-scoped question memory with Python deduplication."""

from difflib import SequenceMatcher
import json
from pathlib import Path
import re
from typing import Any

import streamlit as st

from config import settings


def normalize_question_text(text: str) -> str:
    """Normalize question text for duplicate comparison."""
    lowered = text.lower().strip()
    without_punct = re.sub(r"[^\w\s]", "", lowered)
    return re.sub(r"\s+", " ", without_punct).strip()


def is_duplicate_question(
    question_text: str,
    existing_questions: list[str],
    similarity_threshold: float = 0.94,
) -> bool:
    """Return True if question_text matches or closely resembles any existing question."""
    candidate = normalize_question_text(question_text)
    if not candidate:
        return False

    for existing in existing_questions:
        norm_existing = normalize_question_text(existing)
        if not norm_existing:
            continue
        if candidate == norm_existing:
            return True
        if SequenceMatcher(None, candidate, norm_existing).ratio() >= similarity_threshold:
            return True

    return False


def load_question_history(
    history_file: Path | None = None,
) -> dict[str, list[str]]:
    """Load persisted question history by topic from JSON."""
    target = history_file or settings.QUESTION_HISTORY_FILE
    if not target.exists():
        return {}

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise OSError(f"Could not read question history from {target}.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Question history in {target} is not valid JSON.") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Question history in {target} has an invalid structure.")

    cleaned: dict[str, list[str]] = {}
    for topic, items in raw.items():
        if not isinstance(topic, str) or not isinstance(items, list) or not all(
            isinstance(item, str) for item in items
        ):
            raise ValueError(f"Question history in {target} has an invalid structure.")
        cleaned[topic] = [item.strip() for item in items if item.strip()]
    return cleaned


def save_question_history(
    history: dict[str, list[str]],
    history_file: Path | None = None,
) -> None:
    """Persist question history by topic to JSON."""
    target = history_file or settings.QUESTION_HISTORY_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(history, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def get_asked_questions(
    topic: str,
    history_file: Path | None = None,
) -> list[str]:
    """Return previously asked question texts for the topic from session and disk."""
    disk_history = load_question_history(history_file=history_file).get(topic, [])
    session_memory = st.session_state.get("asked_questions", {})
    session_history = list(session_memory.get(topic, []))

    merged: list[str] = []
    for text in disk_history + session_history:
        if text not in merged:
            merged.append(text)
    return merged


def record_asked_question(
    topic: str,
    question_text: str,
    max_history: int = 50,
    history_file: Path | None = None,
) -> None:
    """Record a question text in session state and persistent JSON history."""
    cleaned = question_text.strip()
    if not cleaned:
        return

    memory = st.session_state.setdefault("asked_questions", {})
    topic_history = memory.setdefault(topic, [])
    if not is_duplicate_question(cleaned, topic_history, similarity_threshold=0.98):
        topic_history.append(cleaned)
        if len(topic_history) > max_history:
            del topic_history[:-max_history]

    disk_history = load_question_history(history_file=history_file)
    disk_topic = disk_history.setdefault(topic, [])
    if not is_duplicate_question(cleaned, disk_topic, similarity_threshold=0.98):
        disk_topic.append(cleaned)
        if len(disk_topic) > max_history:
            del disk_topic[:-max_history]
        save_question_history(disk_history, history_file=history_file)


def record_asked_questions(
    topic: str,
    questions: list[dict[str, Any]],
    max_history: int = 50,
    history_file: Path | None = None,
) -> None:
    """Record a batch of generated questions in session and disk memory."""
    for question in questions:
        text = question.get("question", "")
        if isinstance(text, str):
            record_asked_question(
                topic,
                text,
                max_history=max_history,
                history_file=history_file,
            )


def clear_question_memory(
    topic: str | None = None,
    history_file: Path | None = None,
) -> None:
    """Clear stored question history for one topic or all topics."""
    memory = st.session_state.get("asked_questions")
    if isinstance(memory, dict):
        if topic is None:
            memory.clear()
        else:
            memory.pop(topic, None)

    disk_history = load_question_history(history_file=history_file)
    if disk_history:
        if topic is None:
            disk_history.clear()
        else:
            disk_history.pop(topic, None)
        save_question_history(disk_history, history_file=history_file)
