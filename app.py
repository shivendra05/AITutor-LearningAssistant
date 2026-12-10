import streamlit as st

st.set_page_config(
    page_title="LearnMate AI",
    page_icon="🎓",
    layout="wide"
)

st.title("🎓 LearnMate AI")
st.subheader("Your Personal AI Learning Assistant")

st.write(
    "Welcome to LearnMate AI! "
    "Learn smarter with your personalized AI tutor."
)

st.divider()

st.header("Student Profile")

name = st.text_input("Enter your name")

subject = st.selectbox(
    "Select your subject",
    ["Python", "JavaScript", "Data Science", "Mathematics"]
)

level = st.selectbox(
    "Select your learning level",
    ["Beginner", "Intermediate", "Advanced"]
)

if st.button("Start Learning"):
    if name.strip():
        st.success(f"Welcome {name}!")
        st.write(f"Subject: {subject}")
        st.write(f"Learning Level: {level}")
    else:
        st.warning("Please enter your name.")