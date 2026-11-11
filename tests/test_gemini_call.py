import os
import json
from google import genai

key = os.environ.get("GEMINI_API_KEY", "AQ.Ab8RN6IiXjKdJhmrLJR_YZOHUYFXdpA5b6ojGNT0Dj5sGfu1Uw")
client = genai.Client(api_key=key)

prompt = """Given the following text from a scientific paper, return a JSON list of sections. Each section has a heading and the text that follows it. Preserve order. Do not invent sections.

Text:
1. Introduction
This is the introduction text about materials science.

2. Experimental
This is the experimental synthesis section.
"""

response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=prompt,
    config=dict(response_mime_type="application/json")
)

print("Status: Success")
print("Raw Response:", response.text)
data = json.loads(response.text)
print("Parsed Items:", len(data))
