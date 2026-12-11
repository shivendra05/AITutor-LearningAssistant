
from services.gemini_service import generate_content

response = generate_content(
    "Explain what a variable is in Class 8 algebra in simple language."
)
print("\nGemini response:\n")
print(response)
