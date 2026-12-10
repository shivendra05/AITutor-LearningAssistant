
import streamlit as st

st.set_page_config(
    page_title="LearnMate AI",
    page_icon="📚",
    layout="wide"
)

# Session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "student_name" not in st.session_state:
    st.session_state.student_name = ""

# Topics
topics = [
    "Variables",
    "Algebraic Expressions",
    "Linear Equations",
    "Solving Equations",
    "Algebra Word Problems"
]

# Sidebar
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
    topics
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
    st.rerun()

# Main page
st.title("📚 LearnMate AI")
st.subheader("Your Personal Class 8 Mathematics Tutor")

st.write(
    "Learn Algebra step by step with explanations, "
    "practice questions and quizzes."
)

st.divider()

# Selected learning information
col1, col2, col3 = st.columns(3)

col1.metric("Subject", "Mathematics")
col2.metric("Topic", topic)
col3.metric("Mode", mode)

st.divider()

# Mode descriptions
if mode == "Learn":
    st.info(
        "📖 Learn Mode: Understand concepts through "
        "simple explanations and worked examples."
    )
elif mode == "Practice":
    st.info(
        "✍️ Practice Mode: Solve questions and receive "
        "hints when you need help."
    )
else:
    st.info(
        "📝 Quiz Mode: Test your understanding with "
        "questions and feedback."
    )

# Chat history
st.subheader("Your Learning Conversation")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Student question
question = st.chat_input(
    "Ask your mathematics question here..."
)

if question:
    if not student_name.strip():
        st.warning("Please enter your name in the sidebar.")
    else:
        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):
            st.markdown(question)

        response = (
            "Your question has been received! "
            "The AI connection will be added on Day 2. "
            "For now, your learning interface is ready."
        )

        with st.chat_message("assistant"):
            st.markdown(response)

        st.session_state.messages.append({
            "role": "assistant",
            "content": response
        })

st.divider()

st.caption(
    "LearnMate AI | Class 8 Mathematics – Algebra | "
    "Capstone Project"
)
