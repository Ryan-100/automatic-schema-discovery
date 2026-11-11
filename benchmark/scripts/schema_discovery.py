"""Generate one research-question-specific schema from a whole PDF corpus via Orion.

Place this file at benchmark/scripts/schema_discovery.py in the Research project.
The API key must be supplied through the ORION_API_KEY environment variable.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF


BASE_URL = "https://api.orion.cmkl.ai/v1"
MAX_OUTPUT_TOKENS = 8192
SAFETY_TOKENS = 10_000

MODEL_INFO = {
    "Mango 1.5-9B": {"context": 262_144, "input_per_million": 1.0, "output_per_million": 8.0},
    "Qwen 3.8-27B": {"context": 262_144, "input_per_million": 2.0, "output_per_million": 16.0},
    "Qwen 3.8-Flash-Next": {"context": 262_144, "input_per_million": 3.0, "output_per_million": 16.0},
    "Qwen 3.8-27B-NVFP4": {"context": 200_000, "input_per_million": 3.0, "output_per_million": 18.0},
}

RESEARCH_QUESTIONS = {
    "mse1": "Design a COF with high thermal stability and a tunable band gap.",
    "mse2": "Identify how zeolite catalyst structure affects conversion and selectivity.",
}


def extract_pdf_text(pdf_path: Path) -> str:
    """Extract text from every page; images/scanned pages need OCR separately."""
    chunks: list[str] = []
    with fitz.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            page_text = page.get_text("text").strip()
            if page_text:
                chunks.append(f"[Page {page_number}]\n{page_text}")
    return "\n\n".join(chunks)


def build_prompt(dataset: str, papers: list[dict[str, str]]) -> str:
    paper_contexts = []
    for index, paper in enumerate(papers, start=1):
        paper_contexts.append(
            f"<paper id=\"paper_{index}\" title=\"{paper['title']}\">\n"
            f"{paper['text']}\n</paper>"
        )

    return f"""You are discovering a reusable relational schema for a scientific paper collection.

Research question:
{RESEARCH_QUESTIONS[dataset]}

Input unit: the complete set of papers below. Produce ONE common schema for the corpus,
not a separate schema for each paper. The schema should support comparing reported
experimental results across papers in relation to the research question.

Schema design requirements:
- Infer domain-specific tables and columns from the papers; do not copy a fixed field list.
- Include a Paper table for source-paper identity and an Evidence table for traceability.
- Represent scientific entities, experimental setups/conditions, and reported measurements
  in tables that preserve their relationships and allow multiple results per experiment.
- Give every table a primary key. Use integer keys unless the papers require a natural key.
- Use primitive types: integer, real, text, or boolean. Use type "reference" for a foreign
  key and provide its target as "TableName.primary_key".
- Put repeated or nested records in child tables linked by references; do not use list-valued
  columns or hide several measurements in one text field.
- For each column, include a short description. Add a unit where the field is a quantity.
- Distinguish reported facts from values that could merely be calculated. Do not invent
  fields or relationships unsupported by the collection or research question.
- Do not extract the papers' actual data values; return the schema only.

Return ONLY valid JSON in this format:
{{
  "tables": {{
    "TableName": {{
      "description": "What one row represents",
      "primary_key": {{"name": "table_id", "type": "integer"}},
      "columns": {{
        "column_name": {{
          "type": "text",
          "description": "Meaning of this column"
        }},
        "foreign_key_column": {{
          "type": "reference",
          "references": "OtherTable.other_id",
          "description": "Relationship to the referenced record"
        }},
        "quantity_column": {{
          "type": "real",
          "unit": "unit if supported by the papers",
          "description": "Meaning of this quantity"
        }}
      }}
    }}
  }},
  "relationships": [
    {{"from": "Child.parent_id", "to": "Parent.parent_id", "cardinality": "many-to-one"}}
  ],
  "schema_notes": ["Important scope or modeling decisions"]
}}

All {len(papers)} papers are separate named contexts below. Use evidence across the set to
propose shared tables and fields. Preserve the paper labels in your reasoning, but do not
include long quotations in the output.

{chr(10).join(paper_contexts)}
"""


def build_merge_prompt(dataset: str, batch_schemas: list[dict[str, Any]]) -> str:
    """Merge batch-level schemas into one corpus-level schema."""
    candidates = json.dumps(batch_schemas, ensure_ascii=False, indent=2)
    return f"""You are merging candidate relational schemas discovered from separate batches
of papers for one scientific-paper corpus.

Research question:
{RESEARCH_QUESTIONS[dataset]}

Produce ONE common schema for the entire corpus. Reconcile synonymous fields and
relationships across candidates, preserve useful recurring scientific distinctions,
and remove details that are specific to one paper unless they generalize to the research
question. Keep the schema normalized: one row per entity, repeated record, or measurement;
use typed columns and explicit foreign-key references. Keep provenance through Paper and
Evidence. Do not invent fields unsupported by the candidate schemas.

Return ONLY valid JSON with this structure:
{{
  "tables": {{
    "TableName": {{
      "description": "What one row represents",
      "primary_key": {{"name": "table_id", "type": "integer"}},
      "columns": {{
        "column_name": {{"type": "text", "description": "Meaning"}},
        "foreign_key": {{"type": "reference", "references": "OtherTable.id", "description": "Meaning"}},
        "quantity": {{"type": "real", "unit": "unit", "description": "Meaning"}}
      }}
    }}
  }},
  "relationships": [
    {{"from": "Child.parent_id", "to": "Parent.parent_id", "cardinality": "many-to-one"}}
  ],
  "schema_notes": ["Important scope or modeling decisions"]
}}

Batch schemas and their source-paper groups:
{candidates}
"""


def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        cleaned = cleaned.rsplit("```", 1)[0].strip()
    first = cleaned.find("{")
    last = cleaned.rfind("}")
    if first < 0 or last < first:
        raise ValueError("Model response did not contain a JSON object.")
    parsed = json.loads(cleaned[first:last + 1])
    if not isinstance(parsed, dict) or not isinstance(parsed.get("tables"), dict):
        raise ValueError("Expected a JSON object with a 'tables' object.")
    if not parsed["tables"]:
        raise ValueError("The returned schema has no tables.")
    return parsed


def call_orion(model: str, prompt: str, api_key: str, retries: int = 3) -> dict[str, Any]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Return only the requested JSON schema."},
            {"role": "user", "content": prompt},
        ],
        # Stream the first token before Cloudflare's 100-second response-start limit.
        "stream": True,
    }
    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    for attempt in range(1, retries + 1):
        stream_started = False
        try:
            with urllib.request.urlopen(request, timeout=900) as response:
                content_parts: list[str] = []
                usage: dict[str, Any] = {}
                for raw_line in response:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line or line.startswith(":") or not line.startswith("data:"):
                        continue
                    data = line[len("data:"):].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError as error:
                        raise RuntimeError(f"Orion returned malformed streaming data: {data[:300]}") from error

                    stream_started = True
                    if isinstance(chunk.get("usage"), dict):
                        usage = chunk["usage"]
                    for choice in chunk.get("choices", []):
                        delta = choice.get("delta", {}).get("content")
                        if isinstance(delta, str):
                            content_parts.append(delta)

            content = "".join(content_parts)
            if not content:
                raise RuntimeError("Orion stream ended without returning schema text.")
            # Keep the downstream parser and usage writer compatible with non-streaming responses.
            body = {"choices": [{"message": {"content": content}}], "usage": usage}
            return {"body": body, "content": content}
        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            # Never print request headers or the API key.
            request_id = error.headers.get("x-request-id", "unavailable") if error.headers else "unavailable"
            cf_ray = error.headers.get("cf-ray", "unavailable") if error.headers else "unavailable"
            content_type = error.headers.get("content-type", "unavailable") if error.headers else "unavailable"
            message = (
                f"Orion HTTP {error.code} ({error.reason}); request id: {request_id}; "
                f"Cloudflare Ray ID: {cf_ray}; "
                f"content type: {content_type}; response body: {details[:1500] or '[empty body]'}"
            )
            if error.code not in (408, 429, 500, 502, 503, 504, 524) or attempt == retries:
                raise RuntimeError(message) from None
            print(f"Orion request failed (attempt {attempt}/{retries}); retrying.")
        except (urllib.error.URLError, TimeoutError) as error:
            # Don't repeat a request after streamed output begins; that could duplicate a bill.
            if stream_started or attempt == retries:
                raise RuntimeError(f"Could not reach Orion after {retries} attempts: {error}") from None
            print(f"Connection issue (attempt {attempt}/{retries}); retrying.")
        if attempt < retries:
            time.sleep(5 * attempt)
    raise RuntimeError("Orion request failed after retries.")


def estimate_tokens(text: str) -> int:
    """Padded character-based planning estimate; not Orion's exact tokenizer."""
    # Orion's tokenizer counted substantially more tokens than the earlier len(text)/4
    # estimate. Use a larger padding factor for preflight planning; batching is still needed.
    return math.ceil(len(text) / 3)


def load_papers(pdf_folder: Path, limit: int | None = None) -> list[dict[str, str]]:
    pdf_files = sorted(pdf_folder.glob("*.pdf"))
    if limit is not None:
        pdf_files = pdf_files[:limit]
    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in {pdf_folder}")
    papers = []
    for index, pdf_path in enumerate(pdf_files, start=1):
        print(f"Extracting text [{index}/{len(pdf_files)}]: {pdf_path.name}")
        text = extract_pdf_text(pdf_path)
        if not text.strip():
            raise ValueError(
                f"No extractable text in {pdf_path.name}. It may be scanned; OCR is needed."
            )
        papers.append({"title": pdf_path.stem, "text": text})
    return papers


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Discover one unified schema from all PDFs in an MSE dataset using Orion."
    )
    parser.add_argument("--dataset", choices=("mse1", "mse2"), required=True)
    parser.add_argument("--run", type=int, default=1, help="Output run number (default: 1).")
    parser.add_argument("--model", choices=tuple(MODEL_INFO), default="Qwen 3.8-27B")
    parser.add_argument("--paper-limit", type=int, help="Use only the first N sorted PDFs for a diagnostic request. This is not a full-corpus benchmark run.")
    parser.add_argument("--batch-size", type=int, default=3, help="Papers per discovery request; batch schemas are merged into one corpus schema (default: 3).")
    parser.add_argument("--resume", action="store_true", help="Reuse completed batch schema files from this output's _parts folder.")
    parser.add_argument("--yes", action="store_true", help="Skip the cost confirmation prompt.")
    parser.add_argument("--pdf-dir", type=Path, help="Override the default dataset PDF folder.")
    parser.add_argument("--output", type=Path, help="Override the default output JSON path.")
    args = parser.parse_args()

    api_key = os.environ.get("ORION_API_KEY")
    if not api_key:
        print("ORION_API_KEY is not set. Set it in this terminal session; do not put it in this script.", file=sys.stderr)
        return 2

    benchmark_dir = Path(__file__).resolve().parents[1]
    pdf_folder = args.pdf_dir or benchmark_dir / f"{args.dataset}_{'cof' if args.dataset == 'mse1' else 'catalysis'}" / "pdfs"
    output_path = args.output or benchmark_dir / "results" / "schema_discovery" / f"{args.dataset}_run{args.run}.json"

    if args.paper_limit is not None and args.paper_limit < 1:
        parser.error("--paper-limit must be at least 1")
    if args.batch_size < 1:
        parser.error("--batch-size must be at least 1")
    papers = load_papers(pdf_folder, args.paper_limit)
    model_info = MODEL_INFO[args.model]
    input_budget = model_info["context"] - MAX_OUTPUT_TOKENS - SAFETY_TOKENS
    batches = [papers[index:index + args.batch_size] for index in range(0, len(papers), args.batch_size)]
    batch_prompts = [build_prompt(args.dataset, batch) for batch in batches]
    batch_estimates = [estimate_tokens(prompt) for prompt in batch_prompts]
    merge_prompt = None
    merge_estimate = 0
    if len(batches) > 1:
        # Build a small estimate from the expected schema shape; actual merge prompt is
        # checked again after candidate schemas have been produced.
        merge_prompt = build_merge_prompt(args.dataset, [
            {"source_papers": [paper["title"] for paper in batch], "schema": {}}
            for batch in batches
        ])
        # Reserve room for candidate schemas; placeholder schemas above are intentionally
        # empty, so their prompt length alone would badly understate the final merge input.
        merge_estimate = estimate_tokens(merge_prompt) + len(batches) * 10_000
    estimated_input_tokens = sum(batch_estimates) + merge_estimate
    request_count = len(batches) + (1 if len(batches) > 1 else 0)
    estimated_input_cost = estimated_input_tokens * model_info["input_per_million"] / 1_000_000
    reserved_output_cost = request_count * MAX_OUTPUT_TOKENS * model_info["output_per_million"] / 1_000_000
    estimated_max_cost = estimated_input_cost + reserved_output_cost

    print(f"\nDataset: {args.dataset} ({len(papers)} PDFs)")
    print(f"Model: {args.model}")
    print(f"Processing plan: {len(batches)} paper batch(es)" + (" plus one schema-merge request" if len(batches) > 1 else ""))
    print(f"Padded input estimate across requests: about {estimated_input_tokens:,} tokens (planning estimate, not Orion's tokenizer)")
    print(f"Per-request input budget after reserves: {input_budget:,} tokens (context {model_info['context']:,} - output reserve {MAX_OUTPUT_TOKENS:,} - safety {SAFETY_TOKENS:,})")
    for index, estimate in enumerate(batch_estimates, start=1):
        print(f"  Batch {index}/{len(batches)}: {len(batches[index - 1])} papers; estimated input {estimate:,} tokens")
    if len(batches) > 1:
        print(f"  Final merge: estimated input at least {merge_estimate:,} tokens before candidate schemas are added")
    print(f"Estimated maximum charge at listed rates: about THB {estimated_max_cost:.3f}")
    print("Actual token usage and cost depend on Orion's tokenizer and gateway accounting.")

    if any(estimate > input_budget for estimate in batch_estimates) or merge_estimate > input_budget:
        print(
            "\nStopped before sending: at least one batch or the reserved merge estimate exceeds the safe context budget. "
            "Try a smaller --batch-size.",
            file=sys.stderr,
        )
        return 3

    if not args.yes:
        answer = input(f"Send all papers in {len(batches)} batch(es) and merge into one schema? [y/N] ").strip().lower()
        if answer not in ("y", "yes"):
            print("Cancelled; no request was sent.")
            return 0

    parts_dir = output_path.parent / f"{output_path.stem}_parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    batch_records: list[dict[str, Any]] = []
    for index, (batch, prompt, estimate) in enumerate(zip(batches, batch_prompts, batch_estimates), start=1):
        titles = [paper["title"] for paper in batch]
        part_path = parts_dir / f"batch_{index:02d}.json"
        if args.resume and part_path.exists():
            prior = json.loads(part_path.read_text(encoding="utf-8"))
            if prior.get("dataset") != args.dataset or prior.get("model") != args.model or prior.get("source_papers") != titles:
                raise ValueError(f"Cannot resume from {part_path}: dataset, model, or paper list differs.")
            print(f"Reusing completed batch {index}/{len(batches)} from {part_path}")
            batch_records.append(prior)
            continue

        print(f"\nRequesting schema for batch {index}/{len(batches)} ({len(batch)} papers)...")
        result = call_orion(args.model, prompt, api_key)
        raw_batch = result["content"]
        batch_schema = parse_json_response(raw_batch)
        batch_record = {
            "dataset": args.dataset,
            "model": args.model,
            "batch_index": index,
            "source_papers": titles,
            "estimated_input_tokens_character_approximation": estimate,
            "schema": batch_schema,
            "raw_output": raw_batch,
        }
        part_path.write_text(json.dumps(batch_record, ensure_ascii=False, indent=2), encoding="utf-8")
        batch_records.append(batch_record)
        print(f"Saved batch schema to: {part_path}")

    if len(batch_records) == 1:
        schema = batch_records[0]["schema"]
        raw_text = batch_records[0]["raw_output"]
        final_estimate = batch_estimates[0]
    else:
        merge_inputs = [
            {"source_papers": record["source_papers"], "schema": record["schema"]}
            for record in batch_records
        ]
        final_prompt = build_merge_prompt(args.dataset, merge_inputs)
        final_estimate = estimate_tokens(final_prompt)
        if final_estimate > input_budget:
            print(
                f"\nBatch schemas are ready, but the merge estimate ({final_estimate:,}) exceeds the safe "
                f"per-request budget ({input_budget:,}). Reduce batch size and rerun with --resume.",
                file=sys.stderr,
            )
            return 3
        print(f"\nMerging {len(batch_records)} batch schemas into one corpus schema (estimated input {final_estimate:,} tokens)...")
        merge_result = call_orion(args.model, final_prompt, api_key)
        raw_text = merge_result["content"]
        schema = parse_json_response(raw_text)
        usage = merge_result["body"].get("usage", {})
        estimated_input_tokens += final_estimate - merge_estimate

    if len(batch_records) == 1:
        usage = {}

    actual_input = usage.get("prompt_tokens")
    actual_output = usage.get("completion_tokens")
    actual_total = usage.get("total_tokens")
    actual_cost = None
    if isinstance(actual_input, (int, float)) and isinstance(actual_output, (int, float)):
        actual_cost = (
            actual_input * model_info["input_per_million"]
            + actual_output * model_info["output_per_million"]
        ) / 1_000_000

    output_record = {
        "dataset": args.dataset,
        "research_question": RESEARCH_QUESTIONS[args.dataset],
        "model": args.model,
        "run": args.run,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_papers": [paper["title"] for paper in papers],
        "estimated_input_tokens_character_approximation": estimated_input_tokens,
        "processing_strategy": "single_batch" if len(batch_records) == 1 else "batch_discovery_then_schema_merge",
        "batch_count": len(batch_records),
        "batch_size": args.batch_size,
        "batch_schema_files": [str(parts_dir / f"batch_{index:02d}.json") for index in range(1, len(batch_records) + 1)],
        "usage": {
            "prompt_tokens": actual_input,
            "completion_tokens": actual_output,
            "total_tokens": actual_total,
            "estimated_cost_thb": actual_cost,
        },
        "schema": schema,
        "raw_output": raw_text,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output_record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved schema and usage metadata to: {output_path}")
    if actual_cost is not None:
        print(f"Orion-reported usage: {actual_input:,} input + {actual_output:,} output tokens; estimated charge THB {actual_cost:.4f}.")
    else:
        print("Orion did not return token usage metadata; check the portal history for actual usage.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
