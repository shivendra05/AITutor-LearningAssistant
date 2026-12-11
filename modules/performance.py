"""Topic-level learning performance calculations."""

from typing import Any

from config.settings import STRONG_AREA_THRESHOLD, TOPICS


def summarize_topic_performance(
    topic_performance: dict[str, dict[str, int]],
    strong_threshold: float = STRONG_AREA_THRESHOLD,
) -> dict[str, Any]:
    """Compute overall and per-topic performance, strengths, and weak areas."""
    topic_rows: list[dict[str, Any]] = []
    strong_areas: list[str] = []
    needs_practice: list[str] = []
    attempted_topics: set[str] = set()

    total_attempts = 0
    total_correct = 0
    ordered_topics = list(TOPICS) + [
        topic for topic in topic_performance if topic not in TOPICS
    ]

    for topic in ordered_topics:
        stats = topic_performance.get(topic)
        if not stats:
            continue

        practice_attempts = stats.get("practice_attempts", 0)
        practice_correct = stats.get("practice_correct", 0)
        quiz_attempts = stats.get("quiz_attempts", 0)
        quiz_correct = stats.get("quiz_correct", 0)
        attempts = practice_attempts + quiz_attempts
        if attempts <= 0:
            continue

        correct = practice_correct + quiz_correct
        accuracy = (correct / attempts) * 100
        status = "Strong" if accuracy >= strong_threshold else "Needs Practice"
        attempted_topics.add(topic)
        total_attempts += attempts
        total_correct += correct
        (strong_areas if status == "Strong" else needs_practice).append(topic)
        topic_rows.append(
            {
                "topic": topic,
                "practice_attempts": practice_attempts,
                "practice_correct": practice_correct,
                "quiz_attempts": quiz_attempts,
                "quiz_correct": quiz_correct,
                "attempts": attempts,
                "correct": correct,
                "accuracy": accuracy,
                "status": status,
            }
        )

    unattempted_topics = [topic for topic in TOPICS if topic not in attempted_topics]
    overall_accuracy = (
        (total_correct / total_attempts) * 100 if total_attempts > 0 else 0.0
    )

    if needs_practice:
        weak_rows = [row for row in topic_rows if row["topic"] in needs_practice]
        recommended_next_topic = min(weak_rows, key=lambda row: row["accuracy"])["topic"]
    elif unattempted_topics:
        recommended_next_topic = unattempted_topics[0]
    elif topic_rows:
        recommended_next_topic = topic_rows[0]["topic"]
    else:
        recommended_next_topic = TOPICS[0]

    return {
        "total_attempts": total_attempts,
        "total_correct": total_correct,
        "overall_accuracy": overall_accuracy,
        "topics": topic_rows,
        "strong_areas": strong_areas,
        "needs_practice": needs_practice,
        "unattempted_topics": unattempted_topics,
        "recommended_next_topic": recommended_next_topic,
    }
