"""Automated unit and Streamlit AppTest suite for LearnMate AI."""

import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from core.prompts import (
    build_practice_question_prompt,
    build_quiz_prompt,
    build_recommendation_prompt,
    build_tutor_prompt,
)
from core.question_validator import (
    QuestionVerificationError,
    parse_json_response,
    shuffle_question_options,
    validate_question,
    validate_quiz_questions,
    validate_recommendation,
    verify_algebra_answer,
)
from core.recommendation_engine import generate_learning_recommendation
from modules.performance import summarize_topic_performance
from modules.learning.tutor import format_tutor_response
from services import gemini_service
from services.question_generator import (
    generate_practice_question,
    generate_quiz_questions,
)
from utils.progress_tracker import (
    build_fallback_recommendation,
    load_performance_history,
    load_quiz_history,
    save_quiz_history,
    save_performance_history,
)
from utils.question_memory import (
    is_duplicate_question,
    load_question_history,
    save_question_history,
)
from utils.scoring import calculate_quiz_summary, evaluate_mcq_answer

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


SAMPLE_QUESTION = {
    "question": "In algebra, what is a variable?",
    "options": [
        "A letter representing an unknown or changing value",
        "A fixed number that never changes",
        "An equals sign between two numbers",
        "A division symbol",
    ],
    "answer_index": 0,
    "hint": "Think about what changes or is unknown in a math problem.",
    "explanation": "A variable is a symbol or letter that stands for an unknown or changing value.",
}

SAMPLE_QUESTION_ALT = {
    "question": "Why do we use letters like x and y in mathematics?",
    "options": [
        "To represent unknown or changing values",
        "To replace addition signs",
        "To make numbers smaller",
        "To mark page numbers",
    ],
    "answer_index": 0,
    "hint": "Letters stand in for numbers we do not know yet.",
    "explanation": "Letters such as x and y stand for unknown or changing values.",
}

SAMPLE_QUESTION_THIRD = {
    "question": "Which letter can represent an unknown number in a formula?",
    "options": [
        "A letter such as y",
        "An addition symbol",
        "A fixed unit",
        "A comparison word",
    ],
    "answer_index": 0,
    "hint": "Look for a symbol that can stand in for a number.",
    "explanation": "A letter can represent an unknown number.",
}

SAMPLE_SOLVING_QUESTION = {
    "question": "Solve 2*x + 5 = 15. What is x?",
    "options": ["3", "4", "5", "10"],
    "answer_index": 2,
    "hint": "Subtract 5 from both sides, then divide by 2.",
    "explanation": "Subtracting 5 gives 2*x = 10; dividing by 2 gives x = 5.",
    "verification": {"equation": "2*x + 5 = 15", "variable": "x"},
}

SAMPLE_RECOMMENDATION = {
    "performance_summary": "Aarav answered 4 out of 5 questions accurately today.",
    "recommended_next_lesson": "Linear Equations",
    "reason": "You scored lower on Linear Equations, so reviewing its structure next will help most.",
    "study_tip": "Identify the variable and its power before solving any equation.",
}


def make_sample_quiz(count: int = 5, prefix: str = "Sample Variables") -> dict:
    """Create a valid quiz payload with `count` distinct questions."""
    stems = [
        "What does a variable represent in algebra",
        "Why do mathematicians use letters like x and y",
        "Which statement correctly describes an unknown value",
        "How can the value of a variable change across problems",
        "Which symbol acts as a placeholder for a changing number",
    ]
    questions = []
    for i in range(count):
        stem = stems[i % len(stems)]
        questions.append(
            {
                "question": f"{prefix}: {stem} ({i + 1})?",
                "options": [
                    f"Correct choice {i + 1}",
                    f"Distractor one {i + 1}",
                    f"Distractor two {i + 1}",
                    f"Distractor three {i + 1}",
                ],
                "answer_index": 0,
                "explanation": f"Explanation for question {i + 1}.",
            }
        )
    return {"questions": questions}


class TestCoreLogic(unittest.TestCase):
    """Unit tests for prompts, validation, shuffling, dedup, scoring, and progress."""

    def test_parse_json_response_strips_code_fences(self) -> None:
        raw = f"```json\n{json.dumps(SAMPLE_QUESTION)}\n```"
        parsed = parse_json_response(raw)
        self.assertEqual(parsed["question"], SAMPLE_QUESTION["question"])

    def test_validate_question_rejects_bool_answer_index(self) -> None:
        bad = dict(SAMPLE_QUESTION, answer_index=True)
        with self.assertRaises(ValueError):
            validate_question(bad)

    def test_validate_question_rejects_wrong_option_count(self) -> None:
        bad = dict(SAMPLE_QUESTION, options=["A", "B", "C"])
        with self.assertRaises(ValueError):
            validate_question(bad)

    def test_shuffle_question_options_preserves_correct_answer(self) -> None:
        expected_correct = SAMPLE_QUESTION["options"][SAMPLE_QUESTION["answer_index"]]
        for seed in range(15):
            shuffled = shuffle_question_options(SAMPLE_QUESTION, rng=random.Random(seed))
            self.assertEqual(
                shuffled["options"][shuffled["answer_index"]],
                expected_correct,
            )
            self.assertCountEqual(shuffled["options"], SAMPLE_QUESTION["options"])

    def test_algebra_answer_is_verified_by_substitution(self) -> None:
        verify_algebra_answer(SAMPLE_SOLVING_QUESTION, required=True)

        incorrect = dict(SAMPLE_SOLVING_QUESTION, answer_index=1)
        with self.assertRaises(QuestionVerificationError):
            verify_algebra_answer(incorrect, required=True)

        missing = dict(SAMPLE_SOLVING_QUESTION)
        del missing["verification"]
        with self.assertRaises(QuestionVerificationError):
            verify_algebra_answer(missing, required=True)

    def test_equation_verification_accepts_common_algebra_notation(self) -> None:
        for equation in (
            "5x + 2 = 17",
            "3(x + 1) = 12",
            "2×(x − 1) = 4",
            "2·x + 1 = 7",
            "5X + 2 = 17",
        ):
            question = dict(
                SAMPLE_SOLVING_QUESTION,
                options=["3", "4", "5", "2"],
                answer_index=0,
                verification={"equation": equation, "variable": "x"},
            )
            with self.subTest(equation=equation):
                verify_algebra_answer(question, required=True)

        serialized = dict(
            SAMPLE_SOLVING_QUESTION,
            verification=json.dumps(SAMPLE_SOLVING_QUESTION["verification"]),
        )
        verify_algebra_answer(serialized, required=True)

    def test_invalid_generated_algebra_answer_is_retried(self) -> None:
        invalid = dict(SAMPLE_SOLVING_QUESTION, answer_index=0)
        with patch(
            "services.gemini_service.generate_content",
            side_effect=[
                json.dumps(invalid),
                json.dumps(SAMPLE_SOLVING_QUESTION),
            ],
        ) as mock_gen:
            question = generate_practice_question(
                "Solving Equations",
                "Easy",
                "Beginner",
                max_retries=1,
            )

        self.assertEqual(mock_gen.call_count, 2)
        self.assertEqual(
            question["options"][question["answer_index"]],
            SAMPLE_SOLVING_QUESTION["options"][SAMPLE_SOLVING_QUESTION["answer_index"]],
        )

    def test_practice_retries_invalid_equation_metadata_with_feedback(self) -> None:
        invalid = dict(SAMPLE_SOLVING_QUESTION, verification="not JSON")
        with patch(
            "services.gemini_service.generate_content",
            side_effect=[
                json.dumps(invalid),
                json.dumps(SAMPLE_SOLVING_QUESTION),
            ],
        ) as mock_gen:
            question = generate_practice_question(
                "Solving Equations",
                "Easy",
                "Beginner",
                max_retries=1,
            )

        self.assertEqual(mock_gen.call_count, 2)
        retry_prompt = mock_gen.call_args_list[1].args[0]
        self.assertIn("previous response was rejected", retry_prompt.lower())
        self.assertIn("Invalid equation verification data", retry_prompt)
        self.assertEqual(question["question"], SAMPLE_SOLVING_QUESTION["question"])

    def test_practice_accepts_equations_above_previous_ast_limit(self) -> None:
        equation = "x" + " + 1" * 22 + " = 22"
        complex_question = dict(
            SAMPLE_SOLVING_QUESTION,
            question="Solve the long equation.",
            options=["0", "1", "2", "3"],
            answer_index=0,
            verification={"equation": equation, "variable": "x"},
        )
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(complex_question),
        ) as mock_gen:
            question = generate_practice_question(
                "Solving Equations",
                "Easy",
                "Beginner",
                max_retries=1,
            )

        mock_gen.assert_called_once()
        self.assertEqual(question["question"], "Solve the long equation.")
        self.assertEqual(question["options"][question["answer_index"]], "0")

    def test_conceptual_topics_ignore_irrelevant_verification_metadata(self) -> None:
        question_with_irrelevant_metadata = dict(
            SAMPLE_QUESTION,
            verification="not JSON",
        )
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(question_with_irrelevant_metadata),
        ):
            practice_question = generate_practice_question(
                "Variables",
                "Easy",
                "Beginner",
                max_retries=0,
            )

        self.assertNotIn("verification", practice_question)

        quiz_with_irrelevant_metadata = make_sample_quiz(5)
        quiz_with_irrelevant_metadata["questions"][0]["verification"] = "not JSON"
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(quiz_with_irrelevant_metadata),
        ):
            quiz_questions = generate_quiz_questions(
                "Variables",
                "Easy",
                "Beginner",
                max_retries=0,
            )

        self.assertEqual(len(quiz_questions), 5)
        self.assertTrue(
            all("verification" not in generated for generated in quiz_questions)
        )

    def test_duplicate_detection_and_regeneration(self) -> None:
        existing = ["In algebra, what is a variable?"]
        self.assertTrue(
            is_duplicate_question("in algebra what is a variable", existing)
        )
        self.assertTrue(
            is_duplicate_question("In algebra, what is a variable?!", existing)
        )
        self.assertFalse(
            is_duplicate_question(SAMPLE_QUESTION_ALT["question"], existing)
        )

        # First Gemini call returns a duplicate; second returns a new question.
        with patch(
            "services.gemini_service.generate_content",
            side_effect=[
                json.dumps(SAMPLE_QUESTION),
                json.dumps(SAMPLE_QUESTION_ALT),
            ],
        ) as mock_gen:
            q = generate_practice_question(
                "Variables",
                "Easy",
                "Beginner",
                recent_questions=existing,
                max_retries=2,
            )
        self.assertEqual(mock_gen.call_count, 2)
        self.assertEqual(q["question"], SAMPLE_QUESTION_ALT["question"])
        self.assertEqual(
            q["options"][q["answer_index"]],
            SAMPLE_QUESTION_ALT["options"][0],
        )

    def test_quiz_generation_retries_when_internal_duplicate_detected(self) -> None:
        dup_quiz = make_sample_quiz(5)
        dup_quiz["questions"][1]["question"] = dup_quiz["questions"][0]["question"]
        clean_quiz = make_sample_quiz(5, prefix="Distinct Algebra")

        with patch(
            "services.gemini_service.generate_content",
            side_effect=[json.dumps(dup_quiz), json.dumps(clean_quiz)],
        ) as mock_gen:
            qs = generate_quiz_questions("Variables", "Easy", "Beginner", max_retries=1)

        self.assertEqual(mock_gen.call_count, 2)
        self.assertEqual(len(qs), 5)
        for i, q in enumerate(qs):
            self.assertEqual(q["options"][q["answer_index"]], f"Correct choice {i + 1}")

    def test_quiz_retries_unsupported_arithmetic_with_simple_prompt(self) -> None:
        invalid_quiz = {"questions": []}
        valid_quiz = {"questions": []}
        for index in range(5):
            equation = f"x + {index} = {index + 5}"
            question = dict(
                SAMPLE_SOLVING_QUESTION,
                question=f"Solve {equation}.",
                verification={"equation": equation, "variable": "x"},
            )
            invalid_quiz["questions"].append(dict(question))
            valid_quiz["questions"].append(dict(question))
        invalid_quiz["questions"][0].update(
            question="Solve sqrt(x) = 3.",
            verification={"equation": "sqrt(x) = 3", "variable": "x"},
        )

        with patch(
            "services.gemini_service.generate_content",
            side_effect=[json.dumps(invalid_quiz), json.dumps(valid_quiz)],
        ) as mock_gen:
            questions = generate_quiz_questions(
                "Solving Equations",
                "Easy",
                "Beginner",
                max_retries=1,
            )

        self.assertEqual(mock_gen.call_count, 2)
        retry_prompt = mock_gen.call_args_list[1].args[0]
        self.assertIn("previous response was rejected", retry_prompt.lower())
        self.assertIn("Equation contains unsupported arithmetic", retry_prompt)
        self.assertIn("Do not use functions, roots", retry_prompt)
        self.assertEqual(len(questions), 5)

    def test_validate_quiz_questions_requires_expected_length(self) -> None:
        valid = validate_quiz_questions(make_sample_quiz(5), expected_length=5)
        self.assertEqual(len(valid), 5)

        with self.assertRaises(ValueError):
            validate_quiz_questions(make_sample_quiz(4), expected_length=5)

    def test_validate_recommendation(self) -> None:
        valid = validate_recommendation(SAMPLE_RECOMMENDATION)
        self.assertEqual(valid["recommended_next_lesson"], "Linear Equations")

        bad = dict(SAMPLE_RECOMMENDATION, study_tip="   ")
        with self.assertRaises(ValueError):
            validate_recommendation(bad)

    def test_persistent_history_json_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            q_file = Path(tmp) / "question_history.json"
            p_file = Path(tmp) / "performance_history.json"
            quiz_file = Path(tmp) / "quiz_history.json"

            save_question_history({"Variables": ["What is x?"]}, history_file=q_file)
            loaded_q = load_question_history(history_file=q_file)
            self.assertEqual(loaded_q, {"Variables": ["What is x?"]})

            save_performance_history(
                topic_performance={"Variables": {"practice_attempts": 1, "practice_correct": 1}},
                quiz_history=[{"topic": "Variables", "score": 5, "total": 5, "percentage": 100.0}],
                history_file=p_file,
            )
            quiz_entry = {"date": "2026-12-11", "topic": "Variables", "score": 5}
            save_quiz_history([quiz_entry], history_file=quiz_file)
            loaded_p = load_performance_history(
                history_file=p_file,
                quiz_history_file=quiz_file,
            )
            self.assertEqual(loaded_p["topic_performance"]["Variables"]["practice_correct"], 1)
            self.assertEqual(len(loaded_p["quiz_history"]), 1)
            self.assertEqual(loaded_p["quiz_history"][0], quiz_entry)

    def test_saved_history_errors_are_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "broken.json"
            broken.write_text("{", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not valid JSON"):
                load_question_history(history_file=broken)

    def test_scoring_helpers(self) -> None:
        correct_eval = evaluate_mcq_answer(SAMPLE_QUESTION, 0)
        self.assertTrue(correct_eval["is_correct"])

        wrong_eval = evaluate_mcq_answer(SAMPLE_QUESTION, 2)
        self.assertFalse(wrong_eval["is_correct"])

        summary_pass = calculate_quiz_summary(correct=3, total=5, pass_percentage=60)
        self.assertTrue(summary_pass["passed"])
        self.assertEqual(summary_pass["percentage"], 60.0)
        self.assertEqual(summary_pass["incorrect"], 2)

        summary_fail = calculate_quiz_summary(correct=2, total=5, pass_percentage=60)
        self.assertFalse(summary_fail["passed"])

    def test_progress_summary_and_recommendations(self) -> None:
        performance = {
            "Variables": {
                "practice_attempts": 2,
                "practice_correct": 2,
                "quiz_attempts": 5,
                "quiz_correct": 4,
            },
            "Linear Equations": {
                "practice_attempts": 3,
                "practice_correct": 1,
                "quiz_attempts": 0,
                "quiz_correct": 0,
            },
        }
        summary = summarize_topic_performance(performance, strong_threshold=70.0)
        self.assertEqual(summary["total_attempts"], 10)
        self.assertEqual(summary["total_correct"], 7)
        self.assertEqual(summary["overall_accuracy"], 70.0)
        self.assertEqual(summary["strong_areas"], ["Variables"])
        self.assertEqual(summary["needs_practice"], ["Linear Equations"])
        self.assertEqual(summary["recommended_next_topic"], "Linear Equations")

        fallback = build_fallback_recommendation("Aarav", summary)
        self.assertEqual(fallback["recommended_next_lesson"], "Linear Equations")
        self.assertIn("7 out of 10", fallback["performance_summary"])

        rec_prompt = build_recommendation_prompt("Aarav", "Beginner", summary)
        self.assertIn("Linear Equations", rec_prompt)

        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(SAMPLE_RECOMMENDATION),
        ):
            ai_rec = generate_learning_recommendation("Aarav", "Beginner", summary)
        self.assertEqual(ai_rec["recommended_next_lesson"], "Linear Equations")

        with patch(
            "services.gemini_service.generate_content",
            side_effect=RuntimeError("API unavailable"),
        ), self.assertRaises(RuntimeError):
            generate_learning_recommendation("Aarav", "Beginner", summary)

    def test_prompt_builders(self) -> None:
        p_prompt = build_practice_question_prompt(
            "Variables",
            "Easy",
            "Beginner",
            recent_questions=["Old question?"],
        )
        self.assertIn("Variables", p_prompt)
        self.assertIn("Old question?", p_prompt)
        self.assertIn("hint", p_prompt)

        q_prompt = build_quiz_prompt("Linear Equations", "Medium", "Intermediate")
        self.assertIn("Linear Equations", q_prompt)
        self.assertIn("Difficulty: Medium", q_prompt)
        self.assertIn("Create exactly 5", q_prompt)
        self.assertNotIn('"verification": {', q_prompt)

        equation_prompt = build_quiz_prompt(
            "Solving Equations",
            "Medium",
            "Intermediate",
        )
        self.assertIn('"verification": {', equation_prompt)

        easy_prompt = build_practice_question_prompt("Solving Equations", "Easy", "Beginner")
        hard_prompt = build_practice_question_prompt("Solving Equations", "Hard", "Advanced")
        self.assertIn("Difficulty: Easy", easy_prompt)
        self.assertIn("Difficulty: Hard", hard_prompt)

        t_prompt = build_tutor_prompt(
            "Aarav",
            "Beginner",
            "Variables",
            "Easy",
            "Learn",
            [{"role": "user", "content": "What is x?"}],
        )
        self.assertIn("Aarav", t_prompt)
        self.assertIn("Student: What is x?", t_prompt)
        self.assertIn("worked example", t_prompt.lower())
        self.assertIn("follow-up question", t_prompt.lower())
        self.assertIn("put every labeled step in its own markdown paragraph", t_prompt.lower())
        self.assertIn("instead of giving only the result", t_prompt)

        out_of_scope_prompt = build_tutor_prompt(
            "Aarav",
            "Beginner",
            "Variables",
            "Easy",
            "Learn",
            [
                {"role": "user", "content": "Can you explain photosynthesis?"},
                {"role": "user", "content": "Just give me the final answer for 2*x=8."},
            ],
        )
        self.assertIn("photosynthesis", out_of_scope_prompt)
        self.assertIn("gently guide", out_of_scope_prompt)
        self.assertIn("Just give me the final answer", out_of_scope_prompt)

        long_history = [
            {"role": "user", "content": f"message {index}"}
            for index in range(8)
        ]
        bounded_prompt = build_tutor_prompt(
            "Aarav", "Beginner", "Variables", "Easy", "Learn", long_history
        )
        self.assertNotIn("message 0", bounded_prompt)
        self.assertIn("message 7", bounded_prompt)

        with self.assertRaises(ValueError):
            build_practice_question_prompt("Calculus", "Easy", "Beginner")

    def test_tutor_step_headings_render_as_separate_paragraphs(self) -> None:
        response = (
            "**Step 1:** Add 33 to both sides. "
            "**Step 2:** Simplify the result."
        )

        formatted = format_tutor_response(response)

        self.assertEqual(
            formatted,
            "**Step 1:** Add 33 to both sides.\n\n"
            "**Step 2:** Simplify the result.",
        )

    def test_gemini_client_retries_transient_503(self) -> None:
        fake_response = type("Resp", (), {"text": "Recovered response"})()
        calls = {"count": 0}

        def fake_generate_content(**_kwargs):
            self.assertEqual(
                _kwargs,
                {"model": gemini_service.MODEL_NAME, "contents": "Hello"},
            )
            calls["count"] += 1
            if calls["count"] < 2:
                raise RuntimeError("503 UNAVAILABLE")
            return fake_response

        fake_client = MagicMock()
        fake_client.models.generate_content.side_effect = fake_generate_content

        with patch("services.gemini_service.get_gemini_client", return_value=fake_client), patch(
            "services.gemini_service.time.sleep"
        ) as mock_sleep:
            result = gemini_service.generate_content("Hello", api_key="test-key")

        self.assertEqual(result, "Recovered response")
        self.assertEqual(calls["count"], 2)
        mock_sleep.assert_called_once()

    def test_quiz_generator_requests_one_five_question_json_batch(self) -> None:
        batch = json.dumps(make_sample_quiz(5, prefix="Single batch"))
        with patch(
            "services.gemini_service.generate_content",
            return_value=batch,
        ) as mock_gen:
            questions = generate_quiz_questions(
                "Variables",
                "Hard",
                "Advanced",
            )

        self.assertEqual(mock_gen.call_count, 1)
        self.assertEqual(len(questions), 5)
        self.assertIn("Difficulty: Hard", mock_gen.call_args.args[0])


class TestStreamlitFlows(unittest.TestCase):
    """End-to-end AppTest checks using isolated temp JSON files."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.q_patch = patch(
            "config.settings.QUESTION_HISTORY_FILE",
            Path(self.temp_dir.name) / "question_history.json",
        )
        self.p_patch = patch(
            "config.settings.PERFORMANCE_HISTORY_FILE",
            Path(self.temp_dir.name) / "performance_history.json",
        )
        self.qh_patch = patch(
            "config.settings.QUIZ_HISTORY_FILE",
            Path(self.temp_dir.name) / "quiz_history.json",
        )
        self.q_patch.start()
        self.p_patch.start()
        self.qh_patch.start()

    def tearDown(self) -> None:
        self.qh_patch.stop()
        self.p_patch.stop()
        self.q_patch.stop()
        self.temp_dir.cleanup()

    def test_learn_mode_chat_flow(self) -> None:
        response = (
            "**Step 1:** Identify the unknown. "
            "**Step 2:** Use a letter to represent it."
        )
        with patch("services.gemini_service.generate_content", return_value=response):
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            self.assertFalse(at.exception)

            at.sidebar.text_input(key="student_name").set_value("Aarav").run()
            at.chat_input[0].set_value("What is a variable?").run()

            self.assertFalse(at.exception)
            messages = at.session_state["messages"]
            self.assertEqual(len(messages), 2)
            self.assertEqual(messages[0]["role"], "user")
            self.assertEqual(
                messages[1]["content"],
                "**Step 1:** Identify the unknown.\n\n"
                "**Step 2:** Use a letter to represent it.",
            )

    def test_practice_hint_accuracy_and_difficulty_progression(self) -> None:
        with patch(
            "services.gemini_service.generate_content",
            side_effect=[
                json.dumps(SAMPLE_QUESTION),
                json.dumps(SAMPLE_QUESTION_ALT),
                json.dumps(SAMPLE_QUESTION_THIRD),
            ],
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at.sidebar.text_input(key="student_name").set_value("Aarav").run()
            at.sidebar.radio(key="learning_mode").set_value("Practice").run()
            at.toggle(key="practice_auto_difficulty").set_value(True).run()
            self.assertFalse(at.exception)

            # The hint is shown before the first answer attempt.
            at.button(key="generate_practice_btn").click().run()
            self.assertFalse(at.exception)
            at.button(key="show_practice_hint_btn").click().run()
            self.assertTrue(at.session_state["practice_show_hint"])
            self.assertTrue(any("unknown" in info.value.lower() for info in at.info))

            q1 = at.session_state["practice_question"]
            at.form_submit_button[0].click().run()
            self.assertTrue(any("select an answer" in warning.value.lower() for warning in at.warning))
            self.assertEqual(at.session_state["practice_attempts"], 0)

            at.radio(key="practice_answer_radio_0").set_value(
                (q1["answer_index"] + 1) % len(q1["options"])
            )
            at.form_submit_button[0].click().run()
            self.assertFalse(at.exception)
            self.assertFalse(at.session_state["practice_feedback"]["answer_revealed"])
            self.assertTrue(any("try once more" in warning.value.lower() for warning in at.warning))
            self.assertEqual(at.session_state["practice_score"], 0)
            self.assertEqual(at.session_state["practice_attempts"], 1)

            at.radio(key="practice_answer_radio_1").set_value(q1["answer_index"])
            at.form_submit_button[0].click().run()
            self.assertFalse(at.exception)
            self.assertTrue(at.session_state["practice_feedback"]["answer_revealed"])
            self.assertEqual(at.session_state["practice_score"], 1)

            at.button(key="next_practice_btn").click().run()

            # Three consecutive correct answers step Easy -> Medium.
            at.button(key="generate_practice_btn").click().run()
            at.button(key="show_practice_hint_btn").click().run()
            q2 = at.session_state["practice_question"]
            at.radio(key="practice_answer_radio_0").set_value(q2["answer_index"])
            at.form_submit_button[0].click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["practice_difficulty"], "Easy")

            at.button(key="next_practice_btn").click().run()
            at.button(key="generate_practice_btn").click().run()
            at.button(key="show_practice_hint_btn").click().run()
            q3 = at.session_state["practice_question"]
            at.radio(key="practice_answer_radio_0").set_value(q3["answer_index"])
            at.form_submit_button[0].click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["practice_difficulty"], "Medium")
            self.assertIn("3-question streak", at.session_state["practice_difficulty_notice"])

        # Switch to Progress mode and verify persistence + reset
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(SAMPLE_RECOMMENDATION),
        ):
            at.sidebar.radio(key="learning_mode").set_value("Progress").run()
            self.assertFalse(at.exception)
            self.assertTrue(at.dataframe)

            at.button(key="generate_recommendation_btn").click().run()
            self.assertFalse(at.exception)
            self.assertEqual(
                at.session_state["learning_recommendation"]["recommended_next_lesson"],
                "Algebraic Expressions",
            )

            at.button(key="reset_progress_btn").click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["topic_performance"], {})

    def test_practice_requires_student_name_before_generation(self) -> None:
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(SAMPLE_QUESTION),
        ) as mock_generate:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at.sidebar.radio(key="learning_mode").set_value("Practice").run()

            self.assertFalse(at.exception)
            self.assertTrue(
                any(
                    "enter your name" in warning.value.lower()
                    for warning in at.warning
                )
            )
            self.assertIsNone(at.session_state["practice_question"])
            mock_generate.assert_not_called()

            at.sidebar.text_input(key="student_name").set_value("Aarav").run()
            at.button(key="generate_practice_btn").click().run()

            self.assertFalse(at.exception)
            self.assertIsNotNone(at.session_state["practice_question"])
            mock_generate.assert_called_once()

    def test_practice_reveals_solution_after_second_wrong_attempt(self) -> None:
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(SAMPLE_QUESTION),
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at.sidebar.text_input(key="student_name").set_value("Aarav").run()
            at.sidebar.radio(key="learning_mode").set_value("Practice").run()
            at.button(key="generate_practice_btn").click().run()
            at.button(key="show_practice_hint_btn").click().run()

            question = at.session_state["practice_question"]
            wrong_index = (question["answer_index"] + 1) % len(question["options"])
            at.radio(key="practice_answer_radio_0").set_value(wrong_index)
            at.form_submit_button[0].click().run()
            self.assertFalse(at.session_state["practice_feedback"]["answer_revealed"])

            at.radio(key="practice_answer_radio_1").set_value(wrong_index)
            at.form_submit_button[0].click().run()
            self.assertTrue(at.session_state["practice_feedback"]["answer_revealed"])
            self.assertEqual(at.session_state["practice_attempts"], 2)
            self.assertEqual(at.session_state["practice_score"], 0)
            self.assertTrue(
                any(SAMPLE_QUESTION["explanation"] in info.value for info in at.info)
            )

    def test_quiz_mode_full_flow_logs_history_and_chart(self) -> None:
        quiz_one = json.dumps(make_sample_quiz(5, prefix="Variables Set A"))
        quiz_two = json.dumps(make_sample_quiz(5, prefix="Algebra Set B"))
        rec_json = json.dumps(SAMPLE_RECOMMENDATION)

        with patch(
            "services.gemini_service.generate_content",
            side_effect=[quiz_one, rec_json, quiz_two, rec_json],
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at.sidebar.text_input(key="student_name").set_value("Aarav").run()
            at.sidebar.radio(key="learning_mode").set_value("Quiz").run()

            # Complete two quizzes to also verify history trend chart (>= 2 quizzes)
            for expected_count in (1, 2):
                at.button(key="start_quiz_btn").click().run()
                self.assertFalse(at.exception)

                for q_idx in range(5):
                    q = at.session_state["quiz_questions"][q_idx]
                    chosen = q["options"][q["answer_index"]]
                    at.radio(key=f"quiz_radio_{q_idx}").set_value(chosen)
                    at.form_submit_button[0].click().run()
                    at.button(key="next_quiz_btn").click().run()

                self.assertTrue(at.session_state["quiz_complete"])
                self.assertEqual(len(at.session_state["quiz_history"]), expected_count)
                self.assertIn("date", at.session_state["quiz_history"][-1])
                self.assertEqual(
                    at.session_state["quiz_history"][-1]["date"],
                    load_quiz_history()[-1]["date"],
                )
                at.button(key="start_new_quiz_btn").click().run()

            at.sidebar.radio(key="learning_mode").set_value("Progress").run()
            self.assertFalse(at.exception)
            self.assertTrue(at.echarts_chart)
            self.assertEqual(len(at.dataframe), 2)

    def test_topic_change_resets_active_mode_but_preserves_progress(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        at.session_state["messages"] = [{"role": "user", "content": "hi"}]
        at.session_state["topic_performance"] = {
            "Variables": {
                "practice_attempts": 1,
                "practice_correct": 1,
                "quiz_attempts": 0,
                "quiz_correct": 0,
            }
        }
        at.sidebar.selectbox(key="selected_topic").select("Linear Equations").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["messages"], [])
        self.assertIn("Variables", at.session_state["topic_performance"])
        self.assertTrue(any("Linear Equations" in info.value for info in at.info))


if __name__ == "__main__":
    unittest.main()
