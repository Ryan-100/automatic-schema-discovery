"""
naive_llm.py
Naive LLM baseline for schema field extraction.

For each PDF in a folder:
  1. Extract full text with PyMuPDF.
  2. Send text + research problem to Gemini.
  3. Ask for a JSON list of field names.
  4. Save result to results/naive_llm/<dataset>_run<N>/<paper_id>.json.

Run 3 times per dataset (for stability metrics).
"""

import os
import json
import time
import argparse
from pathlib import Path
import fitz  # PyMuPDF
from google import genai


def extract_pdf_text(pdf_path: Path) -> str:
    doc = fitz.open(pdf_path)
    text = "".join(page.get_text("text") for page in doc)
    doc.close()
    return text


def build_prompt(paper_text: str, research_problem: str) -> str:
    return f"""Here is a scientific paper and a research problem.

Research problem:
"{research_problem}"

Extract a schema as a JSON list of field names relevant to solving this problem.

Use lowercase with underscores for field names. Example: "thermal_stability".

Return ONLY valid JSON in this format:
{{"fields": ["field1", "field2", ...]}}

Paper text:
{paper_text}
"""


def call_model(client, model_name: str, prompt: str, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            return response.text
        except Exception as e:
            print(f"    API error (attempt {attempt + 1}/{retries}): {e}")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("All retries failed.")


def parse_fields(raw_text: str):
    cleaned = raw_text.strip()
    # Strip markdown code fences if present
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        cleaned = cleaned.rsplit("```", 1)[0]
    cleaned = cleaned.strip()
    # Sometimes the model wraps in extra text; find the first { ... }
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start:end + 1]
    data = json.loads(cleaned)
    fields = data.get("fields", [])
    if not isinstance(fields, list):
        raise ValueError(f"'fields' is not a list: {type(fields)}")
    # Normalize: lowercase, strip whitespace, replace spaces with underscores
    normalized = [f.strip().lower().replace(" ", "_") for f in fields if isinstance(f, str)]
    # Deduplicate while preserving order
    seen = set()
    unique = []
    for f in normalized:
        if f and f not in seen:
            seen.add(f)
            unique.append(f)
    return unique


def run_dataset(
    client,
    model_name: str,
    pdf_folder: Path,
    research_problem: str,
    output_folder: Path,
    run_number: int,
    truncate_chars: int = None,
):
    output_folder.mkdir(parents=True, exist_ok=True)
    pdf_files = sorted(pdf_folder.glob("*.pdf"))
    total = len(pdf_files)
    print(f"\n=== Run {run_number} | {pdf_folder.name} | {total} PDFs ===")

    for i, pdf_path in enumerate(pdf_files, 1):
        paper_id = pdf_path.stem
        safe_id = paper_id[:40].rstrip()
        out_file = output_folder / f"{safe_id}.json"
        if out_file.exists():
            print(f"[{i}/{total}] SKIP (already done): {paper_id}")
            continue

        print(f"[{i}/{total}] {paper_id}")
        try:
            text = extract_pdf_text(pdf_path)
            if truncate_chars is not None:
                text = text[:truncate_chars]
            prompt = build_prompt(text, research_problem)
            raw = call_model(client, model_name, prompt)
            fields = parse_fields(raw)
            record = {
                "paper_id": paper_id,
                "research_problem": research_problem,
                "model": model_name,
                "run_number": run_number,
                "fields": fields,
                "field_count": len(fields),
                "raw_output": raw,
            }
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(record, f, indent=2, ensure_ascii=False)
            print(f"    → {len(fields)} fields")
        except Exception as e:
            print(f"    FAILED: {e}")
            # Save failure record so we know which paper needs manual rerun
            fail_file = output_folder / f"{safe_id}.failed.json"
            with open(fail_file, "w", encoding="utf-8") as f:
                json.dump({"paper_id": paper_id, "error": str(e)}, f, indent=2)
        time.sleep(2)  # Be gentle on free-tier rate limits


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=["mse1", "mse2", "both"], default="both")
    parser.add_argument("--run", type=int, default=1, help="Run number (1, 2, or 3)")
    parser.add_argument("--model", default="gemini-3.5-flash-lite")
    args = parser.parse_args()

    client = genai.Client(api_key='AQ.Ab8RN6Klr1IQdOa6PTytvOD4Q03UU2BOoara4a5ftemO57Zi_A')

    jobs = []
    if args.dataset in ("mse1", "both"):
        jobs.append({
            "pdf_folder": Path("benchmark/mse1_cof/pdfs"),
            "research_problem": "Design a COF with high thermal stability and a tunable band gap.",
            "output_folder": Path(f"benchmark/results/naive_llm/mse1_run{args.run}"),
        })
    if args.dataset in ("mse2", "both"):
        jobs.append({
            "pdf_folder": Path("benchmark/mse2_catalysis/pdfs"),
            "research_problem": "Identify how zeolite catalyst structure affects conversion and selectivity.",
            "output_folder": Path(f"benchmark/results/naive_llm/mse2_run{args.run}"),
        })

    for job in jobs:
        run_dataset(
            client=client,
            model_name=args.model,
            pdf_folder=job["pdf_folder"],
            research_problem=job["research_problem"],
            output_folder=job["output_folder"],
            run_number=args.run,
            truncate_chars=None,  # full paper
        )


if __name__ == "__main__":
    main()