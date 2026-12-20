# LearnMate AI — Class 8 Mathematics Tutor

**LearnMate AI** is an interactive, modular **Streamlit + Gemini** tutoring application built for Class 8 Algebra students. It combines step-by-step guided explanations, hint-assisted practice with optional difficulty progression, Python-validated 5-question quizzes, persistent progress tracking, and personalized next-lesson recommendations.

---

## Key Features

- **Learn Mode:** Conversational Class 8 Algebra tutor (`Beginner`, `Intermediate`, `Advanced` levels; `Easy`, `Medium`, `Hard` difficulty) with strict topic boundaries and step-by-step explanations.
- **Smart topic suggestions:** A separate classifier checks question intent and topic compatibility. When a question clearly fits another topic, students can switch to it or continue with their current topic; accepting a suggestion keeps prior Learn history.
- **Multilingual learning:** Select English, Hindi, Marathi, or Telugu. Tutor replies, generated practice questions, quiz content, and AI recommendations follow the selected language.
- **Visual Learning Assistant:** The right-side panel follows the active question. Students can open a question visual, a gated answer visual, or an individual visual for each explanation step, navigate between steps, view the full sequence, and ask Gemini to explain the selected diagram. Compact validated SVGs and larger visual descriptions leave more room for steps; Quiz and Practice keep solution visuals hidden until their existing answer-reveal point.
- **Question & Answer cards:** Learn history groups each original question with its answer, explanation, numbered steps, and visual controls in its own card. Streamlit owns the numbered headings and duplicate model-generated labels are removed. Cards retain independent visual selection.
- **Inline Quick Check:** Each Learn answer can launch an optional practice question. It is generated on demand, scored independently, and does not replace the active Practice question or alter Practice progress.
- **Student-name gate:** Learn, Practice, and Quiz wait for a student name before accepting questions or generating learning content.
- **Practice Mode:** One MCQ at a time with:
  - A required hint before the first attempt and one retry before the answer is revealed
  - Live **Score, Attempts, and Accuracy %** metrics
  - Topic-specific feedback and explanations
  - Optional **Auto-adjust difficulty** (steps up after 3 consecutive correct answers, steps down after 2 mistakes)
- **Quiz Mode:** 5-question multiple-choice assessment with progress tracking, Python-controlled scoring, pass/fail status (`>= 60%`), expandable **Question Review**, and automatic **Personalized Learning Recommendation**.
- **Progress page:** Persistent **Strong Areas** (`>= 70%`) vs. **Needs Practice** (`< 70%`), topic breakdown table, topic activity and accuracy graphs, **Quiz History & Improvement Over Time** trend chart, and on-demand AI study recommendations.
- **Student Portal:** The Student Profile landing page contains the portal header and personalized welcome, plus session-scoped parent/guardian, siblings, and address fields. Sidebar pages are ordered **Student Profile**, **AI Tutor**, **Progress / Performance**, **Sports**, and **Certificates**. Name and learning language are shared throughout the app.
- **Subject selector:** The sidebar presents Mathematics, Science, and Chemistry consistently. Mathematics is enabled in the current milestone; Science and Chemistry remain visibly disabled until their subject-specific topics and tutor workflows are implemented. The active subject and class are shown in the AI Tutor heading, with the class value read from Student Profile.
- **Sports & Certificates:** Add session-scoped activities, achievements, and awards from their dedicated pages. The Student Profile landing page summarizes recent entries.
- **Tutor controls:** Topic, level, difficulty, Learn/Practice/Quiz, and language controls sit together in a blue-accented panel at the top of the tutor page. Changing language translates existing Learn conversation messages instead of clearing them; **Clear** remains the explicit reset action.
- **Reliability & Quality Controls:**
  - **Python-side option shuffling** (`shuffle_question_options`) preserving the exact `answer_index`
  - **Python-side duplicate detection** (`is_duplicate_question`) with regeneration retries and persistent `data/question_history.json`
  - **Python-side equation substitution checks** reject invalid marked answers before they reach students
  - Separate quiz records (`data/quiz_history.json`) and topic performance (`data/performance_history.json`)
  - **Transient API retry-with-backoff** for Gemini `429`/`503` load spikes

---

## 2. Flow Diagram

**Guidelines' template (AI Tutor):**

```
Student
  |
  v
Web Interface (Streamlit)
  |
  v
AI Model (Gemini API)
  |
  v
Learning Response
  |
  v
Quiz / Feedback
  |
  v
Progress Recommendation
```

**LearnMate AI architecture:**

```
Student (browser)
  |
  v
Student profile (name and learning language)
  |
  v
app.py (shared state and sidebar navigation)
  |
  v
app_pages/ai_tutor.py (topic, level, difficulty, and mode controls)
  |
  +-- Learn | Practice | Quiz
  |
  +-- Learn --> modules/learning/tutor.py --> Gemini service
  |                                         --> Structured explanation and
  |                                             question/answer/step visuals
  |                                         --> Optional, independent Quick Check
  |
  +-- Practice --> modules/practice/ --> services/question_generator.py
  |                                      --> Gemini service
  |                                      --> Validate, deduplicate,
  |                                          and shuffle options
  |                                      --> Save accepted questions in
  |                                          data/question_history.json
  |                                      --> One question with hint and
  |                                          gated question/solution visuals
  |
  +-- Quiz --> modules/quiz/ --> services/question_generator.py
  |                               --> Five questions, validated
  |                                   and shuffled with gated visuals
  |
app_pages/progress.py --> modules/learning/progress.py
                      |
                      v
                  modules/performance.py
                      |
                      v
                  data/quiz_history.json
                  data/performance_history.json
                      |
                      v
                  Score trend, weak topics,
                  and next-topic recommendation

app_pages/student_profile.py
  |
  +-- Student name (displayed as entered)
  +-- Learning language

Practice / Quiz answers
  |
  v
Python scoring and feedback
  |
  v
Updated performance history
```

---

## Project Structure

```text
AITutor-LearningAssistant/
├── app.py                          # Shared state, credentials, and page navigation
├── app_pages/
│   ├── student_profile.py          # Student Portal landing page and profile
│   ├── ai_tutor.py                 # Tutor controls and Learn/Practice/Quiz routing
│   ├── progress.py                 # Progress / Performance page
│   ├── sports.py                   # Session-scoped sports records
│   └── certificates.py             # Session-scoped certificates and awards
├── config/
│   └── settings.py                 # App constants, topic list, API key / secrets loader
├── core/
│   ├── prompts.py                  # Topic-bounded prompts for Learn, Practice, Quiz & Advice
│   ├── language.py                 # Shared language rules for AI-generated content
│   ├── question_validator.py       # JSON parsing, schema checks, answer substitution & shuffling
│   └── recommendation_engine.py    # Personalized next-lesson recommendation
├── services/
│   ├── gemini_service.py           # Cached Gemini client & transient retry handling
│   ├── question_generator.py       # Batch generation, deduplication & option shuffling
│   ├── topic_classifier.py         # Intent and topic-compatibility checks for Learn
│   └── visual_service.py           # Visual-data validation, fallback & safe SVG rendering
├── modules/
│   ├── learning/
│   │   ├── tutor.py                # Learn Mode Q&A cards & reply generation
│   │   ├── visuals.py              # Synchronized visual panel, controls & topic diagrams
│   │   └── progress.py             # Progress dashboard, trend chart & recommendations UI
│   ├── performance.py              # Topic accuracy, weak areas & next-topic selection
│   ├── practice/
│   │   ├── practice.py             # Practice Mode UI (hint, retry, stats, auto-difficulty)
│   │   └── practice_engine.py      # Practice state transitions & streak progression
│   └── quiz/
│       ├── quiz.py                 # Quiz Mode UI
│       ├── quiz_engine.py          # Quiz state transitions & completion logging
│       └── quiz_results.py         # Quiz summary, review & next-lesson card
├── utils/
│   ├── session_state.py            # Centralized session defaults & resets
│   ├── question_memory.py          # Persistent question history & deduplication
│   ├── progress_tracker.py         # Quiz/performance JSON persistence
│   └── scoring.py                  # Python MCQ evaluation & pass/fail calculation
├── data/                           # Runtime JSON storage (gitignored)
├── tests/
│   └── test_app.py                 # Offline unit tests & Streamlit AppTest flows
├── docs/                           # Prompt/challenge logs, test report & demo script
├── .streamlit/
│   └── config.toml                 # Light & dark theme configuration
├── .env.example                    # Safe environment-variable template
├── .gitignore
└── requirements.txt
```

---

## Local Setup & Run

1. **Activate your virtual environment** (Windows PowerShell):
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Copy `.env.example` to `.env` and configure your Gemini API key**:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
   Never commit `.env`; `.gitignore` excludes it and Streamlit secrets.
4. **Run the app:**
   ```powershell
   streamlit run app.py
   ```

---

## Running Tests

Run the unit and Streamlit `AppTest` suite (51 tests, offline/mocked):

```powershell
python -m unittest discover -s tests -v
```

---

## Deploying to Streamlit Community Cloud

**Live app:** [LearnMate AI](https://aitutor-learningassistant-fbltjsk6dhkgywddstq7tz.streamlit.app/)

See the full [deployment guide](docs/deployment_guide.md) for repository preparation, secure Secrets configuration, deployment, public URL verification, smoke tests, troubleshooting, and hosting limitations.

## Project documentation

- [Capstone report](CAPSTONE_REPORT.md)
- [Prompt log](docs/prompts_log.md)
- [Challenges log](docs/challenges_log.md)
- [Testing report](docs/testing_report.md)
- [Eight-step demo script](docs/demo_script.md)
- [Deployment guide](docs/deployment_guide.md)
