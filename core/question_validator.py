"""JSON parsing, structural validation, and Python option shuffling."""

import ast
import json
import math
import operator
import random
import re
from typing import Any

from config.settings import OPTIONS_COUNT, QUIZ_LENGTH

_MAX_EQUATION_AST_NODES = 256


class QuestionVerificationError(ValueError):
    """Raised when an algebra question's marked answer fails substitution."""


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _evaluate_arithmetic(
    expression: str,
    variable: str | None = None,
    variable_value: float | None = None,
) -> float:
    """Evaluate a small arithmetic expression without executing arbitrary code."""
    if len(expression) > 120:
        raise QuestionVerificationError("Equation expression is too long to verify.")

    normalized = expression.strip()
    normalized = normalized.replace(r"\times", "*").replace(r"\cdot", "*")
    normalized = normalized.replace(r"\div", "/")
    normalized = normalized.replace("×", "*").replace("·", "*").replace("⋅", "*")
    normalized = normalized.replace("÷", "/")
    normalized = normalized.replace("−", "-").replace("^", "**")
    normalized = normalized.translate(str.maketrans({"²": "**2", "³": "**3"}))
    normalized = re.sub(r"\\(?:left|right)\b", "", normalized)
    normalized = normalized.replace("$", "")
    normalized = re.sub(r"(?<=[0-9])\s*(?=[A-Za-z(])", "*", normalized)
    normalized = re.sub(r"(?<=[A-Za-z)])\s*(?=[0-9A-Za-z(])", "*", normalized)

    try:
        tree = ast.parse(normalized, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise QuestionVerificationError("Equation contains invalid arithmetic.") from exc

    if sum(1 for _ in ast.walk(tree)) > _MAX_EQUATION_AST_NODES:
        raise QuestionVerificationError("Equation is too complex to verify.")

    def evaluate(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            if isinstance(node.value, bool):
                raise QuestionVerificationError("Boolean values are not valid answers.")
            return float(node.value)
        if (
            isinstance(node, ast.Name)
            and variable is not None
            and node.id.casefold() == variable.casefold()
        ):
            if variable_value is None:
                raise QuestionVerificationError("An answer option must be numeric.")
            return variable_value
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 8:
                raise QuestionVerificationError("Equation exponent is too large to verify.")
            return float(_BINARY_OPERATORS[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
            return float(_UNARY_OPERATORS[type(node.op)](evaluate(node.operand)))
        raise QuestionVerificationError("Equation contains unsupported arithmetic.")

    try:
        result = evaluate(tree)
    except (ArithmeticError, OverflowError) as exc:
        raise QuestionVerificationError("Equation arithmetic could not be evaluated.") from exc

    if not math.isfinite(result):
        raise QuestionVerificationError("Equation result is not finite.")
    return result


def verify_algebra_answer(
    question: dict[str, Any],
    required: bool = False,
) -> None:
    """Substitute the marked numeric answer into a supplied algebra equation."""
    verification = question.get("verification")
    if verification is None:
        if required:
            raise QuestionVerificationError(
                "Equation questions must include verification data."
            )
        return

    if isinstance(verification, str):
        try:
            verification = json.loads(verification)
        except json.JSONDecodeError as exc:
            raise QuestionVerificationError(
                "Invalid equation verification data."
            ) from exc

    if not isinstance(verification, dict):
        raise QuestionVerificationError("Invalid equation verification data.")

    equation = verification.get("equation")
    variable = verification.get("variable")
    if (
        not isinstance(equation, str)
        or not isinstance(variable, str)
        or not re.fullmatch(r"[A-Za-z]", variable.strip())
    ):
        raise QuestionVerificationError("Invalid equation verification data.")

    sides = equation.split("=")
    if len(sides) != 2 or not all(side.strip() for side in sides):
        raise QuestionVerificationError("Verification equation must contain one equals sign.")
    if not any(
        re.search(
            rf"(?<![A-Za-z_]){re.escape(variable.strip())}(?![A-Za-z_])",
            side,
            re.IGNORECASE,
        )
        for side in sides
    ):
        raise QuestionVerificationError(
            "Verification equation does not contain its declared variable."
        )

    correct_option = question["options"][question["answer_index"]].strip()
    answer_match = re.fullmatch(
        rf"(?:{re.escape(variable.strip())}\s*=\s*)?(.+)",
        correct_option,
        flags=re.IGNORECASE,
    )
    if answer_match is None:
        raise QuestionVerificationError("Correct answer must be a numeric value.")

    answer_value = _evaluate_arithmetic(answer_match.group(1).strip())
    left_value = _evaluate_arithmetic(
        sides[0].strip(),
        variable=variable.strip(),
        variable_value=answer_value,
    )
    right_value = _evaluate_arithmetic(
        sides[1].strip(),
        variable=variable.strip(),
        variable_value=answer_value,
    )
    if not math.isclose(left_value, right_value, rel_tol=1e-9, abs_tol=1e-9):
        raise QuestionVerificationError(
            "Marked answer does not satisfy the equation when substituted."
        )


def strip_markdown_code_fences(raw_text: str) -> str:
    """Remove optional Markdown ```json code fences surrounding a response."""
    return re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw_text.strip(),
        flags=re.IGNORECASE,
    ).strip()


def parse_json_response(raw_text: str) -> Any:
    """Strip code fences and parse JSON from an AI model response."""
    cleaned = strip_markdown_code_fences(raw_text)
    return json.loads(cleaned)


def validate_question(data: Any) -> dict[str, Any]:
    """Validate a single multiple-choice question payload and return it."""
    if not isinstance(data, dict):
        raise ValueError("Invalid question format.")

    question_text = data.get("question")
    if not isinstance(question_text, str) or not question_text.strip():
        raise ValueError("Invalid question format.")

    options = data.get("options")
    if (
        not isinstance(options, list)
        or len(options) != OPTIONS_COUNT
        or not all(isinstance(option, str) and option.strip() for option in options)
    ):
        raise ValueError(f"Every question must have {OPTIONS_COUNT} valid options.")

    answer_index = data.get("answer_index")
    if (
        not isinstance(answer_index, int)
        or isinstance(answer_index, bool)
        or answer_index not in range(OPTIONS_COUNT)
    ):
        raise ValueError("Invalid correct answer index.")

    explanation = data.get("explanation")
    if not isinstance(explanation, str) or not explanation.strip():
        raise ValueError("Invalid explanation.")

    validated: dict[str, Any] = {
        "question": question_text.strip(),
        "options": [option.strip() for option in options],
        "answer_index": answer_index,
        "explanation": explanation.strip(),
    }

    hint = data.get("hint")
    if isinstance(hint, str) and hint.strip():
        validated["hint"] = hint.strip()

    if "verification" in data:
        validated["verification"] = data["verification"]

    return validated


def shuffle_question_options(
    question: dict[str, Any],
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Shuffle MCQ options in Python while preserving the correct answer_index."""
    options = question["options"]
    original_answer_index = question["answer_index"]

    indexed_options = list(enumerate(options))
    randomizer = rng if rng is not None else random
    randomizer.shuffle(indexed_options)

    shuffled_options = [text for _, text in indexed_options]
    new_answer_index = next(
        new_idx
        for new_idx, (orig_idx, _) in enumerate(indexed_options)
        if orig_idx == original_answer_index
    )

    updated = dict(question)
    updated["options"] = shuffled_options
    updated["answer_index"] = new_answer_index
    return updated


def validate_quiz_questions(
    data: Any,
    expected_length: int = QUIZ_LENGTH,
) -> list[dict[str, Any]]:
    """Validate a quiz payload and return its list of validated questions."""
    if not isinstance(data, dict):
        raise ValueError("Invalid quiz payload format.")

    raw_questions = data.get("questions", [])
    if not isinstance(raw_questions, list) or len(raw_questions) != expected_length:
        raise ValueError(
            f"The generated quiz did not contain exactly {expected_length} questions."
        )

    return [validate_question(item) for item in raw_questions]


def validate_recommendation(data: Any) -> dict[str, str]:
    """Validate an AI-generated learning recommendation JSON payload."""
    if not isinstance(data, dict):
        raise ValueError("Invalid recommendation payload format.")

    required_fields = (
        "performance_summary",
        "recommended_next_lesson",
        "reason",
        "study_tip",
    )
    cleaned: dict[str, str] = {}
    for field in required_fields:
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid recommendation field: {field}")
        cleaned[field] = value.strip()

    return cleaned
