# LearnMate AI challenges log

Entries are grouped by the seven milestones in the requested plan. They document implementation, automated testing, and the live deployment smoke check; they do not claim comprehensive evaluation of Gemini response quality or durable hosted storage.

## Day 1 — Project restructuring

- **Challenge:** The project already had nested feature packages and a `core/` layer, while the plan called for a `services/` layer.
- **Resolution:** Kept the existing, tested module layout and moved Gemini access and question orchestration into `services/`; `app.py` remains the Streamlit entry point. `.env`, `.env.*`, Streamlit secrets, and runtime JSON histories are excluded from Git.

## Day 2 — Question generation

- **Challenge:** A model-provided answer index is not evidence that an algebra solution is correct, and arbitrary `eval` would be unsafe.
- **Resolution:** Added a small AST-based arithmetic evaluator for basic numeric expressions. For equation questions it substitutes the selected numeric option into both sides and rejects/retries a non-matching result. Duplicate exhaustion now raises an explicit error instead of returning a repeated question.
- **Follow-up:** Gemini sometimes returned implicit multiplication or malformed verification metadata, causing otherwise valid questions to be rejected. The verifier now normalizes common algebra notation and serialized JSON metadata; retries include the validation failure so the model can correct its next response.
- **Follow-up:** Generated equations could exceed the original AST-complexity bound or use unsupported operators/functions. The verifier now allows up to 256 AST nodes while retaining a 120-character expression limit and safe operator whitelist. Prompts constrain each side to six operations using only `+`, `-`, `*`, and `/`; unsupported equations trigger a corrective retry. Common multiplication symbols and variable case differences are normalized.
- **Follow-up:** The question schema included verification data even for conceptual topics such as Variables, causing irrelevant model metadata to reach the equation verifier. The prompt now includes that field only for equation-solving topics, and the generator discards stray verification metadata elsewhere.

## Day 3 — Practice mode

- **Challenge:** Revealing the answer immediately after a wrong choice removed the intended retry opportunity; the hint also needed to appear before options.
- **Resolution:** The answer form is gated behind the hint. A first wrong answer gives topic-specific feedback and a retry; the answer is revealed after a second wrong answer. Accuracy counts submitted answers, and automatic progression steps up after three consecutive correct answers.
- **Follow-up:** Practice could start while the Student Profile name was blank. The mode now asks the learner to enter a name before showing or generating questions.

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
- **Resolution:** Added offline unit/AppTest scenarios for scoring, hint/retry, deduplication, verification, persistence, prompts, quiz batch generation, and all three learning modes. Deployed to Community Cloud, configured the Gemini key through encrypted Secrets, and verified the public URL with live Learn, Practice, and Quiz generation. Local JSON persistence remains unsuitable for durable hosted multi-user history.
