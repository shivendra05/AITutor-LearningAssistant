"""Validation and SVG rendering for structured learning visuals."""

from html import escape
import json
import re
import textwrap
from typing import Any

from core.question_validator import strip_markdown_code_fences

_VISUAL_KINDS = {"variable", "unit", "number", "operator", "concept"}
_MAX_VISUAL_STEPS = 8
_VISUAL_COLORS = {
    "variable": ("#DBEAFE", "#1565C0", "#0D47A1"),
    "unit": ("#FFEDD5", "#EA580C", "#9A3412"),
    "number": ("#DCFCE7", "#15803D", "#166534"),
    "operator": ("#E2E8F0", "#475569", "#1E293B"),
    "concept": ("#FEF3C7", "#B45309", "#78350F"),
}
_MATH_EXPRESSION = re.compile(
    r"(?<!\w)(?:[A-Za-z]\s*=\s*)?[A-Za-z0-9()]+"
    r"(?:\s*[=+\-*/×÷]\s*[A-Za-z0-9()]+)+(?!\w)"
)
_STEP_HEADING = re.compile(
    r"(?:^|\s+)(?:\*\*)?(?:Step|चरण|टप्पा|पायरी|దశ)\s+"
    r"\d+\s*:\s*(?:\*\*)?\s*",
    flags=re.IGNORECASE,
)
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?।])\s+")


def validate_visual_spec(data: Any) -> dict[str, Any]:
    """Validate a compact visual description before rendering it as SVG."""
    if not isinstance(data, dict):
        raise ValueError("Visual description must be an object.")

    title = data.get("title")
    description = data.get("description")
    formula = data.get("formula", "")
    items = data.get("items", [])
    if not isinstance(title, str) or not title.strip() or len(title) > 100:
        raise ValueError("Visual title must be a non-empty string of at most 100 characters.")
    if (
        not isinstance(description, str)
        or not description.strip()
        or len(description) > 300
    ):
        raise ValueError("Visual description must be a non-empty string of at most 300 characters.")
    if not isinstance(formula, str) or len(formula) > 100:
        raise ValueError("Visual formula must be a string of at most 100 characters.")
    if not isinstance(items, list) or len(items) > 8:
        raise ValueError("A visual may contain at most eight item types.")

    validated_items: list[dict[str, Any]] = []
    tile_total = 0
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Visual items must be objects.")
        kind = item.get("kind")
        label = item.get("label")
        count = item.get("count", 1)
        if not isinstance(kind, str) or kind not in _VISUAL_KINDS:
            raise ValueError("Visual item kind is unsupported.")
        if not isinstance(label, str) or not label.strip() or len(label) > 32:
            raise ValueError("Visual item labels must contain 1 to 32 characters.")
        if (
            not isinstance(count, int)
            or isinstance(count, bool)
            or not 1 <= count <= 8
        ):
            raise ValueError("Visual item counts must be between one and eight.")
        tile_total += count
        if tile_total > 12:
            raise ValueError("A visual may contain at most twelve tiles.")
        validated_items.append(
            {"kind": kind, "label": label.strip(), "count": count}
        )

    return {
        "title": title.strip(),
        "description": description.strip(),
        "formula": formula.strip(),
        "items": validated_items,
    }


def build_visual_svg(visual: dict[str, Any]) -> str:
    """Render a validated visual specification as a self-contained SVG."""
    spec = validate_visual_spec(visual)
    items = spec["items"] or [
        {"kind": "concept", "label": spec["formula"] or "?", "count": 1}
    ]
    tile_count = sum(item["count"] for item in items)
    gap = 12
    columns = min(tile_count, 6)
    tile_width = min(112, (680 - (columns - 1) * gap) // columns)
    row_width = columns * tile_width + (columns - 1) * gap
    start_x = max(20, (720 - row_width) // 2)
    formula = escape(spec["formula"], quote=True)
    formula_font_size = (
        max(10, min(28, int(680 / (len(spec["formula"]) * 0.62))))
        if spec["formula"]
        else 32
    )
    svg_parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="200" '
        'viewBox="0 0 720 200">',
        '<rect width="720" height="200" rx="18" fill="#FFFFFF"/>',
    ]
    if formula:
        svg_parts.append(
            f'<text x="360" y="32" text-anchor="middle" '
            f'font-size="{formula_font_size}" '
            f'font-weight="700" fill="#1E293B">{formula}</text>'
        )

    tile_y = 50 if formula else 30
    tile_height = 62
    tile_index = 0
    for item in items:
        fill, stroke, color = _VISUAL_COLORS[item["kind"]]
        label_lines = [
            escape(line, quote=True)
            for line in textwrap.wrap(
                item["label"],
                width=12,
                max_lines=2,
                placeholder="...",
            )
        ]
        if not label_lines:
            label_lines = [escape(item["label"], quote=True)]
        font_size = min(
            20,
            max(
                16,
                int(tile_width / (max(len(line) for line in label_lines) * 0.7)),
            ),
        )
        for _ in range(item["count"]):
            column = tile_index % columns
            row = tile_index // columns
            x = start_x + column * (tile_width + gap)
            y = tile_y + row * (tile_height + gap - 4)
            svg_parts.append(
                f'<rect x="{x}" y="{y}" width="{tile_width}" '
                f'height="{tile_height}" rx="14" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="2"/>'
            )
            for line_index, line in enumerate(label_lines):
                offset = (line_index - (len(label_lines) - 1) / 2) * font_size * 1.1
                label_y = y + tile_height // 2 + font_size * 0.35 + offset
                svg_parts.append(
                    f'<text x="{x + tile_width // 2}" y="{label_y:.1f}" '
                    f'text-anchor="middle" font-size="{font_size}" '
                    f'font-weight="700" fill="{color}">{line}</text>'
                )
            tile_index += 1

    svg_parts.append("</svg>")
    return "".join(svg_parts)


def _fallback_visual(
    title: str,
    description: str,
    formula: str = "",
    label: str = "?",
    kind: str = "concept",
) -> dict[str, Any]:
    return {
        "title": title,
        "description": description[:300] or title,
        "formula": formula[:100],
        "items": [{"kind": kind, "label": label[:32] or "?", "count": 1}],
    }


def _fallback_steps(explanation: str) -> list[dict[str, Any]]:
    """Create one safely renderable visual card for each written solution step."""
    parts = _STEP_HEADING.split(explanation)
    sentences = [
        part.strip()
        for part in parts
        if part.strip() and not re.fullmatch(r"\d+", part.strip())
    ]
    if len(sentences) == 1:
        sentences = [
            part.strip()
            for part in _SENTENCE_BOUNDARY.split(sentences[0])
            if part.strip()
        ]
    if not sentences:
        sentences = [explanation.strip() or "Review the explanation."]
    if len(sentences) > _MAX_VISUAL_STEPS:
        raise ValueError(
            f"Tutor explanations may contain at most {_MAX_VISUAL_STEPS} visual steps."
        )

    visuals = []
    for index, sentence in enumerate(sentences, start=1):
        match = _MATH_EXPRESSION.search(sentence)
        formula = match.group(0) if match else ""
        visuals.append(
            _fallback_visual(
                title=f"Step {index}",
                description=sentence,
                formula=formula,
                label=formula or f"{index}",
                kind="concept" if formula else "number",
            )
        )
    return visuals


def _validated_or_fallback(data: Any, fallback: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    try:
        return validate_visual_spec(data), False
    except ValueError:
        return validate_visual_spec(fallback), True


def _visual_reveals_answer(visual: dict[str, Any], answer: str) -> bool:
    normalized_answer = " ".join(answer.split()).casefold()
    formula = " ".join(visual["formula"].split()).casefold()
    item_labels = [item["label"].strip().casefold() for item in visual["items"]]
    if normalized_answer == " ".join(formula.split()):
        return True
    if normalized_answer in item_labels:
        return True
    if len(normalized_answer) <= 2:
        return bool(
            formula
            and re.search(
                rf"(?:=|:)\s*{re.escape(normalized_answer)}(?:\b|$)",
                formula,
            )
        )
    visual_text = " ".join(
        [
            visual["title"],
            visual["description"],
            visual["formula"],
            *item_labels,
        ]
    ).casefold()
    return normalized_answer in " ".join(visual_text.split())


def build_question_visuals(
    raw_question: Any,
    question: dict[str, Any],
) -> dict[str, Any]:
    """Attach safe question, answer, and step visuals to a validated MCQ."""
    raw = raw_question if isinstance(raw_question, dict) else {}
    correct_answer = question["options"][question["answer_index"]]
    equation = ""
    verification = question.get("verification")
    if isinstance(verification, dict) and isinstance(verification.get("equation"), str):
        equation = verification["equation"]

    fallback_question = _fallback_visual(
        title="Question",
        description=question["question"],
        formula=equation,
        label="?",
        kind="variable",
    )
    fallback_answer = _fallback_visual(
        title="Answer",
        description=question["explanation"],
        formula=correct_answer if len(correct_answer) <= 100 else "",
        label=correct_answer[:32],
        kind="number",
    )
    question_visual, question_fallback = _validated_or_fallback(
        raw.get("visual_question"),
        fallback_question,
    )
    if _visual_reveals_answer(question_visual, correct_answer):
        question_visual = validate_visual_spec(
            _fallback_visual(
                title="Question",
                description=question["question"],
                label="?",
                kind="concept",
            )
        )
        question_fallback = True
    answer_visual, answer_fallback = _validated_or_fallback(
        raw.get("visual_answer"),
        fallback_answer,
    )

    fallback = question_fallback or answer_fallback
    raw_steps = raw.get("visual_steps")
    visuals: list[dict[str, Any]] = []
    if isinstance(raw_steps, list) and raw_steps:
        if len(raw_steps) > _MAX_VISUAL_STEPS:
            raise ValueError(
                f"Responses may contain at most {_MAX_VISUAL_STEPS} visual steps."
            )
        try:
            visuals = [validate_visual_spec(step) for step in raw_steps]
        except ValueError:
            visuals = _fallback_steps(question["explanation"])
            fallback = True
    else:
        visuals = _fallback_steps(question["explanation"])
        fallback = True

    return {
        "visual_question": question_visual,
        "visual_answer": answer_visual,
        "visual_steps": visuals,
        "visual_fallback": fallback,
    }


def _fallback_tutor_response(raw_response: str, question: str) -> dict[str, Any]:
    answer = raw_response.strip()
    visuals = build_question_visuals(
        {},
        {
            "question": question or "Student question",
            "options": ["Answer", "Option 2", "Option 3", "Option 4"],
            "answer_index": 0,
            "explanation": answer or "Review the tutor response.",
        },
    )
    visuals["visual_answer"]["title"] = "Answer"
    return {"answer": answer, **visuals}


def parse_tutor_response(raw_response: str, question: str) -> dict[str, Any]:
    """Parse structured tutor content, with an explicit visual fallback for text replies."""
    try:
        data = json.loads(strip_markdown_code_fences(raw_response))
    except (ValueError, TypeError):
        return _fallback_tutor_response(raw_response, question)

    if not isinstance(data, dict):
        return _fallback_tutor_response(raw_response, question)
    answer = data.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        return _fallback_tutor_response(raw_response, question)

    visuals = build_question_visuals(
        {
            "visual_question": data.get("visual_question"),
            "visual_answer": data.get("visual_answer"),
            "visual_steps": data.get("visual_steps"),
        },
        {
            "question": question or "Student question",
            "options": ["Answer", "Option 2", "Option 3", "Option 4"],
            "answer_index": 0,
            "explanation": answer.strip(),
        },
    )
    return {"answer": answer.strip(), **visuals}


def make_question_visual_context(
    source_id: str,
    question: dict[str, Any],
    answer_visible: bool,
) -> dict[str, Any]:
    """Build the UI context for a question and its gated solution visuals."""
    return {
        "id": source_id,
        "question": question["visual_question"],
        "answer": question["visual_answer"],
        "steps": question["visual_steps"],
        "answer_visible": answer_visible,
        "fallback": bool(question.get("visual_fallback", False)),
    }
