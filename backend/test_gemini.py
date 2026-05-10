import os
from google import genai

api_key = "AIzaSyDSBH2Ow_Z9AP3YoQW7vjzgl_vha3fbkqE"
print("Testing with API Key:", api_key)

try:
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3-flash-preview",
        contents="Hello!"
    )
    print("SUCCESS! Response:", response.text)
except Exception as e:
    print("ERROR:", e)
