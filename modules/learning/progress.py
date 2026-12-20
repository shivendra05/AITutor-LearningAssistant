"""Progress tracking dashboard, quiz history trend, and study recommendations UI."""

import pandas as pd
import streamlit as st

from config.settings import TOPICS
from core.recommendation_engine import generate_learning_recommendation
from modules.performance import summarize_topic_performance
from services.gemini_service import GeminiServiceError
from utils.progress_tracker import build_fallback_recommendation
from utils.session_state import reset_progress_state


def _to_int(value: object, default: int = 0) -> int:
    if not isinstance(value, (str, int, float)):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _to_float(value: object, default: float = 0.0) -> float:
    if not isinstance(value, (str, int, float)):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _render_quiz_history_section() -> None:
    """Render completed quiz history table and score-trend chart over time."""
    quiz_history = st.session_state.get("quiz_history", [])
    if not quiz_history:
        return

    st.subheader("📈 Quiz History & Improvement Over Time")

    if len(quiz_history) >= 2:
        chart_df = pd.DataFrame(
            [
                {
                    "Attempt": entry.get("date", entry.get("timestamp", f"Quiz {idx + 1}")),
                    "Score (%)": entry["percentage"],
                    "Topic": entry["topic"],
                }
                for idx, entry in enumerate(quiz_history)
            ]
        )
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": chart_df},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value", "min": 0, "max": 100},
                "series": [
                    {
                        "type": "line",
                        "name": "Score (%)",
                        "encode": {
                            "x": "Attempt",
                            "y": "Score (%)",
                            "tooltip": ["Topic", "Score (%)"],
                        },
                    }
                ],
            },
            alt="Quiz percentage score trend across completed attempts",
        )

    history_rows = [
        {
            "Date": entry.get("timestamp", ""),
            "Topic": entry.get("topic", ""),
            "Difficulty": entry.get("difficulty", ""),
            "Score": f"{entry.get('score', 0)}/{entry.get('total', 5)}",
            "Accuracy": f"{entry.get('percentage', 0):.0f}%",
            "Result": "Passed" if entry.get("passed") else "Not Passed",
        }
        for entry in reversed(quiz_history)
    ]
    st.dataframe(
        history_rows,
        hide_index=True,
        alt="Completed quiz history with timestamps, topics, and scores",
    )


def _render_topic_charts(topic_rows: list[dict[str, object]]) -> None:
    """Render actual practice and quiz activity, plus accuracy for attempted topics."""
    rows_by_topic = {str(row["topic"]): row for row in topic_rows}
    topic_names = list(TOPICS) + [
        topic for topic in rows_by_topic if topic not in TOPICS
    ]
    attempts_df = pd.DataFrame(
        [
            {
                "Topic": topic,
                "Practice questions": _to_int(
                    rows_by_topic.get(topic, {}).get("practice_attempts", 0)
                ),
                "Quiz questions": _to_int(
                    rows_by_topic.get(topic, {}).get("quiz_attempts", 0)
                ),
            }
            for topic in topic_names
        ]
    )

    st.subheader("Learning Graphs")
    attempts_total = sum(
        _to_int(row["Practice questions"]) + _to_int(row["Quiz questions"])
        for row in attempts_df.to_dict("records")
    )
    attempts_alt = (
        "No Practice or Quiz questions have been attempted yet."
        if attempts_total == 0
        else "Practice and Quiz question attempts by topic."
    )
    activity_col, accuracy_col = st.columns(2)
    with activity_col:
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "legend": {"data": ["Practice questions", "Quiz questions"]},
                "dataset": {"source": attempts_df},
                "xAxis": {"type": "value", "minInterval": 1},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "name": "Practice questions",
                        "stack": "attempts",
                        "encode": {"x": "Practice questions", "y": "Topic"},
                    },
                    {
                        "type": "bar",
                        "name": "Quiz questions",
                        "stack": "attempts",
                        "encode": {"x": "Quiz questions", "y": "Topic"},
                    },
                ],
            },
            alt=attempts_alt,
        )

    accuracy_rows = sorted(
        topic_rows,
        key=lambda row: _to_float(row["accuracy"]),
    )
    if accuracy_rows:
        accuracy_df = pd.DataFrame(
            [
                {"Topic": row["topic"], "Accuracy (%)": _to_float(row["accuracy"])}
                for row in accuracy_rows
            ]
        )
        accuracy_alt = (
            "Topic accuracy, ordered from "
            f"{accuracy_rows[0]['topic']} at {accuracy_rows[0]['accuracy']:.0f}% "
            f"to {accuracy_rows[-1]['topic']} at {accuracy_rows[-1]['accuracy']:.0f}%."
        )
        with accuracy_col:
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis"},
                    "dataset": {"source": accuracy_df},
                    "xAxis": {"type": "value", "min": 0, "max": 100},
                    "yAxis": {"type": "category"},
                    "series": [
                        {
                            "type": "bar",
                            "name": "Accuracy (%)",
                            "encode": {
                                "x": "Accuracy (%)",
                                "y": "Topic",
                            },
                        }
                    ],
                },
                alt=accuracy_alt,
            )
    else:
        with accuracy_col:
            st.caption("Topic accuracy appears after your first Practice or Quiz answer.")


def render_progress_dashboard(
    student_name: str,
    level: str,
    language: str = "English",
) -> None:
    """Render performance summary, strengths/weaknesses, history, and recommendations."""
    st.subheader("Learning Progress & Recommendations")

    summary = summarize_topic_performance(
        st.session_state.get("topic_performance", {})
    )
    _render_topic_charts(summary["topics"])

    if summary["total_attempts"] == 0 and not st.session_state.get("quiz_history"):
        st.info(
            "No Practice or Quiz questions attempted in this session yet. "
            "Try Practice Mode or Quiz Mode to track your strengths and weaknesses."
        )
        starter = build_fallback_recommendation(student_name, summary, language)
        with st.container(border=True):
            st.markdown(
                f"**Recommended starting topic:** {starter['recommended_next_lesson']}"
            )
            st.write(starter["reason"])
            st.caption(f"Study tip: {starter['study_tip']}")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "Questions Attempted",
            summary["total_attempts"],
            border=True,
            height="stretch",
        )
    with col2:
        st.metric(
            "Correct Answers",
            summary["total_correct"],
            border=True,
            height="stretch",
        )
    with col3:
        st.metric(
            "Overall Accuracy",
            f"{summary['overall_accuracy']:.0f}%",
            border=True,
            height="stretch",
        )

    st.space("small")

    strong_col, weak_col = st.columns(2)
    with strong_col:
        with st.container(border=True, height="stretch"):
            st.markdown("### 💪 Strong Areas")
            if summary["strong_areas"]:
                for topic_name in summary["strong_areas"]:
                    st.markdown(f"- **{topic_name}** (Strong)")
            else:
                st.write(
                    "Score 70% or higher in a topic to mark it as a strong area."
                )

    with weak_col:
        with st.container(border=True, height="stretch"):
            st.markdown("### 📌 Needs Practice")
            if summary["needs_practice"]:
                for topic_name in summary["needs_practice"]:
                    st.markdown(f"- **{topic_name}** (Needs Practice)")
            else:
                st.write("Great job! No weak topics identified so far.")

    if summary["unattempted_topics"]:
        st.caption(
            "Topics not yet attempted: " + ", ".join(summary["unattempted_topics"])
        )

    if summary["topics"]:
        st.subheader("Topic Breakdown")
        table_rows = [
            {
                "Topic": row["topic"],
                "Practice": f"{row['practice_correct']}/{row['practice_attempts']}",
                "Quiz": f"{row['quiz_correct']}/{row['quiz_attempts']}",
                "Total": f"{row['correct']}/{row['attempts']}",
                "Accuracy": f"{row['accuracy']:.0f}%",
                "Status": row["status"],
            }
            for row in summary["topics"]
        ]
        st.dataframe(
            table_rows,
            hide_index=True,
            alt="Topic-by-topic accuracy and status across Practice and Quiz modes",
        )

    _render_quiz_history_section()

    st.divider()
    st.subheader("🎯 Personalized Learning Recommendation")

    recommendation = st.session_state.get(
        "learning_recommendation"
    ) or build_fallback_recommendation(student_name, summary, language)

    with st.container(border=True):
        st.write(recommendation["performance_summary"])
        st.info(
            recommendation["reason"],
            title=f"Recommended next lesson: {recommendation['recommended_next_lesson']}",
            icon=":material/school:",
        )
        st.caption(f"Study tip: {recommendation['study_tip']}")

    with st.container(horizontal=True):
        if st.button(
            "Generate AI Recommendation",
            type="primary",
            icon=":material/auto_awesome:",
            key="generate_recommendation_btn",
        ):
            with st.spinner("Analyzing your progress..."):
                try:
                    st.session_state.learning_recommendation = generate_learning_recommendation(
                        student_name=student_name,
                        level=level,
                        summary=summary,
                        language=language,
                    )
                    st.rerun()
                except (GeminiServiceError, ValueError, OSError) as exc:
                    st.error(f"Could not generate an AI recommendation: {exc}")
                    st.session_state.learning_recommendation = (
                        build_fallback_recommendation(
                            student_name,
                            summary,
                            language,
                        )
                    )

        if st.button(
            "Reset Progress",
            icon=":material/restart_alt:",
            key="reset_progress_btn",
        ):
            reset_progress_state()
            st.rerun()
