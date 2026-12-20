"""Automated unit and Streamlit AppTest suite for LearnMate AI."""

import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from core.prompts import (
    build_conversation_translation_prompt,
    build_practice_question_prompt,
    build_quiz_prompt,
    build_recommendation_prompt,
    build_topic_classification_prompt,
    build_tutor_prompt,
)
from core.language import build_language_instruction, get_topic_feedback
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
from modules.learning.visuals import build_topic_diagram
from services import gemini_service
from services.question_generator import (
    generate_practice_question,
    generate_quiz_questions,
)
from services.translation_service import translate_conversation_texts
from services.topic_classifier import should_suggest_topic, validate_topic_classification
from services.visual_service import (
    build_question_visuals,
    build_visual_svg,
    parse_tutor_response,
    validate_visual_spec,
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

    def test_conversation_translation_validates_complete_ordered_results(self) -> None:
        translated = json.dumps(
            {
                "translations": [
                    {"id": 1, "text": "चर अज्ञात मान है।"},
                    {"id": 0, "text": "x क्या है?"},
                ]
            },
            ensure_ascii=False,
        )
        prompt = build_conversation_translation_prompt(
            ["What is x?", "A variable is unknown."],
            "English",
            "Hindi",
        )
        self.assertIn("without summarizing", prompt)
        self.assertIn("What is x?", prompt)

        with patch(
            "services.translation_service.gemini_service.generate_content",
            return_value=translated,
        ):
            self.assertEqual(
                translate_conversation_texts(
                    ["What is x?", "A variable is unknown."],
                    "English",
                    "Hindi",
                ),
                ["x क्या है?", "चर अज्ञात मान है।"],
            )

        with patch(
            "services.translation_service.gemini_service.generate_content",
            return_value='{"translations":[{"id":0,"text":"x क्या है?"}]}',
        ), self.assertRaisesRegex(ValueError, "every message"):
            translate_conversation_texts(
                ["What is x?", "A variable is unknown."],
                "English",
                "Hindi",
            )

    def test_supported_languages_are_applied_to_all_ai_prompts(self) -> None:
        for language, expected_name in (
            ("English", "English"),
            ("Hindi", "Hindi"),
            ("Marathi", "Marathi"),
            ("Telugu", "Telugu"),
        ):
            instruction = build_language_instruction(language)
            self.assertIn(expected_name, instruction)
            self.assertIn("Keep the student's name exactly as provided", instruction)
            self.assertIn(
                instruction,
                build_practice_question_prompt(
                    "Variables",
                    "Easy",
                    "Beginner",
                    language=language,
                ),
            )
            self.assertIn(
                instruction,
                build_quiz_prompt(
                    "Variables",
                    "Easy",
                    "Beginner",
                    language=language,
                ),
            )
            self.assertIn(
                instruction,
                build_tutor_prompt(
                    "Aarav",
                    "Beginner",
                    "Variables",
                    "Easy",
                    "Learn",
                    [],
                    language=language,
                ),
            )
            self.assertIn(
                instruction,
                build_recommendation_prompt(
                    "Aarav",
                    "Beginner",
                    {"recommended_next_topic": "Variables"},
                    language=language,
                ),
            )
            fallback = build_fallback_recommendation(
                "Aarav",
                {
                    "total_attempts": 0,
                    "total_correct": 0,
                    "overall_accuracy": 0.0,
                    "recommended_next_topic": "Variables",
                    "needs_practice": [],
                    "unattempted_topics": [],
                },
                language,
            )
            self.assertTrue(fallback["performance_summary"])
            self.assertTrue(get_topic_feedback("Variables", language))
            if language != "English":
                self.assertNotIn("Welcome", fallback["performance_summary"])
                self.assertNotIn(
                    "A variable represents",
                    get_topic_feedback("Variables", language),
                )

        with self.assertRaises(ValueError):
            build_language_instruction("French")

    def test_topic_diagrams_are_available_for_every_algebra_topic(self) -> None:
        for topic in (
            "Variables",
            "Algebraic Expressions",
            "Linear Equations",
            "Solving Equations",
            "Algebra Word Problems",
        ):
            diagram = build_topic_diagram(topic)
            self.assertTrue(diagram.startswith("<svg "))
            self.assertIn("</svg>", diagram)

        with self.assertRaises(ValueError):
            build_topic_diagram("Geometry")

    def test_visual_specs_are_bounded_and_svg_text_is_escaped(self) -> None:
        with self.assertRaises(ValueError):
            validate_visual_spec(
                {
                    "title": "Too many",
                    "description": "Too many visual tiles",
                    "items": [{"kind": "unit", "label": "1", "count": 13}],
                }
            )

        svg = build_visual_svg(
            {
                "title": "Safe",
                "description": "Escaped labels",
                "formula": "<script>alert(1)</script>",
                "items": [{"kind": "concept", "label": "<img>", "count": 1}],
            }
        )
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)
        self.assertIn("&lt;img&gt;", svg)
        self.assertIn('height="200"', svg)
        self.assertIn('stroke-width="2"', svg)

    def test_question_visual_falls_back_when_it_reveals_the_answer(self) -> None:
        raw_question = dict(
            SAMPLE_QUESTION,
            visual_question={
                "title": "Answer",
                "description": "Correct choice 1",
                "formula": "",
                "items": [
                    {"kind": "concept", "label": "A letter representing an unknown or changing value", "count": 1}
                ],
            },
        )

        visuals = build_question_visuals(raw_question, SAMPLE_QUESTION)

        self.assertTrue(visuals["visual_fallback"])
        self.assertEqual(
            visuals["visual_question"]["description"],
            SAMPLE_QUESTION["question"],
        )
        self.assertEqual(len(visuals["visual_steps"]), 1)

    def test_tutor_plain_text_fallback_makes_one_visual_per_numbered_step(self) -> None:
        parsed = parse_tutor_response(
            "**Step 1:** Identify x. **Step 2:** Substitute x = 4.",
            "How do I solve this?",
        )

        self.assertEqual(len(parsed["visual_steps"]), 2)
        self.assertIn("Identify x.", parsed["visual_steps"][0]["description"])
        self.assertIn("Substitute x = 4.", parsed["visual_steps"][1]["description"])
        sentence_fallback = parse_tutor_response(
            "First identify x. Then substitute its value.",
            "How do I solve this?",
        )
        self.assertEqual(len(sentence_fallback["visual_steps"]), 2)

    def test_tutor_step_limit_is_reported_instead_of_truncating_visuals(self) -> None:
        explanation = " ".join(
            f"**Step {index}:** Do the next operation."
            for index in range(1, 10)
        )
        with self.assertRaisesRegex(ValueError, "at most 8 visual steps"):
            parse_tutor_response(explanation, "How do I solve this?")

    def test_topic_classifier_uses_intent_and_compatibility(self) -> None:
        solve_equation = validate_topic_classification(
            {
                "subject": "Mathematics",
                "primary_topic": "Solving Equations",
                "question_type": "solve_equation",
                "compatible_with_selected_topic": False,
                "confidence": 0.96,
                "reason": "The student wants to find x.",
            }
        )
        self.assertTrue(should_suggest_topic(solve_equation, "Variables"))

        related_variable_question = validate_topic_classification(
            {
                "subject": "Mathematics",
                "primary_topic": "Variables",
                "question_type": "identify",
                "compatible_with_selected_topic": True,
                "confidence": 0.92,
                "reason": "The question asks which symbol is the variable.",
            }
        )
        self.assertFalse(should_suggest_topic(related_variable_question, "Variables"))

        prompt = build_topic_classification_prompt(
            "In x - 3 = 12, what is x?",
            "Variables",
        )
        self.assertIn("not compatible with a Variables-only lesson", prompt)
        self.assertIn("main skill", prompt)

        with self.assertRaises(ValueError):
            validate_topic_classification(
                {
                    "subject": "Mathematics",
                    "primary_topic": "Variables",
                    "question_type": "identify",
                    "compatible_with_selected_topic": True,
                    "confidence": True,
                    "reason": "Invalid confidence type.",
                }
            )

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
        self.assertEqual(
            format_tutor_response("Answer 1: **Step 1:** Start with x + 7 = 15."),
            "**Step 1:** Start with x + 7 = 15.",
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

    def _set_profile(
        self,
        at: AppTest,
        student_name: str | None = None,
        language: str | None = None,
    ) -> AppTest:
        at.switch_page("app_pages/student_profile.py").run()
        if student_name is not None:
            at.text_input(key="student_name").set_value(student_name).run()
        if language is not None:
            at.switch_page("app_pages/ai_tutor.py").run()
            at.selectbox(key="selected_language").set_value(language).run()
        return at.switch_page("app_pages/ai_tutor.py").run()

    def _set_mode(self, at: AppTest, mode: str) -> AppTest:
        at.switch_page("app_pages/ai_tutor.py").run()
        return at.segmented_control(key="learning_mode").set_value(mode).run()

    def _open_progress(self, at: AppTest) -> AppTest:
        return at.switch_page("app_pages/progress.py").run()

    def test_missing_ai_credentials_message_is_provider_neutral(self) -> None:
        with patch("config.settings.get_gemini_api_key", return_value=None):
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()

        self.assertTrue(at.error)
        self.assertIn("AI service credentials are missing", at.error[0].value)
        self.assertNotIn("Gemini", at.error[0].value)

    def test_dashboard_copy_uses_selected_student_and_topic(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        self.assertFalse(at.exception)

        self.assertTrue(
            any(
                "LearnMate AI" in element.value
                and "Learn · Practice · Quiz" in element.value
                for element in at.sidebar.markdown
            )
        )
        self.assertFalse(
            any("Class 8" in element.value for element in at.sidebar.markdown)
        )
        self.assertEqual(at.session_state["selected_subject"], "Mathematics")
        self.assertEqual(
            at.sidebar.button(key="sidebar_subject_mathematics").label,
            "Mathematics",
        )
        self.assertTrue(at.sidebar.button(key="sidebar_subject_science").disabled)
        self.assertTrue(at.sidebar.button(key="sidebar_subject_chemistry").disabled)
        self.assertEqual(at.main.subheader[0].value, "Student Profile")
        self.assertFalse(any(item.key == "selected_language" for item in at.selectbox))
        self.assertTrue(any("Student Portal" in element.value for element in at.markdown))
        self.assertTrue(any("Welcome, Student!" in element.value for element in at.markdown))

        at.text_input(key="student_name").set_value("Aarav").run()
        self.assertTrue(any("Welcome, Aarav!" in element.value for element in at.markdown))

        at.switch_page("app_pages/ai_tutor.py").run()
        self.assertFalse(at.exception)
        self.assertTrue(
            any("AI Tutor · Class 8 Mathematics" in item.value for item in at.subheader)
        )
        self.assertFalse(any("Student Portal" in item.value for item in at.markdown))
        self.assertEqual(at.selectbox(key="selected_language").label, "Language")
        self.assertEqual(at.selectbox(key="selected_topic").label, "Topic")
        self.assertTrue(at.image)
        self.assertEqual(at.segmented_control(key="learning_mode").value, "Learn")
        self.assertEqual(
            at.bottom.caption[0].value,
            "LearnMate AI | Capstone Project",
        )
        self.assertTrue(at.bottom.chat_input)

        at.selectbox(key="selected_topic").set_value("Linear Equations").run()
        self.assertTrue(any("Linear Equations" in item.value for item in at.info))

    def test_language_change_translates_messages_without_clearing_learning_state(
        self,
    ) -> None:
        translation_response = json.dumps(
            {
                "translations": [
                    {"id": 0, "text": "x क्या है?"},
                    {"id": 1, "text": "चर अज्ञात या बदलते मान को दर्शाता है।"},
                ]
            },
            ensure_ascii=False,
        )
        with patch(
            "services.translation_service.gemini_service.generate_content",
            return_value=translation_response,
        ) as mock_translate:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at.session_state["messages"] = [
                {"role": "user", "id": "turn-one", "content": "What is x?"},
                {
                    "role": "assistant",
                    "id": "turn-one",
                    "content": "A variable represents an unknown or changing value.",
                    "answer": "A variable represents an unknown or changing value.",
                },
            ]
            at.session_state["practice_question"] = dict(SAMPLE_QUESTION)
            at.session_state["quiz_started"] = True
            at.session_state["quiz_questions"] = [dict(SAMPLE_QUESTION)]
            at.session_state["quick_checks"] = {
                "turn-one": {"question": dict(SAMPLE_QUESTION), "result": None}
            }
            at.session_state["visual_selection"] = {
                "id": "turn-one",
                "view": "answer",
            }
            at.session_state["learning_recommendation"] = {"reason": "kept"}
            at.run()

            at.switch_page("app_pages/ai_tutor.py").run()
            at.selectbox(key="selected_language").set_value("Hindi").run()

            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["selected_language"], "Hindi")
            self.assertEqual(at.session_state["conversation_language"], "Hindi")
            self.assertEqual(len(at.session_state["messages"]), 2)
            self.assertEqual(at.session_state["messages"][0]["content"], "x क्या है?")
            self.assertEqual(
                at.session_state["messages"][1]["content"],
                "चर अज्ञात या बदलते मान को दर्शाता है।",
            )
            self.assertEqual(
                at.session_state["messages"][1]["answer"],
                "चर अज्ञात या बदलते मान को दर्शाता है।",
            )
            self.assertEqual(
                at.session_state["messages"][0]["translations"]["English"],
                "What is x?",
            )
            self.assertIsNotNone(at.session_state["practice_question"])
            self.assertTrue(at.session_state["quiz_started"])
            self.assertEqual(len(at.session_state["quiz_questions"]), 1)
            self.assertEqual(
                at.session_state["quick_checks"],
                {"turn-one": {"question": dict(SAMPLE_QUESTION), "result": None}},
            )
            self.assertEqual(
                at.session_state["visual_selection"],
                {"id": "turn-one", "view": "answer"},
            )
            self.assertEqual(
                at.session_state["learning_recommendation"],
                {"reason": "kept"},
            )
            mock_translate.assert_called_once()

            at.selectbox(key="selected_language").set_value("English").run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["conversation_language"], "English")
            self.assertEqual(at.session_state["messages"][0]["content"], "What is x?")
            self.assertEqual(
                at.session_state["messages"][1]["content"],
                "A variable represents an unknown or changing value.",
            )
            mock_translate.assert_called_once()

            at.button(key="clear_conversation_btn").click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["messages"], [])
            self.assertIsNone(at.session_state["practice_question"])
            self.assertFalse(at.session_state["quiz_started"])

    def test_failed_language_translation_keeps_history_and_reports_error(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        original_messages = [
            {"role": "user", "id": "turn-one", "content": "What is x?"}
        ]
        at.session_state["messages"] = original_messages
        at.session_state["practice_question"] = dict(SAMPLE_QUESTION)
        at.run()

        with patch(
            "services.translation_service.gemini_service.generate_content",
            side_effect=ValueError("translation unavailable"),
        ):
            at.switch_page("app_pages/ai_tutor.py").run()
            at.selectbox(key="selected_language").set_value("Hindi").run()

        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["selected_language"], "English")
        self.assertEqual(at.session_state["conversation_language"], "English")
        self.assertEqual(at.session_state["messages"], original_messages)
        self.assertEqual(at.session_state["practice_question"], SAMPLE_QUESTION)
        self.assertTrue(any("conversation was kept" in item.value for item in at.error))

    def test_sports_and_certificate_pages_accept_new_records(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()

        at.switch_page("app_pages/sports.py").run()
        self.assertTrue(any(item.value == "Sports" for item in at.subheader))
        self.assertFalse(any("Student Portal" in item.value for item in at.markdown))
        at.button(key="add_sport_btn").click().run()
        at.text_input(key="sport_name_input").set_value("Football")
        at.text_input(key="sport_achievement_input").set_value("School team")
        at.number_input(key="sport_year_input").set_value(2025)
        at.form_submit_button[0].click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["sports_records"][0]["name"], "Football")
        self.assertEqual(at.session_state["sports_records"][0]["year"], 2025)

        at.switch_page("app_pages/certificates.py").run()
        self.assertTrue(any(item.value == "Certificates" for item in at.subheader))
        self.assertFalse(any("Student Portal" in item.value for item in at.markdown))
        at.button(key="add_certificate_btn").click().run()
        at.text_input(key="certificate_name_input").set_value("Math Olympiad")
        at.text_input(key="certificate_issuer_input").set_value("School")
        at.number_input(key="certificate_year_input").set_value(2025)
        at.form_submit_button[0].click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["certificates"][0]["name"], "Math Olympiad")

    def test_profile_keeps_student_name_and_learning_language(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        at.text_input(key="student_name").set_value("Jishnu").run()
        self.assertFalse(any(item.key == "selected_language" for item in at.selectbox))
        self.assertTrue(any("Welcome, Jishnu!" in item.value for item in at.markdown))

        at.switch_page("app_pages/ai_tutor.py").run()
        at.selectbox(key="selected_language").set_value("Hindi").run()

        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["student_name"], "Jishnu")
        self.assertEqual(at.session_state["selected_language"], "Hindi")

        at = self._open_progress(at)
        self.assertFalse(at.exception)
        self.assertTrue(
            any(
                item.value == "Learning Progress & Recommendations"
                for item in at.subheader
            )
        )
        self.assertFalse(any("Student Portal" in item.value for item in at.markdown))
        self.assertGreaterEqual(len(at.echarts_chart), 1)

    def test_profile_has_parent_siblings_and_address_fields(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        at.text_input(key="parent_details").set_value("Parent: Anita").run()
        at.text_input(key="siblings_details").set_value("Sibling: Rohan").run()
        at.text_input(key="student_address").set_value("Pune").run()

        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["parent_details"], "Parent: Anita")
        self.assertEqual(at.session_state["siblings_details"], "Sibling: Rohan")
        self.assertEqual(at.session_state["student_address"], "Pune")
        at.switch_page("app_pages/ai_tutor.py").run()
        at.switch_page("app_pages/student_profile.py").run()
        self.assertEqual(at.text_input(key="parent_details").value, "Parent: Anita")
        self.assertEqual(at.text_input(key="siblings_details").value, "Sibling: Rohan")
        self.assertEqual(at.text_input(key="student_address").value, "Pune")

    def test_learn_mode_chat_flow(self) -> None:
        response = (
            "**Step 1:** Identify the unknown. "
            "**Step 2:** Use a letter to represent it."
        )
        with patch(
            "services.gemini_service.generate_content",
            return_value=response,
        ) as mock_generate, patch(
            "services.topic_classifier.classify_student_question",
            return_value={
                "subject": "Mathematics",
                "primary_topic": "Variables",
                "question_type": "definition",
                "compatible_with_selected_topic": True,
                "confidence": 0.95,
                "reason": "This asks about the meaning of a variable.",
            },
        ) as mock_classifier:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            self.assertFalse(at.exception)

            at = self._set_profile(at, student_name="Aarav", language="Hindi")
            at.chat_input[0].set_value("What is a variable?").run()

            self.assertFalse(at.exception)
            self.assertIn("Hindi (हिन्दी)", mock_generate.call_args.args[0])
            mock_classifier.assert_called_once()
            messages = at.session_state["messages"]
            self.assertEqual(len(messages), 2)
            self.assertEqual(messages[0]["role"], "user")
            headings = [element.value for element in at.markdown]
            self.assertTrue(any("प्रश्न 1" in value for value in headings))
            self.assertTrue(any("उत्तर 1" in value for value in headings))
            self.assertFalse(any("प्रश्न:" in value for value in headings))
            self.assertFalse(any("उत्तर:" in value for value in headings))
            self.assertEqual(
                messages[1]["content"],
                "**Step 1:** Identify the unknown.\n\n"
                "**Step 2:** Use a letter to represent it.",
            )
            self.assertEqual(
                len(at.session_state["active_visual_context"]["steps"]),
                2,
            )
            step_buttons = [
                button
                for button in at.button
                if button.label in {"Show visual ↓", "दृश्य देखें ↓"}
            ]
            self.assertEqual(len(step_buttons), 2)
            step_buttons[1].click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["visual_selection"]["step_index"], 1)
            self.assertTrue(any("2 / 2" in item.value for item in at.caption))

    def test_topic_suggestion_acceptance_preserves_conversation(self) -> None:
        with patch(
            "services.topic_classifier.classify_student_question",
            return_value={
                "subject": "Mathematics",
                "primary_topic": "Solving Equations",
                "question_type": "solve_equation",
                "compatible_with_selected_topic": False,
                "confidence": 0.97,
                "reason": "This question asks you to find the value of x.",
            },
        ) as mock_classifier, patch(
            "services.gemini_service.generate_content",
            return_value=(
                "Add 3 to both sides.\n\n"
                "**Step 1:** Add 3 to both sides.\n\n"
                "**Step 2:** x = 15."
            ),
        ) as mock_tutor:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at = self._set_profile(at, student_name="Aarav")
            at.session_state["messages"] = [
                {
                    "role": "user",
                    "id": "previous-turn",
                    "topic": "Variables",
                    "content": "What is a variable?",
                },
                {
                    "role": "assistant",
                    "id": "previous-turn",
                    "topic": "Variables",
                    "content": "A variable represents an unknown value.",
                },
            ]
            at.chat_input[0].set_value("x - 3 = 12").run()

            self.assertFalse(at.exception)
            self.assertEqual(len(at.session_state["messages"]), 2)
            self.assertEqual(
                at.session_state["topic_detection_pending"]["suggested_topic"],
                "Solving Equations",
            )
            mock_tutor.assert_not_called()
            switch_button = next(
                button
                for button in at.button
                if button.label == "Switch to Solving Equations"
            )
            switch_button.click().run()

            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["selected_topic"], "Solving Equations")
            self.assertEqual(at.session_state["previous_topic"], "Solving Equations")
            self.assertEqual(len(at.session_state["messages"]), 4)
            self.assertEqual(at.session_state["messages"][0]["content"], "What is a variable?")
            self.assertEqual(at.session_state["messages"][2]["topic"], "Solving Equations")
            self.assertIn("Topic: Solving Equations", mock_tutor.call_args.args[0])
            self.assertIn("[topic: Variables]", mock_tutor.call_args.args[0])
            mock_classifier.assert_called_once()

    def test_topic_suggestion_can_be_declined_without_changing_topic(self) -> None:
        with patch(
            "services.topic_classifier.classify_student_question",
            return_value={
                "subject": "Mathematics",
                "primary_topic": "Solving Equations",
                "question_type": "solve_equation",
                "compatible_with_selected_topic": False,
                "confidence": 0.97,
                "reason": "This question asks you to find the value of x.",
            },
        ), patch(
            "services.gemini_service.generate_content",
            return_value="The equation can be discussed using variables.",
        ) as mock_tutor:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at = self._set_profile(at, student_name="Aarav")
            at.chat_input[0].set_value("x - 3 = 12").run()
            next(
                button
                for button in at.button
                if button.label == "Continue with current topic"
            ).click().run()

            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["selected_topic"], "Variables")
            self.assertEqual(at.session_state["messages"][0]["topic"], "Variables")
            self.assertIn("Topic: Variables", mock_tutor.call_args.args[0])

    def test_learn_history_keeps_each_question_with_its_own_answer(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        at = self._set_profile(at, student_name="Aarav")
        at.session_state["messages"] = [
            {"role": "user", "id": "turn-one", "content": "Question one?"},
            {
                "role": "assistant",
                "id": "turn-one",
                "content": "First answer. **Step 1:** First reasoning step.",
            },
            {"role": "user", "id": "turn-two", "content": "Question two?"},
            {
                "role": "assistant",
                "id": "turn-two",
                "content": "Second answer. **Step 1:** Second reasoning step.",
            },
        ]
        at.run()

        self.assertFalse(at.exception)
        rendered = [element.value for element in at.markdown]
        positions = [
            next(index for index, value in enumerate(rendered) if label in value)
            for label in ("Question 1", "Answer 1", "Question 2", "Answer 2")
        ]
        self.assertEqual(positions, sorted(positions))

        answer_buttons = [
            button for button in at.button if button.label == "Show answer visual"
        ]
        self.assertEqual(len(answer_buttons), 2)
        answer_buttons[1].click().run()
        self.assertEqual(at.session_state["visual_selection"]["id"], "turn-two")
        self.assertEqual(at.session_state["active_visual_context"]["id"], "turn-two")

    def test_inline_quick_check_does_not_change_practice_state(self) -> None:
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(SAMPLE_QUESTION),
        ) as mock_generate:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at = self._set_profile(at, student_name="Jishnu")
            at.session_state["messages"] = [
                {
                    "role": "user",
                    "id": "quick-check-turn",
                    "topic": "Variables",
                    "content": "What is a variable?",
                },
                {
                    "role": "assistant",
                    "id": "quick-check-turn",
                    "topic": "Variables",
                    "content": "A variable represents an unknown value.",
                },
            ]
            at.run()

            quick_check_button = next(
                button for button in at.button if button.label == "Try a Quick Check"
            )
            key = quick_check_button.key
            if key is None:
                self.fail("Quick Check button key was not set")
            suffix = key.rsplit("_", 1)[-1]
            quick_check_button.click().run()

            self.assertFalse(at.exception)
            self.assertIsNone(at.session_state["practice_question"])
            self.assertEqual(at.session_state["practice_attempts"], 0)
            self.assertEqual(len(at.session_state["quick_checks"]), 1)
            mock_generate.assert_called_once()

            question = at.session_state["quick_checks"]["quick-check-turn"]["question"]
            at.radio(key=f"quick_check_radio_{suffix}").set_value(
                question["options"][question["answer_index"]]
            )
            at.form_submit_button[0].click().run()

            self.assertFalse(at.exception)
            result = at.session_state["quick_checks"]["quick-check-turn"]["result"]
            self.assertTrue(result["is_correct"])
            self.assertIsNone(at.session_state["practice_question"])
            self.assertEqual(at.session_state["practice_attempts"], 0)

    def test_practice_hint_accuracy_and_difficulty_progression(self) -> None:
        with patch(
            "services.gemini_service.generate_content",
            side_effect=[
                json.dumps(SAMPLE_QUESTION),
                json.dumps(SAMPLE_QUESTION_ALT),
                json.dumps(SAMPLE_QUESTION_THIRD),
            ],
        ) as mock_generate:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at = self._set_profile(at, student_name="Aarav", language="Hindi")
            self._set_mode(at, "Practice")
            self.assertTrue(at.image)
            at.toggle(key="practice_auto_difficulty").set_value(True).run()
            self.assertFalse(at.exception)

            # The hint is shown before the first answer attempt.
            at.button(key="generate_practice_btn").click().run()
            self.assertFalse(at.exception)
            self.assertIn("Hindi (हिन्दी)", mock_generate.call_args.args[0])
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
            self.assertFalse(at.exception)
            q2 = at.session_state["practice_question"]
            self.assertNotEqual(q2["question"], q1["question"])
            self.assertIsNone(at.session_state["practice_feedback"])
            self.assertFalse(at.session_state["practice_show_hint"])
            self.assertNotIn(
                "generate_practice_btn",
                [button.key for button in at.button],
            )

            # Three consecutive correct answers step Easy -> Medium.
            at.button(key="show_practice_hint_btn").click().run()
            at.radio(key="practice_answer_radio_0").set_value(q2["answer_index"])
            at.form_submit_button[0].click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["practice_difficulty"], "Easy")

            at.button(key="next_practice_btn").click().run()
            self.assertFalse(at.exception)
            q3 = at.session_state["practice_question"]
            self.assertNotEqual(q3["question"], q2["question"])
            self.assertIsNone(at.session_state["practice_feedback"])
            at.button(key="show_practice_hint_btn").click().run()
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
            at = self._open_progress(at)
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
            self._set_mode(at, "Practice")

            self.assertFalse(at.exception)
            self.assertTrue(
                any(
                    "enter your name" in warning.value.lower()
                    for warning in at.warning
                )
            )
            self.assertIsNone(at.session_state["practice_question"])
            mock_generate.assert_not_called()

            at = self._set_profile(at, student_name="Aarav")
            self._set_mode(at, "Practice")
            at.button(key="generate_practice_btn").click().run()

            self.assertFalse(at.exception)
            self.assertIsNotNone(at.session_state["practice_question"])
            mock_generate.assert_called_once()

    def test_learn_mode_requires_student_name_before_questions(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        at = self._set_mode(at, "Learn")

        self.assertFalse(at.exception)
        self.assertTrue(
            any(
                warning.value == "Please enter your name in Student Profile."
                for warning in at.warning
            )
        )
        self.assertTrue(at.chat_input[0].disabled)

        at = self._set_profile(at, student_name="Aarav")

        self.assertFalse(at.exception)
        self.assertFalse(
            any(
                warning.value == "Please enter your name in Student Profile."
                for warning in at.warning
            )
        )
        self.assertFalse(at.chat_input[0].disabled)

    def test_quiz_requires_student_name_before_starting(self) -> None:
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(make_sample_quiz()),
        ) as mock_generate:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            self._set_mode(at, "Quiz")

            self.assertFalse(at.exception)
            self.assertTrue(
                any(
                    warning.value == "Please enter your name in Student Profile."
                    for warning in at.warning
                )
            )
            self.assertNotIn(
                "start_quiz_btn",
                [button.key for button in at.button],
            )
            mock_generate.assert_not_called()

            at = self._set_profile(at, student_name="Aarav")
            self._set_mode(at, "Quiz")
            self.assertTrue(at.button(key="start_quiz_btn"))
            at.button(key="start_quiz_btn").click().run()

            self.assertFalse(at.exception)
            self.assertTrue(at.session_state["quiz_started"])
            mock_generate.assert_called_once()

    def test_quiz_visuals_hide_answer_until_submission(self) -> None:
        quiz = make_sample_quiz()
        quiz["questions"][0]["visual_question"] = {
            "title": "Answer",
            "description": "Correct choice 1",
            "formula": "",
            "items": [{"kind": "concept", "label": "Correct choice 1", "count": 1}],
        }
        quiz["questions"][0]["visual_answer"] = {
            "title": "Answer visual",
            "description": "Correct choice 1 is the answer.",
            "formula": "Correct choice 1",
            "items": [{"kind": "concept", "label": "Correct choice 1", "count": 1}],
        }
        quiz["questions"][0]["visual_steps"] = [
            {
                "title": "Step 1",
                "description": "Identify the unknown value.",
                "formula": "x = ?",
                "items": [{"kind": "variable", "label": "x", "count": 1}],
            },
            {
                "title": "Step 2",
                "description": "Substitute the known value.",
                "formula": "x = 3",
                "items": [{"kind": "number", "label": "3", "count": 1}],
            },
        ]
        with patch(
            "services.gemini_service.generate_content",
            side_effect=[json.dumps(quiz), "This diagram shows the next step."],
        ) as mock_generate:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at = self._set_profile(at, student_name="Aarav")
            self._set_mode(at, "Quiz")
            at.button(key="start_quiz_btn").click().run()

            self.assertFalse(at.exception)
            labels = [button.label for button in at.button]
            self.assertNotIn("Show answer visual", labels)
            self.assertNotIn("Answer", labels)
            self.assertNotIn("All visuals", labels)
            self.assertEqual(
                at.session_state["quiz_questions"][0]["visual_question"]["description"],
                at.session_state["quiz_questions"][0]["question"],
            )

            question = at.session_state["quiz_questions"][0]
            at.radio(key="quiz_radio_0").set_value(
                question["options"][question["answer_index"]]
            )
            at.form_submit_button[0].click().run()

            self.assertFalse(at.exception)
            labels = [button.label for button in at.button]
            self.assertIn("Show answer visual", labels)
            self.assertIn("Show visual ↓", labels)
            self.assertIn("All visuals", labels)

            next(
                button for button in at.button if button.label == "Show visual ↓"
            ).click().run()
            self.assertEqual(at.session_state["visual_selection"]["view"], "step")
            self.assertEqual(at.session_state["visual_selection"]["step_index"], 0)
            self.assertTrue(any("1 / 2" in item.value for item in at.caption))

            next(
                button for button in at.button if button.label == "Next step →"
            ).click().run()
            self.assertEqual(at.session_state["visual_selection"]["step_index"], 1)
            self.assertTrue(any("2 / 2" in item.value for item in at.caption))

            next(
                button for button in at.button
                if button.label == "Explain this diagram"
            ).click().run()
            self.assertFalse(at.exception)
            self.assertEqual(
                at.session_state["visual_explanation"]["text"],
                "This diagram shows the next step.",
            )
            self.assertIn(
                "Substitute the known value",
                mock_generate.call_args_list[-1].args[0],
            )
            self.assertIn("Student: Aarav", mock_generate.call_args_list[-1].args[0])

    def test_practice_reveals_solution_after_second_wrong_attempt(self) -> None:
        with patch(
            "services.gemini_service.generate_content",
            return_value=json.dumps(SAMPLE_QUESTION),
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at = self._set_profile(at, student_name="Aarav")
            self._set_mode(at, "Practice")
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
        ) as mock_generate:
            at = AppTest.from_file(APP_PATH, default_timeout=10).run()
            at = self._set_profile(at, student_name="Aarav", language="Telugu")
            self._set_mode(at, "Quiz")
            self.assertTrue(at.image)

            # Complete two quizzes to also verify history trend chart (>= 2 quizzes)
            for expected_count in (1, 2):
                at.button(key="start_quiz_btn").click().run()
                self.assertFalse(at.exception)
                self.assertIn(
                    "Telugu (తెలుగు)",
                    mock_generate.call_args_list[-1].args[0],
                )

                for q_idx in range(5):
                    q = at.session_state["quiz_questions"][q_idx]
                    chosen = q["options"][q["answer_index"]]
                    at.radio(key=f"quiz_radio_{q_idx}").set_value(chosen)
                    at.form_submit_button[0].click().run()
                    at.button(key="next_quiz_btn").click().run()

                self.assertTrue(at.session_state["quiz_complete"])
                self.assertEqual(len(at.session_state["quiz_history"]), expected_count)
                if expected_count == 1:
                    self.assertIn(
                        "Telugu (తెలుగు)",
                        mock_generate.call_args_list[-1].args[0],
                    )
                self.assertIn("date", at.session_state["quiz_history"][-1])
                self.assertEqual(
                    at.session_state["quiz_history"][-1]["date"],
                    load_quiz_history()[-1]["date"],
                )
                at.button(key="start_new_quiz_btn").click().run()

            at = self._open_progress(at)
            self.assertFalse(at.exception)
            self.assertTrue(at.echarts_chart)
            self.assertGreaterEqual(len(at.echarts_chart), 2)
            self.assertEqual(len(at.dataframe), 2)

    def test_topic_change_resets_active_mode_but_preserves_progress(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        at.switch_page("app_pages/ai_tutor.py").run()
        at.session_state["messages"] = [{"role": "user", "content": "hi"}]
        at.session_state["topic_performance"] = {
            "Variables": {
                "practice_attempts": 1,
                "practice_correct": 1,
                "quiz_attempts": 0,
                "quiz_correct": 0,
            }
        }
        at.selectbox(key="selected_topic").select("Linear Equations").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["messages"], [])
        self.assertIn("Variables", at.session_state["topic_performance"])
        self.assertTrue(any("Linear Equations" in info.value for info in at.info))


if __name__ == "__main__":
    unittest.main()
