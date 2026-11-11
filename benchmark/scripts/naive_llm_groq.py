
"""
naive_llm.py
Naive LLM baseline for schema field extraction using Groq.

For each PDF:
  1. Extract full text with PyMuPDF.
  2. Send full text + research problem to Groq.
  3. Ask for JSON field names.
  4. Save results in benchmark/results/naive_llm/<dataset>_run<N>/.

IMPORTANT:
Gemini and Groq are different providers/models.
Do not treat their results as repeated runs of the same model.
"""

import os
import json
import time
import argparse
from pathlib import Path

import fitz  # PyMuPDF
from groq import Groq


DEFAULT_MODEL = "openai/gpt-oss-20b"


def extract_pdf_text(pdf_path: Path) -> str:
    with fitz.open(pdf_path) as doc:
        return "".join(page.get_text("text") for page in doc)


def build_prompt(paper_text: str, research_problem: str) -> str:
    return f"""Here is a scientific paper and a research problem.

Research problem:
"{research_problem}"

Extract a schema as a JSON list of field names relevant to solving this problem.

Use lowercase with underscores for field names.
Example: "thermal_stability".

Return ONLY valid JSON in this format:
{{"fields": ["field1", "field2"]}}

Paper text:
{paper_text}
"""


def call_model(
    client,
    model_name: str,
    prompt: str,
    retries: int = 3,
) -> str:
    for attempt in range(retries):
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
            )

            content = response.choices[0].message.content
            if not content:
                raise ValueError("Model returned empty content.")

            return content

        except Exception as e:
            print(
                f"    API error (attempt {attempt + 1}/{retries}): {e}"
            )

            if attempt == retries - 1:
                break

            # Respect the server's retry hint when available.
            wait_seconds = 10 * (attempt + 1)
            response_obj = getattr(e, "response", None)

            if response_obj is not None:
                headers = getattr(response_obj, "headers", {})
                retry_after = headers.get("retry-after")

                if retry_after:
                    try:
                        wait_seconds = max(
                            wait_seconds, float(retry_after)
                        )
                    except (TypeError, ValueError):
                        pass

            print(f"    Waiting {wait_seconds:.0f} seconds...")
            time.sleep(wait_seconds)

    raise RuntimeError("All API retries failed.")


def parse_fields(raw_text: str):
    cleaned = raw_text.strip()

    # Strip Markdown code fences.
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        cleaned = cleaned.rsplit("```", 1)[0]

    cleaned = cleaned.strip()

    # Extract the JSON object if extra text is present.
    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start != -1 and end != -1:
        cleaned = cleaned[start:end + 1]

    data = json.loads(cleaned)
    fields = data.get("fields", [])

    if not isinstance(fields, list):
        raise ValueError("'fields' must be a list.")

    normalized = [
        f.strip().lower().replace(" ", "_")
        for f in fields
        if isinstance(f, str)
    ]

    # Deduplicate while preserving order.
    unique = []
    seen = set()

    for field in normalized:
        if field and field not in seen:
            seen.add(field)
            unique.append(field)

    return unique


def run_dataset(
    client,
    model_name: str,
    pdf_folder: Path,
    research_problem: str,
    output_folder: Path,
    run_number: int,
    truncate_chars=None,
):
    output_folder.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(pdf_folder.glob("*.pdf"))
    total = len(pdf_files)

    print(
        f"\n=== Groq Run {run_number} | "
        f"{pdf_folder.name} | {total} PDFs ==="
    )

    for i, pdf_path in enumerate(pdf_files, 1):
        paper_id = pdf_path.stem

        # Keep the existing filename convention so previously
        # completed Run 2 papers can be skipped when resuming.
        safe_id = paper_id[:40].rstrip()
        out_file = output_folder / f"{safe_id}.json"
        fail_file = output_folder / f"{safe_id}.failed.json"

        if out_file.exists():
            try:
                existing = json.loads(
                    out_file.read_text(encoding="utf-8")
                )

                if (
                    existing.get("paper_id") == paper_id
                    and isinstance(existing.get("fields"), list)
                    and existing.get("run_number") == run_number
                ):
                    print(
                        f"[{i}/{total}] SKIP (already done): {paper_id}"
                    )
                    continue

                print(
                    "    Existing output is invalid or belongs to "
                    "another paper; will retry."
                )

            except (OSError, json.JSONDecodeError):
                print("    Existing output is unreadable; will retry.")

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
                "provider": "groq",
                "model": model_name,
                "run_number": run_number,
                "fields": fields,
                "field_count": len(fields),
                "raw_output": raw,
            }

            # Write to a temporary file first, then replace output.
            temp_file = output_folder / f"{safe_id}.tmp"
            temp_file.write_text(
                json.dumps(record, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temp_file, out_file)

            # Remove an old failure marker after success.
            if fail_file.exists():
                fail_file.unlink()

            print(f"    -> {len(fields)} fields")

        except Exception as e:
            print(f"    FAILED: {e}")

            failure_record = {
                "paper_id": paper_id,
                "provider": "groq",
                "model": model_name,
                "run_number": run_number,
                "error": str(e),
            }

            try:
                fail_file.write_text(
                    json.dumps(
                        failure_record,
                        indent=2,
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )
            except OSError as save_error:
                print(
                    f"    Could not save failure record: {save_error}"
                )

        # Small pause between papers.
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dataset",
        choices=["mse1", "mse2", "both"],
        default="both",
    )
    parser.add_argument(
        "--run",
        type=int,
        choices=[1, 2, 3],
        default=1,
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help="Groq model ID available to your account.",
    )

    args = parser.parse_args()

    if not os.environ.get("GROQ_API_KEY"):
        raise SystemExit(
            "GROQ_API_KEY is missing. Set it in PowerShell first."
        )

    client = Groq()

    jobs = []

    if args.dataset in ("mse1", "both"):
        jobs.append({
            "pdf_folder": Path("benchmark/mse1_cof/pdfs"),
            "research_problem": (
                "Design a COF with high thermal stability "
                "and a tunable band gap."
            ),
            "output_folder": Path(
                f"benchmark/results/naive_llm/mse1_run{args.run}"
            ),
        })

    if args.dataset in ("mse2", "both"):
        jobs.append({
            "pdf_folder": Path("benchmark/mse2_catalysis/pdfs"),
            "research_problem": (
                "Identify how zeolite catalyst structure affects "
                "conversion and selectivity."
            ),
            "output_folder": Path(
                f"benchmark/results/naive_llm/mse2_run{args.run}"
            ),
        })

    for job in jobs:
        run_dataset(
            client=client,
            model_name=args.model,
            pdf_folder=job["pdf_folder"],
            research_problem=job["research_problem"],
            output_folder=job["output_folder"],
            run_number=args.run,
            truncate_chars=None,
        )


if __name__ == "__main__":
    main()
