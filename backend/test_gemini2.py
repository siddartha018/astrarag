import os
from google import genai

api_key = "AIzaSyC9barZlT1xMq-CPkVdGnRRzYm_DBoRJUc"
print("Testing with NEW API Key...")

try:
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3-flash-preview",
        contents="Hello!"
    )
    print("SUCCESS! Response:", response.text)
except Exception as e:
    print("ERROR:", e)
