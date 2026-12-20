
import re
import os
import json
import streamlit as st
from dotenv import load_dotenv
from google import genai

# ==========================================
# 1. CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="LearnMate AI",
    page_icon="📚",
    layout="wide"
)

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    st.error("Gemini API key not found. Check your .env file.")
    st.stop()

client = genai.Client(api_key=api_key)

MODEL_NAME = "gemini-3.5-flash-lite"
PASS_PERCENTAGE = 60
QUIZ_LENGTH = 5


# ==========================================
# 2. SESSION STATE
# ==========================================

defaults = {
    "messages": [],
    "student_name": "",
    "quiz_questions": [],
    "quiz_index": 0,
    "quiz_score": 0,
    "quiz_feedback": None,
    "quiz_complete": False,
    "quiz_started": False,
    "quiz_topic": None,
    "quiz_results": [],
    "practice_question": None,
    "practice_feedback": None,
    "practice_score": 0,
    "practice_attempts": 0,
    "practice_topic": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


def reset_quiz():
    st.session_state.quiz_questions = []
    st.session_state.quiz_index = 0
    st.session_state.quiz_score = 0
    st.session_state.quiz_feedback = None
    st.session_state.quiz_complete = False
    st.session_state.quiz_started = False
    st.session_state.quiz_topic = None
    st.session_state.quiz_results = []

# ==========================================
# PRACTICE RESET
# ==========================================

def reset_practice():

    st.session_state.practice_question = None
    st.session_state.practice_feedback = None
    st.session_state.practice_score = 0
    st.session_state.practice_attempts = 0
    st.session_state.practice_topic = None

# ==========================================
# PRACTICE ANSWER EVALUATION
# ==========================================

def evaluate_practice_answer(selected_index):

    question = st.session_state.practice_question

    correct_index = question["answer_index"]

    is_correct = selected_index == correct_index

    st.session_state.practice_attempts += 1

    if is_correct:
        st.session_state.practice_score += 1

    st.session_state.practice_feedback = {
        "is_correct": is_correct,
        "correct_answer": question["options"][correct_index],
        "explanation": question["explanation"]
    }    

# ==========================================
# GENERATE PRACTICE QUESTION
# ==========================================

def generate_practice_question():

    
    topic_rules = {
       "Variables": """
Generate questions ONLY about variables.

Focus on:
- Meaning of a variable.
- Identifying variables in simple examples.
- Why letters such as x, y and z are used.
- Understanding that variables represent unknown
  or changing values.

STRICT RULES:
- Do not use algebraic expressions such as 5x + 3.
- Do not ask about coefficients or constants.
- Do not ask students to simplify expressions.
- Do not ask students to solve equations.

Questions must directly test the concept of variables.
""",

        "Algebraic Expressions": """
        Test only algebraic expressions, terms, coefficients,
        constants, and identifying like and unlike terms.
        Do NOT ask students to solve equations.
        """,

        "Linear Equations": """
        Test only the structure and identification of linear equations.
        Do NOT ask students to solve equations.
        """,

        "Solving Equations": """
        Test only solving equations step by step and finding
        unknown values using equality.
        """,

        "Algebra Word Problems": """
        Test only word problems involving algebra.
        """
    }

    prompt = f"""
    You are a Class 8 Mathematics tutor.

    Generate exactly ONE multiple-choice question.

    SELECTED TOPIC: {topic}

    TOPIC BOUNDARIES:
    {topic_rules[topic]}

    Difficulty: {difficulty}
    Learning level: {level}

    Requirements:
    1. The question must strictly test the selected topic.
    2. Do not mix topics.
    3. Provide exactly four options.
    4. Only one option must be correct.
    5. Include a mathematically accurate explanation.
    6. Make the question appropriate for the learning level.
    7. Return valid JSON only.
    8. The question must directly test the selected topic,
   not merely mention it.
    9. Avoid using examples from other Algebra topics.
    10. Follow the topic boundaries exactly.

    JSON structure:
    {{
        "question": "Question text",
        "options": ["A", "B", "C", "D"],
        "answer_index": 0,
        "explanation": "Explanation"
    }}
    """

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    raw = (response.text or "").strip()

    raw = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw,
        flags=re.IGNORECASE
    ).strip()

    data = json.loads(raw)

    if (
        not isinstance(data.get("question"), str)
        or not isinstance(data.get("options"), list)
        or len(data["options"]) != 4
        or not all(isinstance(option, str) for option in data["options"])
        or not isinstance(data.get("answer_index"), int)
        or isinstance(data["answer_index"], bool)
        or data["answer_index"] not in range(4)
        or not isinstance(data.get("explanation"), str)
    ):
        raise ValueError("Invalid practice question format.")

    return data

# ==========================================
# PRACTICE MODE INTERFACE
# ==========================================

def run_practice():

    st.subheader("✍️ Practice Mode")

    # Start a new practice session
    if st.session_state.practice_topic != topic:

        reset_practice()
        st.session_state.practice_topic = topic

    if st.session_state.practice_question is None:

        st.info(
            f"Topic: {topic} | Difficulty: {difficulty}"
        )

        if st.button("Generate Practice Question",
                     type="primary"):

            with st.spinner("Preparing your question..."):

                try:
                    question = generate_practice_question()

                    st.session_state.practice_question = question

                    st.rerun()

                except Exception as e:
                    st.error(f"Question generation failed: {e}")

        return

    question = st.session_state.practice_question

    st.markdown(f"### {question['question']}")

    # Answer selection
    if st.session_state.practice_feedback is None:

        with st.form("practice_answer_form"):

            selected = st.radio(
                "Choose your answer:",
                range(len(question["options"])),
                format_func=lambda i: question["options"][i],
                index=None
            )

            submitted = st.form_submit_button(
                "Check Answer",
                type="primary"
            )

            if submitted:

                if selected is None:
                    st.warning("Please select an answer.")
                else:
                    evaluate_practice_answer(selected)
                    st.rerun()

    else:

        feedback = st.session_state.practice_feedback

        if feedback["is_correct"]:
            st.success("Correct! Excellent work!")
        else:
            st.error("Not quite right. Keep learning!")

        st.write(
            "**Correct answer:**",
            feedback["correct_answer"]
        )

        st.info(feedback["explanation"])

        st.metric(
            "Practice Score",
            st.session_state.practice_score
        )

        if st.button("Next Question", type="primary"):

            st.session_state.practice_question = None
            st.session_state.practice_feedback = None

            st.rerun()


# ==========================================
# 3. TOPICS
# ==========================================

topics = [
    "Variables",
    "Algebraic Expressions",
    "Linear Equations",
    "Solving Equations",
    "Algebra Word Problems"
]


# ==========================================
# 4. SIDEBAR
# ==========================================

st.sidebar.title("📚 LearnMate AI")
st.sidebar.subheader("Student Profile")

student_name = st.sidebar.text_input(
    "Your name",
    value=st.session_state.student_name
)

st.session_state.student_name = student_name

level = st.sidebar.selectbox(
    "Learning level",
    ["Beginner", "Intermediate", "Advanced"]
)

topic = st.sidebar.selectbox(
    "Choose an Algebra topic",
    topics,
    key="selected_topic"
)

# ==========================================
# TOPIC CONSISTENCY
# ==========================================

if "previous_topic" not in st.session_state:
    st.session_state.previous_topic = topic

if st.session_state.previous_topic != topic:

    reset_quiz()
    reset_practice()
    
    st.session_state.messages = []

    st.session_state.previous_topic = topic

    st.info(
        f"Your learning topic has changed to {topic}. "
        "Let's start learning this topic!"
    )

mode = st.sidebar.radio(
    "Learning mode",
    ["Learn", "Practice", "Quiz"]
)

difficulty = st.sidebar.select_slider(
    "Difficulty",
    options=["Easy", "Medium", "Hard"],
    value="Easy"
)

if st.sidebar.button("Clear conversation"):
    st.session_state.messages = []
    reset_quiz()
    reset_practice()
    st.rerun()


# ==========================================
# 5. GENERATE QUIZ USING GEMINI
# ==========================================

def generate_quiz():
    topic_rules = {
    "Variables": """
    Test only the meaning and identification of variables.
    Focus on letters representing unknown or changing values.
    Do not ask about algebraic expressions, coefficients,
    constants, simplification or solving equations.
    """,

    "Algebraic Expressions": """
    Test only algebraic expressions, terms, coefficients,
    constants, and like and unlike terms.
    Do not ask students to solve equations.
    """,

    "Linear Equations": """
    Test only identifying linear equations and understanding
    their structure.
    Do not ask students to solve equations.
    """,

    "Solving Equations": """
    Test only solving equations step by step.
    Focus on finding unknown values using equality.
    """,

    "Algebra Word Problems": """
    Test only word problems involving algebra.
    """
    }


    prompt = f"""
You are a Class 8 Mathematics quiz generator.

Create exactly 5 multiple-choice questions.

SELECTED TOPIC: {topic}

TOPIC BOUNDARIES:
{topic_rules[topic]}
Difficulty: {difficulty}
Learning level: {level}

Requirements:
1. Every question MUST belong strictly to the selected topic.
2. Do not include questions from other Algebra topics.
3. Match the selected learning level and difficulty.
4. Each question must have exactly 4 options.
5. Only one option must be correct.
6. Questions must be mathematically accurate.
7. Use different questions.
8. Provide a clear explanation.
9. Answer index must be between 0 and 3.
10. Do not reveal the correct answer in the question text.
11. Every question must directly test the selected topic.
12. Never generate questions from neighbouring topics.
13. Follow the TOPIC BOUNDARIES strictly.

Return ONLY valid JSON in this exact structure:

{{
  "questions": [
    {{
      "question": "Question text",
      "options": [
        "Option A",
        "Option B",
        "Option C",
        "Option D"
      ],
      "answer_index": 0,
      "explanation": "Explanation of the correct answer"
    }}
  ]
}}

Generate exactly 5 questions.
Do not include Markdown or code fences.
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    raw = (response.text or "").strip()

    # Remove optional Markdown code fences
    raw = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw,
        flags=re.IGNORECASE
    ).strip()

    data = json.loads(raw)

    questions = data.get("questions", [])

    if len(questions) != QUIZ_LENGTH:
        raise ValueError("Gemini did not generate exactly 5 questions.")

    # Validate every question before starting the quiz
    for q in questions:

        if not isinstance(q.get("question"), str):
            raise ValueError("Invalid question format.")

        if not isinstance(q.get("options"), list):
            raise ValueError("Invalid options format.")

        if len(q["options"]) != 4:
            raise ValueError("Every question must have 4 options.")

        if not all(isinstance(option, str) for option in q["options"]):
            raise ValueError("Invalid answer option.")

        answer_index = q.get("answer_index")

        if (
            not isinstance(answer_index, int)
            or isinstance(answer_index, bool)
            or answer_index not in range(4)
        ):
            raise ValueError("Invalid correct answer index.")

        if not isinstance(q.get("explanation"), str):
            raise ValueError("Invalid explanation.")

    return questions


# ==========================================
# 6. PYTHON-CONTROLLED ANSWER EVALUATION
# ==========================================

def evaluate_answer(selected_index):

    index = st.session_state.quiz_index

    question = st.session_state.quiz_questions[index]

    correct_index = question["answer_index"]

    is_correct = selected_index == correct_index

    # Python calculates the score
    if is_correct:
        st.session_state.quiz_score += 1

    st.session_state.quiz_results.append({
        "question": question["question"],
        "selected_index": selected_index,
        "correct_index": correct_index,
        "is_correct": is_correct
    })

    st.session_state.quiz_feedback = {
        "is_correct": is_correct,
        "correct_answer": question["options"][correct_index],
        "explanation": question["explanation"]
    }


# ==========================================
# 7. QUIZ RESULT UI
# ==========================================

def render_quiz_result():

    correct = st.session_state.quiz_score
    total = QUIZ_LENGTH

    incorrect = total - correct

    percentage = (correct / total) * 100

    passed = percentage >= PASS_PERCENTAGE

    st.divider()

    st.subheader("🏆 Quiz Results")

    if passed:
        st.success("🎉 PASSED – Excellent work!")
    else:
        st.error("❌ NOT PASSED – Keep practising!")

    # Main score
    st.markdown(
        "<h1 style='text-align:center;'>"
        f"{correct}/{total}"
        "</h1>",
        unsafe_allow_html=True
    )

    st.caption("FINAL QUIZ SCORE")

    st.progress(percentage / 100)

    st.markdown(
        f"<p style='text-align:center;'>{percentage:.0f}% achieved</p>",
        unsafe_allow_html=True
    )

    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "✅ Correct Answers",
            correct
        )

    with col2:
        st.metric(
            "❌ Incorrect Answers",
            incorrect
        )

    st.caption(
        f"Passing criteria: {PASS_PERCENTAGE}%"
    )

    st.divider()

    st.subheader("📘 Performance Feedback")

    if percentage == 100:
        st.success(
            f"Outstanding, {student_name}! "
            "You answered every question correctly."
        )

    elif passed:
        st.info(
            f"Well done, {student_name}! "
            "You passed the quiz. Keep improving."
        )

    else:
        st.warning(
            f"Good effort, {student_name}! "
            "Review the explanations and practise again."
        )

    st.subheader("Question Review")

    for i, result in enumerate(
        st.session_state.quiz_results
    ):

        with st.expander(
            f"Question {i + 1} - "
            f"{'Correct ✅' if result['is_correct'] else 'Incorrect ❌'}"
        ):

            st.write(result["question"])

            question_data = st.session_state.quiz_questions[i]

            st.write(
                "**Your answer:**",
                question_data["options"][
                    result["selected_index"]
                ]
            )

            st.write(
                "**Correct answer:**",
                question_data["options"][
                    result["correct_index"]
                ]
            )

            st.write(
                "**Explanation:**",
                question_data["explanation"]
            )

    st.divider()

    if st.button("🔄 Start New Quiz", type="primary"):

        reset_quiz()
        st.rerun()


# ==========================================
# 8. QUIZ INTERFACE
# ==========================================

def run_quiz():
        # Check whether the selected topic has changed
    if (
        st.session_state.quiz_started
        and not st.session_state.quiz_complete
        and st.session_state.quiz_topic != topic
    ):
        st.warning(
            f"Your active quiz is for "
            f"{st.session_state.quiz_topic}."
        )

        if st.button("Restart quiz with new topic"):
            reset_quiz()
            st.rerun()

        return

    st.subheader("📝 Mathematics Quiz")

    # Start quiz
    if not st.session_state.quiz_started:

        st.info(
            f"Topic: {topic} | "
            f"Difficulty: {difficulty} | "
            f"Questions: {QUIZ_LENGTH}"
        )

        if st.button(
            "🚀 Start Quiz",
            type="primary"
        ):

            if not (student_name or "").strip():
                st.warning("Please enter your name.")
                return

            with st.spinner(
                "Gemini is preparing your quiz..."
            ):

                try:

                    questions = generate_quiz()

                    st.session_state.quiz_questions = questions
                    st.session_state.quiz_index = 0
                    st.session_state.quiz_score = 0
                    st.session_state.quiz_feedback = None
                    st.session_state.quiz_complete = False
                    st.session_state.quiz_started = True
                    st.session_state.quiz_topic = topic
                    st.session_state.quiz_results = []

                    st.rerun()

                except Exception as e:

                    st.error(
                        f"Could not generate quiz: {e}"
                    )

        return

    # Completed quiz
    if st.session_state.quiz_complete:
        render_quiz_result()
        return

    index = st.session_state.quiz_index

    total = QUIZ_LENGTH

    question = st.session_state.quiz_questions[index]

    # Progress information
    st.progress((index + 1) / total)

    st.caption(
        f"Question {index + 1} of {total}"
    )

    st.markdown(
        f"### {question['question']}"
    )

    # Display answer feedback
    if st.session_state.quiz_feedback is None:

        with st.form(
            key=f"quiz_form_{index}"
        ):

            selected_option = st.radio(
                "Choose your answer:",
                question["options"],
                index=None
            )

            submitted = st.form_submit_button(
                "Submit Answer",
                type="primary"
            )

            if submitted:

                if selected_option is None:

                    st.warning(
                        "Please select an answer first."
                    )

                else:

                    selected_index = question[
                        "options"
                    ].index(selected_option)

                    evaluate_answer(selected_index)

                    st.rerun()

    else:

        feedback = st.session_state.quiz_feedback

        if feedback["is_correct"]:

            st.success("✅ Correct answer!")

        else:

            st.error("❌ Incorrect answer.")

        st.markdown(
            f"**Correct answer:** "
            f"{feedback['correct_answer']}"
        )

        st.info(
            f"**Explanation:** "
            f"{feedback['explanation']}"
        )

        st.caption(
            f"Current Score: "
            f"{st.session_state.quiz_score}/{total}"
        )

        if st.button(
            "Next Question →",
            type="primary"
        ):

            if index + 1 < total:

                st.session_state.quiz_index += 1
                st.session_state.quiz_feedback = None

            else:

                st.session_state.quiz_complete = True

            st.rerun()


# ==========================================
# 9. GENERAL TUTOR RESPONSE
# ==========================================


def generate_tutor_response():

    instructions = {
        "Learn": """
        Explain concepts in simple language.
        Break explanations into small steps.
        Include examples and explain each step.
        Check the student's understanding.
        """,

        "Practice": """
        Give practice exercises.
        Ask one question at a time.
        Let the student attempt the answer.
        Give hints before revealing the solution.
        Explain mistakes constructively.
        """
    }

    prompt = f"""
    You are LearnMate AI, a friendly Class 8 Mathematics tutor.

    Student: {student_name}
    Learning level: {level}
    Topic: {topic}
    Difficulty: {difficulty}
    Mode: {mode}

    Instructions:
    {instructions[mode]}

    IMPORTANT TOPIC RULES:
    1. Teach only the selected topic.
    2. Do not introduce unrelated Algebra topics.
    3. Keep examples relevant to the selected topic.
    4. If the student asks about another topic,
       gently guide them back to the selected topic.

    General rules:
    - Use simple language.
    - Explain mathematics step by step.
    - Be encouraging and patient.
    - Use Class 8 appropriate examples.

    CONVERSATION HISTORY:
    """

    for message in st.session_state.messages:

        role = (
            "Student"
            if message["role"] == "user"
            else "Tutor"
        )

        prompt += f"\n{role}: {message['content']}\n"

    prompt += "\nTutor:"

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    return response.text



# ==========================================
# 10. MAIN PAGE
# ==========================================

st.title("📚 LearnMate AI")

st.subheader(
    "Your Personal Class 8 Mathematics Tutor"
)

st.write(
    "Learn Algebra step by step with explanations, "
    "practice questions and quizzes."
)

st.divider()

col1, col2, col3 = st.columns(3)

col1.metric("Subject", "Mathematics")
col2.metric("Topic", topic)
col3.metric("Mode", mode)

st.divider()


# ==========================================
# 11. LEARNING MODE ROUTING
# ==========================================

# ==========================================
# 11. LEARNING MODE ROUTING
# ==========================================

if mode == "Quiz":

    st.info(
        "📝 Quiz Mode: Complete five questions "
        "and receive your calculated results."
    )

    run_quiz()


elif mode == "Practice":

    st.info(
        "✍️ Practice Mode: Solve one question "
        "at a time and receive instant feedback."
    )

    run_practice()


else:

    st.info(
        "📖 Learn Mode: Understand concepts "
        "through simple explanations."
    )

    st.subheader("Your Learning Conversation")

    # Display previous messages
    for message in st.session_state.messages:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Student question
    question = st.chat_input(
        "Ask your mathematics question here..."
    )

    if question:

        if not (student_name or "").strip():

            st.warning(
                "Please enter your name in the sidebar."
            )

        else:

            st.session_state.messages.append({
                "role": "user",
                "content": question
            })

            with st.chat_message("user"):
                st.markdown(question)

            with st.chat_message("assistant"):

                with st.spinner(
                    "LearnMate AI is thinking..."
                ):

                    try:

                        response = generate_tutor_response()

                        st.markdown(response)

                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": response
                        })

                    except Exception as e:

                        st.error(
                            f"Gemini connection error: {e}"
                        )


# ==========================================
# 12. FOOTER
# ==========================================

st.divider()

st.caption(
    "LearnMate AI | Class 8 Mathematics – Algebra | "
    "Capstone Project"
)
