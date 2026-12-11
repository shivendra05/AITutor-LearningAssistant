# LearnMate AI prompt log

This log records the prompt behavior implemented for each milestone in the requested plan. The model templates live in [`core/prompts.py`](../core/prompts.py); prompts are assembled with the learner's selected topic, level, difficulty, and recent question history.

## Day 1 — Project restructuring

- Kept a consistent LearnMate role, Class 8 audience, and selected-topic boundaries while separating UI modules, configuration, core validation, and external services.
- No new model prompt was needed for the file-structure change.

## Day 2 — Question generation

- Practice prompt: request one MCQ with four options, a hint, a correct-answer index, and an explanation; include topic, difficulty, learning level, and recent questions to avoid.
- Quiz prompt: request exactly five MCQs in one JSON object with options, correct-answer index, and explanation; include the same topic/difficulty/level/history context.
- For Solving Equations and Algebra Word Problems, require a verification JSON object containing the original equation and one-letter variable. Use one equals sign, plain ASCII arithmetic, explicit multiplication (for example, `2*x + 5 = 15`), no more than six operations per side, and only `+`, `-`, `*`, and `/`. For conceptual topics, omit verification metadata. If Python rejects equation metadata, include the verifier's reason in the retry prompt and ask for a simpler equation when needed.

## Day 3 — Practice mode

- Keep question generation scoped to the chosen topic and difficulty.
- Ask for a hint that supports the first attempt without disclosing the answer; the interface allows a second attempt before it reveals the correct answer and explanation.

## Day 4 — Learn mode

- Tutor instruction: explain the selected Class 8 Algebra topic in small steps, put every labeled step in its own Markdown paragraph with a blank line between steps, include a worked example, and finish with one follow-up question.
- Redirect unrelated subjects back to the selected Algebra topic. For direct-answer requests, guide the learner through the reasoning rather than returning only the result.
- Include the most recent six conversation messages as context.

## Day 5 — Performance tracking

- Recommendation prompt summarizes attempts, accuracy, strong/weak/unattempted topics, and the Python-selected next topic.
- The model is instructed to return the exact Python-selected next topic; application validation rejects a different recommendation and displays a deterministic fallback.

## Day 6 — UI and reliability

- No model behavior was broadened. API failures are surfaced in the relevant mode; recommendation views retain a clear deterministic fallback.
- All API prompts continue to use topic, difficulty, and level rather than UI-provided model answers.

## Day 7 — Verification

- Reused the production prompt builders in offline tests for easy/hard settings, unrelated questions, direct-answer requests, bounded chat history, JSON shape, and five-question quiz batches.
- Live Gemini response quality was not certified by the offline suite; see [`testing_report.md`](testing_report.md) and the deployment note in the capstone report.
