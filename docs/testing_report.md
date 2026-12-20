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
| 16 | Verify equations using implicit multiplication or common math symbols | Substitute the marked answer correctly | Unit test verifies `5x`, parenthesized products, Unicode operators, case differences, and serialized metadata | Pass |
| 17 | Gemini returns malformed verification metadata | Retry with corrective feedback and accept a valid replacement | Practice and Quiz generator tests confirm the retry prompt and successful replacement | Pass |
| 18 | Verify an equation longer than the previous AST limit | Accept if within the bounded expression and safe-operation limits | Practice generator verifies a 22-operation equation without retrying | Pass |
| 19 | Conceptual question includes stray verification metadata | Do not fail a valid non-equation question | Practice and Quiz strip irrelevant verification fields for Variables | Pass |
| 20 | Tutor returns multiple step headings on one line | Render each step as a separate paragraph | Unit and AppTest checks confirm Step 2 starts after a blank line | Pass |
| 21 | Start Practice with the Student Profile name blank | Ask for a name and do not generate a question | AppTest confirms the warning appears and question generation waits until a name is entered | Pass |
| 22 | Load AI Tutor and change the student name or topic | Show the tutor page, personalized greeting, selected topic, and footer | AppTest confirms the LearnMate AI sidebar, tutor header, top topic selector, mode control, and footer | Pass |
| 23 | Generate Learn, Practice, Quiz, and recommendation prompts in each supported language | Include the selected output-language rule while preserving JSON keys and math notation | Unit tests confirm English, Hindi, Marathi, and Telugu are applied consistently and reject unsupported languages | Pass |
| 24 | Display topic diagrams in Learn, Practice, and Quiz | Show the selected topic's algebra visual with a translated explanation and accessible description | AppTest confirms the visual renders and unit tests confirm diagrams exist for all supported topics | Pass |
| 25 | Change the learning language during an active conversation, Practice, or Quiz | Clear active language-specific content without an extra reset notice | AppTest confirms the selected language is retained, active content is reset, and no reset notice appears | Pass |
| 26 | Open Quiz without a student name, then enter one | Show the same name warning as Practice and withhold the start button until the name is present | AppTest confirms no generation occurs before a name is entered and the quiz starts after entry | Pass |
| 27 | Generate an invalid question visual that includes the marked answer | Replace it with a safe question-only fallback | Unit and AppTest checks confirm the answer phrase is omitted from the pre-submission visual | Pass |
| 28 | Submit a Quiz answer and open an explanation-step visual | Reveal answer controls only after submission; synchronize the right panel and step navigation | AppTest checks hidden answer controls, step selection, previous/next state, and diagram explanation with the selected language/name | Pass |
| 29 | Render SVG visual data containing markup or excessive tiles | Escape text and enforce item/tile limits | Unit tests confirm SVG text escaping and visual bounds | Pass |
| 30 | Receive a plain-text tutor response with multiple numbered steps | Provide one fallback visual per written step | Unit test confirms step-level fallback parsing | Pass |
| 31 | Receive more than eight reasoning steps | Report the step-limit error rather than silently dropping visuals | Unit test confirms overflow is explicit | Pass |
| 32 | Review multiple Learn questions | Keep each original question, answer, explanation, and visual selection in its own card | AppTest confirms card order and that selecting the second answer visual preserves its own turn ID | Pass |
| 33 | Ask a question related to, but not the same as, the selected topic | Classify intent and compatibility; suggest a different topic only for a confident mismatch | Unit test confirms compatibility is considered before suggesting a topic | Pass |
| 34 | Accept a suggested topic | Switch topics, retain earlier Learn history, and answer the pending question under the new topic | AppTest confirms the topic change preserves prior conversation context | Pass |
| 35 | Decline a suggested topic | Keep the current topic and continue with the pending question | AppTest confirms the current topic remains selected | Pass |
| 36 | Open Learn without a student name, then enter one | Keep the name warning visible and disable questions until a name is entered | AppTest confirms the warning and disabled input clear after the name is set | Pass |
| 37 | Load the app without AI-service credentials | Show a useful configuration error without exposing the model provider name | AppTest confirms the error is provider-neutral | Pass |
| 38 | Navigate between AI Tutor, Progress, and Student Profile | Keep the three pages separate and retain shared learning state | AppTest switches between the pages and confirms name/language state remains available | Pass |
| 39 | Set a student name and learning language | Keep the name as entered while applying the selected content language from AI Tutor | AppTest confirms the English name remains unchanged after selecting Hindi in the tutor controls | Pass |
| 40 | Start a Learn Quick Check and submit an answer | Generate on demand and score without changing Practice state | AppTest confirms the Quick Check answer is scored independently and Practice remains untouched | Pass |
| 41 | Open the Student Portal landing page | Show the portal header, personalized welcome, and profile overview only on Student Profile | AppTest confirms the portal header appears on Student Profile and not on other pages; language selection is available on AI Tutor | Pass |
| 42 | Add a sports activity or certificate | Validate the required record name and add the entry to the current session | AppTest creates and verifies one sports entry and one certificate | Pass |
| 43 | Open the profile and enter family/address information | Keep parent/guardian, siblings, and address details available in the session | AppTest verifies each profile field and its session-state value | Pass |
| 44 | Open Progress with no prior attempts | Render activity graphs without inventing performance data | AppTest confirms the activity chart appears and the empty state remains informative | Pass |
| 45 | Record learning attempts and open Progress | Show topic activity and accuracy using recorded Practice/Quiz results | AppTest confirms the topic charts render with quiz history | Pass |
| 46 | Change the learning language during a conversation | Translate existing messages and keep their original versions available when switching back | AppTest confirms message history remains, translates to the selected language, and restores cached text without another request | Pass |
| 47 | Fail to translate a conversation | Preserve the conversation and active learning state; report the translation failure | AppTest confirms the selected language rolls back and the original messages remain | Pass |
| 48 | Open the app sidebar and AI Tutor | Show the revised LearnMate AI brand, preserve main navigation, and enable only supported subjects | AppTest confirms Mathematics is active, Science/Chemistry are disabled, and the workspace heading uses the profile class | Pass |

## Result

**51/51 automated tests passed** in the final local run. The suite covers Learn, Practice, Quiz, Progress / Performance, Student Profile navigation and family/address fields, Sports and Certificates entry, the portal header and tutor language selector, topic activity/accuracy graphs, language-change conversation translation and failure recovery, inline Quick Checks, multilingual prompts, smart topic suggestions, grouped conversation cards, synchronized visuals, Quiz answer gating, compact SVG rendering, and explicit visual-step limits; real model requests and Streamlit Community Cloud deployment were not part of this test run.

## Public deployment smoke check

On 2026-12-20, the deployed app at [LearnMate AI](https://aitutor-learningassistant-fbltjsk6dhkgywddstq7tz.streamlit.app/) was opened in a browser. Student Profile and Progress loaded; a live Gemini tutor response, Practice question, and five-question Quiz generation were verified. This is a smoke check, not a full learner study or a guarantee of Gemini response quality. Hosted JSON histories are not durable across app restarts.
