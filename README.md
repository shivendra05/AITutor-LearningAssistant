# LearnMate AI — Class 8 Mathematics Tutor

**LearnMate AI** is an interactive, modular **Streamlit + Gemini** tutoring application built for Class 8 Algebra students. It combines step-by-step guided explanations, hint-assisted practice with optional difficulty progression, Python-validated 5-question quizzes, persistent progress tracking, and personalized next-lesson recommendations.

---

## Key Features

- **Learn Mode:** Conversational Class 8 Algebra tutor (`Beginner`, `Intermediate`, `Advanced` levels; `Easy`, `Medium`, `Hard` difficulty) with strict topic boundaries and step-by-step explanations.
- **Practice Mode:** One MCQ at a time with:
  - A required hint before the first attempt and one retry before the answer is revealed
  - Live **Score, Attempts, and Accuracy %** metrics
  - Topic-specific feedback and explanations
  - Optional **Auto-adjust difficulty** (steps up after 3 consecutive correct answers, steps down after 2 mistakes)
- **Quiz Mode:** 5-question multiple-choice assessment with progress tracking, Python-controlled scoring, pass/fail status (`>= 60%`), expandable **Question Review**, and automatic **Personalized Learning Recommendation**.
- **Progress Mode:** Persistent **Strong Areas** (`>= 70%`) vs. **Needs Practice** (`< 70%`), topic breakdown table, **Quiz History & Improvement Over Time** trend chart, and on-demand AI study recommendations.
- **Dashboard:** Overview cards for questions answered, overall accuracy, and topics to revisit.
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
Student profile (name, level, topic, difficulty)
  |
  v
app.py (Streamlit entry point and mode routing)
  |
  v
Mode: Learn | Practice | Quiz | Progress
  |
  +-- Learn --> modules/learning/tutor.py --> Gemini service
  |                                         --> Step-by-step explanation
  |                                             and follow-up question
  |
  +-- Practice --> modules/practice/ --> services/question_generator.py
  |                                      --> Gemini service
  |                                      --> Validate, deduplicate,
  |                                          and shuffle options
  |                                      --> Save accepted questions in
  |                                          data/question_history.json
  |                                      --> One question with hint
  |
  +-- Quiz --> modules/quiz/ --> services/question_generator.py
  |                               --> Five questions, validated
  |                                   and shuffled
  |
  +-- Progress --> modules/learning/progress.py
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

Practice / Quiz answers
  |
  v
Python scoring and feedback
  |
  v
Updated performance history
```
```

---

## Project Structure

```text
AITutor-LearningAssistant/
├── app.py                          # Main Streamlit entry point & mode routing
├── config/
│   └── settings.py                 # App constants, topic list, API key / secrets loader
├── core/
│   ├── prompts.py                  # Topic-bounded prompts for Learn, Practice, Quiz & Advice
│   ├── question_validator.py       # JSON parsing, schema checks, answer substitution & shuffling
│   └── recommendation_engine.py    # Personalized next-lesson recommendation
├── services/
│   ├── gemini_service.py           # Cached Gemini client & transient retry handling
│   └── question_generator.py       # Batch generation, deduplication & option shuffling
├── modules/
│   ├── learning/
│   │   ├── tutor.py                # Learn Mode chat UI & reply generation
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

Run the unit and Streamlit `AppTest` suite (29 tests, offline/mocked):

```powershell
python -m unittest discover -s tests -v
```

---

## Deploying to Streamlit Community Cloud

1. Push the repository to GitHub (`.env` and `data/*.json` are excluded by `.gitignore`).
2. Open [Streamlit Community Cloud](https://share.streamlit.io/), select your repository, branch (`main`), and main file (`app.py`).
3. In **App settings -> Secrets**, add:
   ```toml
   GEMINI_API_KEY = "your_gemini_api_key_here"
   ```
4. Deploy and test **Learn**, **Practice**, **Quiz**, and **Progress** modes at your public URL.

The Cloud app needs `GEMINI_API_KEY` added through its **Secrets** settings. Local JSON histories are suitable for development, but Community Cloud's local filesystem is not durable across restarts; use a hosted database for durable multi-user history. The public URL is not yet available from this workspace; record it after completing the Cloud setup.

## Project documentation

- [Capstone report](CAPSTONE_REPORT.md)
- [Prompt log](docs/prompts_log.md)
- [Challenges log](docs/challenges_log.md)
- [Testing report](docs/testing_report.md)
- [Eight-step demo script](docs/demo_script.md)
