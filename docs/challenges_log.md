# LearnMate AI challenges log

Entries are grouped by the seven milestones in the requested plan. They document the implementation completed in this work session, not a claim that deployment or live Gemini evaluation has already happened.

## Day 1 — Project restructuring

- **Challenge:** The project already had nested feature packages and a `core/` layer, while the plan called for a `services/` layer.
- **Resolution:** Kept the existing, tested module layout and moved Gemini access and question orchestration into `services/`; `app.py` remains the Streamlit entry point. `.env`, `.env.*`, Streamlit secrets, and runtime JSON histories are excluded from Git.

## Day 2 — Question generation

- **Challenge:** A model-provided answer index is not evidence that an algebra solution is correct, and arbitrary `eval` would be unsafe.
- **Resolution:** Added a small AST-based arithmetic evaluator for basic numeric expressions. For equation questions it substitutes the selected numeric option into both sides and rejects/retries a non-matching result. Duplicate exhaustion now raises an explicit error instead of returning a repeated question.

## Day 3 — Practice mode

- **Challenge:** Revealing the answer immediately after a wrong choice removed the intended retry opportunity; the hint also needed to appear before options.
- **Resolution:** The answer form is gated behind the hint. A first wrong answer gives topic-specific feedback and a retry; the answer is revealed after a second wrong answer. Accuracy counts submitted answers, and automatic progression steps up after three consecutive correct answers.

## Day 4 — Learn mode

- **Challenge:** An unbounded conversation prompt grows on every turn, and generic tutor behavior can drift away from the selected Algebra topic.
- **Resolution:** Limit prompt context to the latest six messages and explicitly require a worked example, a follow-up question, topic redirection, and step-by-step support for direct-answer requests.

## Day 5 — Student performance

- **Challenge:** The legacy performance file mixed quiz records with per-topic counters, making the requested quiz-history file absent.
- **Resolution:** Added `data/quiz_history.json` with date/topic/score records while retaining the existing performance file for compatibility. Topic summaries choose the weakest attempted topic (or the next unattempted topic) in `modules/performance.py`.

## Day 6 — UI and reliability

- **Challenge:** The app had mode-level status but no common dashboard cards; some API failures could be hidden by a recommendation fallback.
- **Resolution:** Added overview cards for attempts, accuracy, and weak topics; retained sidebar mode navigation; surfaced API errors while preserving a deterministic recommendation. No custom CSS was introduced.

## Day 7 — Testing, docs, and deployment

- **Challenge:** Automated tests can verify deterministic behavior but cannot certify real Gemini output or a public Cloud deployment.
- **Resolution:** Added offline unit/AppTest scenarios for scoring, hint/retry, deduplication, verification, persistence, prompts, quiz batch generation, and all three learning modes. Community Cloud deployment remains pending because this workspace has no Cloud deployment session/secrets or public app URL.
