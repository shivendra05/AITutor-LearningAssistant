# Capstone Project Submission Report — LearnMate AI

## 1. Cover Page
- **Learner Name:** [Your Name]
- **Email ID:** [Your Email]
- **Mobile Number:** [Your Mobile Number]
- **Project Title:** AI Tutor: Build a Personalized Learning Assistant (**LearnMate AI — Class 8 Mathematics Tutor**)

---

## 2. Project Overview
**LearnMate AI** is an AI-powered personalized tutoring web application designed for Class 8 students learning Algebra. Built with Python, Streamlit, and the Google Gemini API (`gemini-3.5-flash-lite`), the application guides learners through five core Algebra topics—**Variables**, **Algebraic Expressions**, **Linear Equations**, **Solving Equations**, and **Algebra Word Problems**—across interactive **Learn**, **Practice**, **Quiz**, and **Progress** modes.

---

## 3. Problem Statement
Students aged 13–15 studying Class 8 Mathematics frequently memorize algebraic formulas or rules without understanding when or how to apply them step by step. In large classrooms or when studying alone at home, learners struggle to get immediate, patient, level-appropriate explanations when they get stuck on a concept like distinguishing variables from coefficients or isolating an unknown in a linear equation. Meanwhile, general-purpose AI chatbots often jump across advanced topics, directly give away final answers instead of teaching, repeat identical practice questions, or lack structured evaluation and progress tracking.

**LearnMate AI** addresses these challenges by providing a focused, curriculum-bounded AI tutor tailored to Class 8 Algebra. Learners personalize their session by name, learning level (`Beginner`, `Intermediate`, `Advanced`), topic, and difficulty (`Easy`, `Medium`, `Hard`). The application separates conceptual tutoring (**Learn Mode**), hint-supported single-question drills (**Practice Mode**), Python-scored 5-question assessments (**Quiz Mode**), and longitudinal strength/weakness analytics (**Progress Mode**). Structured prompts enforce topic boundaries, while Python validation, duplicate prevention, option shuffling, and persistent JSON progress tracking ensure reliable scoring and personalized next-lesson recommendations.

---

## 4. Target Users
- **Primary Users:** Class 8 school students (ages 13–15) learning foundational Algebra.
- **Learner Challenges:** Difficulty understanding abstract symbols (`x`, `y`, `z`), mixing up concepts across Algebra subtopics, hesitation to ask repetitive follow-up questions, and lack of immediate diagnostic feedback on weak areas.

---

## 5. Proposed Solution
LearnMate AI pairs Gemini's natural-language reasoning with deterministic Python application logic:
1. **Strict Topic & Level Scoping:** System prompts constrain explanations and generated questions to the selected Algebra topic and difficulty.
2. **Active Learning Loop:** Students learn concepts via chat, practise one question at a time with optional hints and adaptive difficulty, test mastery with 5-question quizzes, and review weak topics with tailored study recommendations.
3. **Python Guardrails:** Schema validation, option shuffling with `answer_index` preservation, duplicate question detection, and Python-controlled scoring ensure accurate evaluation.

---

## 6. Key Features
- **Student Personalization:** Name, learning level (`Beginner` / `Intermediate` / `Advanced`), topic selector, and difficulty slider (`Easy` / `Medium` / `Hard`).
- **Learn Mode:** Conversational AI tutor with the latest six messages of context, step-by-step explanations, a worked example, a follow-up question, and off-topic redirection.
- **Practice Mode:** One-question-at-a-time MCQ drills with a required first hint, one retry before answer reveal, live **Score / Attempts / Accuracy %** metrics, topic-specific feedback, and optional difficulty progression after three consecutive correct answers.
- **Quiz Mode:** 5-question topic quiz with progress bar, Python-controlled scoring, pass/fail threshold (`60%`), expandable **Question Review**, and automatic **Personalized Learning Recommendation**.
- **Progress Mode:** Strong Areas (`>= 70%`) vs. Needs Practice (`< 70%`), topic accuracy breakdown table, **Quiz History & Improvement Over Time** trend chart, and AI study recommendations.
- **Deduplication & Option Shuffling:** Python compares generated questions against persistent `data/question_history.json` to reduce repeats and shuffles answer choices safely.

---

## 7. Solution Architecture

```mermaid
flowchart TD
    A["Student (Browser UI)"] --> B["Streamlit Web App (app.py)"]
    B --> C{"Selected Mode"}
    C -->|Learn| D["Tutor Module (modules/learning/tutor.py)"]
    C -->|Practice| E["Practice Engine & UI (modules/practice/)"]
    C -->|Quiz| F["Quiz Engine & Results (modules/quiz/)"]
    C -->|Progress| G["Progress Dashboard (modules/learning/progress.py)"]
    D --> H["Core Prompts (core/)"]
    E --> I["Question Generator & Validator (services/ + core/)"]
    F --> I
    G --> J["Recommendation Engine (core/recommendation_engine.py)"]
    H --> K["Gemini Service (services/gemini_service.py)"]
    I --> K
    J --> K
    E --> L["Performance / Question Memory (modules/ + utils/ + data/*.json)"]
    F --> L
    G --> L
```

---

## 8. Tools & Technologies
- **Language & Runtime:** Python 3.14
- **Web Framework & Theme:** Streamlit (`1.68.0`) with `.streamlit/config.toml`
- **AI Model & SDK:** Google Gemini API (`gemini-3.5-flash-lite`) via `google-genai`
- **Data & Config:** `python-dotenv`, `pandas`, local JSON persistence (`data/question_history.json`, `data/quiz_history.json`, `data/performance_history.json`)
- **Testing:** Python `unittest` + `streamlit.testing.v1.AppTest`
- **Hosting Platform:** Streamlit Community Cloud deployment instructions are documented; a public deployment has not been completed from this workspace.

---

## 9. Working Prototype
- **Live Public URL:** Not available yet. Streamlit Community Cloud deployment requires an authenticated Cloud account and the `GEMINI_API_KEY` secret.
- **Demo Walkthrough:**
  Follow the [eight-step demo script](docs/demo_script.md).

---

## 10. Prompts Used

### A. Tutor System Prompt (`core/prompts.py`)
```text
You are LearnMate AI, a friendly Class 8 Mathematics tutor.
Student: {student_name} | Learning level: {level} | Topic: {topic} | Difficulty: {difficulty} | Mode: {mode}
IMPORTANT TOPIC RULES:
1. Teach only the selected topic.
2. Do not introduce unrelated Algebra topics.
3. Keep examples relevant to the selected topic.
4. If the student asks about another topic, gently guide them back to the selected topic.
```

### B. Practice & Quiz Question Generation Prompts (`core/prompts.py`)
- Enforces strict per-topic boundaries (`TOPIC_RULES`), passes up to 10 recently asked questions to avoid repetition, and requires strict JSON output (`question`, 4 `options`, integer `answer_index`, `hint` for Practice, and `explanation`). Equation questions also provide equation/variable verification data as a JSON object for Python substitution checks; retries include corrective verifier feedback.

### C. Learning Recommendation Prompt (`core/prompts.py`)
- Summarizes attempted questions, overall accuracy, strong areas, weak areas, and unattempted topics, requesting structured JSON (`performance_summary`, `recommended_next_lesson`, `reason`, `study_tip`).

### D. Key Development & Debugging Prompts
- Restructuring single-file `app.py` into modular `config/`, `core/`, `modules/`, and `utils/` packages without breaking existing features.
- Adding Python-side option shuffling, duplicate detection, Practice hints/difficulty progression, and persistent JSON progress tracking.
- Diagnosing and fixing transient Gemini `503 UNAVAILABLE` spikes with retry-with-backoff.

---

## 11. Testing Report

### Automated offline scenarios

The final local suite runs 28 unit and Streamlit `AppTest` tests with mocked Gemini responses. It covers correct and incorrect scoring, an unanswered Practice form, hint-first retry behavior, three-correct difficulty progression, repeated-question regeneration, Python equation substitution and retry, common equation notation, safe verification of longer equations, malformed and unsupported verification metadata retries, irrelevant verification metadata on conceptual topics, separate Learn step formatting, Easy/Hard prompt inputs, off-topic/direct-answer tutor rules, one-call five-question quiz output, persistent quiz history/trend, malformed history reporting, and transient Gemini retry.

These are deterministic tests, not live Gemini-quality tests. Full scenario expectations and observed results are in the [testing report](docs/testing_report.md).

---

## 12. Challenges & Solutions
1. **Unpredictable AI JSON formatting (Markdown code fences & malformed fields):**
   - *Solution:* Built `strip_markdown_code_fences()` and strict type/bounds checks in `core/question_validator.py`.
2. **AI repeating questions or placing correct answers at predictable indices:**
   - *Solution:* Added Python-side duplicate comparison (`is_duplicate_question`) with regeneration retries, persistent `data/question_history.json`, and Python option shuffling (`shuffle_question_options`) that remaps `answer_index`.
3. **Similarity threshold false positives on algebra equations:**
   - *Solution:* Adjusted `SequenceMatcher` similarity threshold to `0.94` after testing showed `0.85` could flag distinct equation problems sharing phrasing templates.
4. **Incorrect model-marked algebra answers:**
   - *Solution:* Added bounded AST arithmetic evaluation and substitution checks; invalid marked answers are retried rather than presented.
5. **Deployment credentials and persistence:**
   - *Status:* Cloud Secrets and a deployment URL are not available in this workspace. Community Cloud deployment and public-URL verification remain pending.

---

## 13. Final Outcome
Implemented and locally verified **LearnMate AI** with **Learn**, **Practice**, **Quiz**, and **Progress** modes, five-question batch quizzes, deduplication, option shuffling, Python equation checks, and persistent JSON progress. The offline test suite passes; public Cloud deployment and live Gemini response-quality verification remain pending.

---

## 14. Future Enhancements
- User authentication / multi-student profiles backed by a cloud database (Supabase / Firebase)
- Worked-step grading for open-ended algebraic equations entered as text
- Voice input/output support and downloadable PDF progress summaries
- Expansion to Geometry, Mensuration, and Data Handling for Class 8 Mathematics

---

## 15. Project Demo
- **Public App URL:** Not deployed from this workspace; add the URL after configuring Community Cloud Secrets and publishing the app.
- **Local Run Command:** `streamlit run app.py`
- **Supporting logs:** [Prompt log](docs/prompts_log.md), [challenges log](docs/challenges_log.md), [testing report](docs/testing_report.md), [demo script](docs/demo_script.md)
