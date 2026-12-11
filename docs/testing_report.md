# LearnMate AI testing report

## Method

Run the automated suite from the repository root:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

The suite uses `unittest` and Streamlit `AppTest`; Gemini calls are mocked. These results validate application behavior and prompt construction, not live model quality or a public deployment.

## Scenarios

| # | Scenario | Expected result | Actual result | Status |
|---:|---|---|---|---|
| 1 | Submit a correct MCQ answer | Score is correct | Scoring helper returns correct | Pass |
| 2 | Submit an incorrect MCQ answer | No score credit | Scoring helper returns incorrect | Pass |
| 3 | Submit Practice with no selected option | Warning; attempt count unchanged | AppTest shows warning; no attempt recorded | Pass |
| 4 | Use Practice hint, then answer incorrectly once | Hint remains; answer is not revealed; second attempt offered | AppTest confirms `answer_revealed` is false and retry warning appears | Pass |
| 5 | Answer correctly on the retry | Score updates; feedback is topic-specific | AppTest completes retry and updates score | Pass |
| 6 | Reach three consecutive correct answers | Difficulty advances one level | AppTest confirms Easy advances to Medium after three | Pass |
| 7 | Generate a question already in history | Regenerate rather than return duplicate | Mocked duplicate is rejected; a distinct question is returned | Pass |
| 8 | Generate a solving-equation question with a wrong marked answer | Reject/retry after substitution | Incorrect answer is rejected; valid replacement is returned | Pass |
| 9 | Ask for Easy vs. Hard questions | Prompt includes requested topic/difficulty/level | Prompt-builder assertions confirm both difficulty values | Pass |
| 10 | Ask about an unrelated subject or demand only a final answer | Tutor instructions redirect and teach step-by-step | Prompt-builder assertions confirm both safeguards | Pass |
| 11 | Start a quiz | One request yields exactly five questions in JSON | Mocked generator makes one call and validates five questions | Pass |
| 12 | Finish two quizzes | Date/topic/score persist and trend appears | AppTest validates history records and the trend chart | Pass |
| 13 | Read malformed saved question history | Report an explicit data error | Loader raises a descriptive `ValueError` | Pass |
| 14 | Gemini returns a transient 503 | Retry and return a later response | Mock confirms retry and successful recovery | Pass |
| 15 | Submit two wrong Practice answers | Reveal the answer and explanation after the second attempt | AppTest confirms two attempts, no score credit, and solution reveal | Pass |

## Result

**22/22 automated tests passed** in the final local run. The suite covers Learn, Practice, Quiz, and Progress flows; real Gemini requests and Streamlit Community Cloud deployment were not part of this test run.
