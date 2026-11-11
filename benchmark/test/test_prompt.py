import os
import json
import fitz  # PyMuPDF
from google import genai

# Client auto-reads GEMINI_API_KEY from env
client = genai.Client()

PDF_PATH = "benchmark/mse1_cof/pdfs/Towards coarse-grained elasticity of single-layer Covalent Organic Frameworks.pdf"  # change this
RESEARCH_PROBLEM = "Design a COF with high thermal stability and a tunable band gap."

doc = fitz.open(PDF_PATH)
paper_text = "".join(page.get_text("text") for page in doc)
doc.close()
print(f"Paper chars: {len(paper_text)}")

prompt = f"""Here is a scientific paper and a research problem.

Research problem:
"{RESEARCH_PROBLEM}"

Extract a schema as a JSON list of field names relevant to solving this problem.
Use lowercase with underscores (snake_case). Example: "thermal_stability", not "Thermal Stability".
Include fields for synthesis conditions, material structure, and properties where they appear in the paper.

Return ONLY valid JSON in this format:
{{"fields": ["field1", "field2", ...]}}
"""

# CLASSIC ENDPOINT — uses client.models.generate_content, not client.interactions.create
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt + "\n\nPaper text:\n" + paper_text[:50000],
)

print("--- RAW OUTPUT ---")
print(response.text)

try:
    cleaned = response.text.strip().replace("```json", "").replace("```", "").strip()
    data = json.loads(cleaned)
    print("--- PARSED ---")
    print(json.dumps(data, indent=2))
    print(f"Field count: {len(data.get('fields', []))}")
except Exception as e:
    print(f"Parse failed: {e}")