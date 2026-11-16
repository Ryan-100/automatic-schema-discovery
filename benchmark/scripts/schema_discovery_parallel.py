"""
schema_discovery_parallel.py

High-performance, parallelized Step 1 (Schema Discovery) for MSE2/MSE1.
Features:
- 3x-4x ThreadPoolExecutor concurrency across paper batches
- Custom Design Question injection via --question
- Automatic PDF text extraction caching
- Full schema merge and 100% backward-compatible output format
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.request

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

DEFAULT_QUESTIONS = {
    "mse1": "Design a COF with high thermal stability and a tunable band gap.",
    "mse2": "Identify how zeolite catalyst structure affects conversion and selectivity.",
}


def extract_pdf_text_cached(pdf_path: Path, cache_dir: Path) -> str:
    """Extract PDF text with persistent disk caching for near-instant reload."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{pdf_path.stem}.txt"
    if cache_file.exists():
        return cache_file.read_text(encoding="utf-8")

    chunks: list[str] = []
    with fitz.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            page_text = page.get_text("text").strip()
            if page_text:
                chunks.append(f"[Page {page_number}]\n{page_text}")
    full_text = "\n\n".join(chunks)
    cache_file.write_text(full_text, encoding="utf-8")
    return full_text


def load_papers(pdf_folder: Path, cache_dir: Path, limit: int | None = None) -> list[dict[str, str]]:
    pdf_files = sorted(pdf_folder.glob("*.pdf"))
    if limit is not None:
        pdf_files = pdf_files[:limit]
    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in {pdf_folder}")

    papers = []
    for pdf_path in pdf_files:
        text = extract_pdf_text_cached(pdf_path, cache_dir)
        if not text.strip():
            raise ValueError(f"No extractable text in {pdf_path.name}")
        papers.append({"title": pdf_path.stem, "text": text})
    return papers


def build_batch_prompt(question: str, papers: list[dict[str, str]]) -> str:
    paper_contexts = [
        f"<paper id=\"paper_{idx}\" title=\"{p['title']}\">\n{p['text']}\n</paper>"
        for idx, p in enumerate(papers, start=1)
    ]
    return f"""You are discovering a reusable relational schema for a scientific paper collection.

Research question / Design goal:
{question}

Input unit: the complete set of papers below. Produce ONE common schema for this batch,
supporting scientific comparison and extraction aligned with the research question.

Schema design requirements:
- Infer domain-specific tables and columns from the papers; do not copy a fixed field list.
- Include a Paper table for source-paper identity and an Evidence table for traceability.
- Represent scientific entities, experimental setups/conditions, and reported measurements
  in tables that preserve their relationships and allow multiple results per experiment.
- Give every table a primary key (integer). Use primitive types: integer, real, text, boolean.
- Use type "reference" for foreign keys and provide its target as "TableName.primary_key".
- Normalize repeating records into child tables linked by foreign keys.
- Include descriptions and units for quantity columns.
- Do not extract actual data values; return the relational schema structure only.

Return ONLY valid JSON in this exact structure:
{{
  "tables": {{
    "TableName": {{
      "description": "What one row represents",
      "primary_key": {{"name": "table_id", "type": "integer"}},
      "columns": {{
        "column_name": {{"type": "text", "description": "Meaning"}},
        "foreign_key": {{"type": "reference", "references": "OtherTable.id", "description": "Relationship"}},
        "quantity": {{"type": "real", "unit": "unit", "description": "Measurement"}}
      }}
    }}
  }},
  "relationships": [
    {{"from": "Child.parent_id", "to": "Parent.parent_id", "cardinality": "many-to-one"}}
  ],
  "schema_notes": ["Key modeling decisions"]
}}

All {len(papers)} papers are provided below:
{chr(10).join(paper_contexts)}
"""


def build_merge_prompt(question: str, batch_schemas: list[dict[str, Any]]) -> str:
    candidates = json.dumps(batch_schemas, ensure_ascii=False, indent=2)
    return f"""You are merging candidate relational schemas discovered from separate batches
into ONE unified corpus-level relational schema.

Research question / Design goal:
{question}

Merge rules:
- Produce ONE common normalized schema for the entire corpus.
- Reconcile synonymous tables/columns across candidates.
- Preserve useful recurring scientific distinctions (Catalyst, ActiveSite, Reaction, Measurement, Evidence).
- Keep provenance through Paper and Evidence tables.
- Return ONLY valid JSON with {{ "tables": {{...}}, "relationships": [...], "schema_notes": [...] }}.

Batch candidate schemas:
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
    return parsed


def call_orion(model: str, prompt: str, api_key: str, retries: int = 3) -> dict[str, Any]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Return only the requested JSON schema."},
            {"role": "user", "content": prompt},
        ],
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
                    except json.JSONDecodeError:
                        continue
                    if isinstance(chunk.get("usage"), dict):
                        usage = chunk["usage"]
                    for choice in chunk.get("choices", []):
                        delta = choice.get("delta", {}).get("content")
                        if isinstance(delta, str):
                            content_parts.append(delta)

            content = "".join(content_parts)
            if not content:
                raise RuntimeError("Empty response received from Orion.")
            return {"content": content, "usage": usage}

        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            if error.code not in (408, 429, 500, 502, 503, 504, 524) or attempt == retries:
                raise RuntimeError(f"Orion HTTP {error.code}: {details[:500]}") from error
            time.sleep(4 * attempt)
        except Exception as exc:
            if attempt == retries:
                raise RuntimeError(f"Failed to connect to Orion: {exc}") from exc
            time.sleep(4 * attempt)

    raise RuntimeError("Failed after retries.")


def process_single_batch(
    idx: int,
    total: int,
    batch: list[dict[str, str]],
    prompt: str,
    part_path: Path,
    model: str,
    api_key: str,
    resume: bool
) -> dict[str, Any]:
    titles = [p["title"] for p in batch]
    if resume and part_path.exists():
        try:
            prior = json.loads(part_path.read_text(encoding="utf-8"))
            if prior.get("source_papers") == titles and prior.get("schema"):
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Batch {idx}/{total}: Reusing existing checkpoint {part_path.name}")
                return prior
        except Exception:
            pass

    t0 = time.time()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Batch {idx}/{total}: Starting Orion stream ({len(batch)} papers)...")
    res = call_orion(model, prompt, api_key)
    raw = res["content"]
    schema = parse_json_response(raw)
    elapsed = round(time.time() - t0, 1)

    record = {
        "batch_index": idx,
        "source_papers": titles,
        "schema": schema,
        "raw_output": raw,
        "elapsed_seconds": elapsed,
        "usage": res.get("usage", {})
    }
    part_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Batch {idx}/{total}: Completed in {elapsed}s -> {len(schema.get('tables', {}))} tables discovered.")
    return record


def run_parallel_discovery(
    dataset: str,
    question: str,
    model: str = "Qwen 3.8-27B",
    batch_size: int = 5,
    concurrency: int = 4,
    resume: bool = True,
    output_path: Path | None = None,
    pdf_dir: Path | None = None
) -> dict[str, Any]:
    api_key = os.environ.get("ORION_API_KEY", "")
    if not api_key:
        raise ValueError("ORION_API_KEY environment variable is required.")

    root_dir = Path(__file__).resolve().parents[2]
    pdf_folder = pdf_dir or root_dir / "benchmark" / f"{dataset}_{'cof' if dataset == 'mse1' else 'catalysis'}" / "pdfs"
    cache_dir = root_dir / "benchmark" / f"{dataset}_{'cof' if dataset == 'mse1' else 'catalysis'}" / "cache"
    out_file = output_path or root_dir / "benchmark" / "results" / "schema_discovery" / f"{dataset}_parallel_schema.json"

    if resume and out_file.exists():
        try:
            cached_schema = json.loads(out_file.read_text(encoding="utf-8"))
            if cached_schema.get("schema", {}).get("tables"):
                print(f"[*] Reusing already completed schema: {out_file.name} ({len(cached_schema['schema']['tables'])} tables)")
                return cached_schema
        except Exception:
            pass

    print("=" * 80)
    print("🚀 PARALLEL SCIENTIFIC SCHEMA DISCOVERY (Step 1)")
    print(f"   Dataset:      {dataset.upper()} ({pdf_folder})")
    print(f"   Model:        {model}")
    print(f"   Concurrency:  {concurrency} simultaneous workers")
    print(f"   Batch Size:   {batch_size} papers per batch")
    print(f"   Question:     \"{question}\"")
    print("=" * 80)

    t_start = time.time()
    papers = load_papers(pdf_folder, cache_dir)
    print(f"[*] Loaded {len(papers)} papers (cached text ready in {time.time() - t_start:.2f}s)")

    # Divide papers into batches
    batches = [papers[i:i + batch_size] for i in range(0, len(papers), batch_size)]
    batch_prompts = [build_batch_prompt(question, b) for b in batches]
    
    parts_dir = out_file.parent / f"{out_file.stem}_parts"
    parts_dir.mkdir(parents=True, exist_ok=True)

    print(f"[*] Dispatching {len(batches)} batches across {concurrency} parallel threads...")
    batch_records = [None] * len(batches)

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = {}
        for idx, (b, prompt) in enumerate(zip(batches, batch_prompts), 1):
            p_file = parts_dir / f"batch_{idx:02d}.json"
            f = executor.submit(
                process_single_batch,
                idx, len(batches), b, prompt, p_file, model, api_key, resume
            )
            futures[f] = idx - 1

        for f in as_completed(futures):
            b_idx = futures[f]
            try:
                batch_records[b_idx] = f.result()
            except Exception as e:
                print(f"[!] Error in batch {b_idx + 1}: {e}", file=sys.stderr)
                raise e

    t_batches = time.time() - t_start
    print(f"\n[*] All {len(batches)} candidate batches completed in {t_batches:.1f}s ({t_batches/60:.2f} min)!")

    # Merge step
    if len(batch_records) == 1:
        final_schema = batch_records[0]["schema"]
        merge_elapsed = 0
    else:
        print(f"[*] Initiating final corpus schema merge across {len(batch_records)} candidate schemas...")
        merge_inputs = [
            {"source_papers": r["source_papers"], "schema": r["schema"]}
            for r in batch_records
        ]
        merge_prompt = build_merge_prompt(question, merge_inputs)
        t_merge_start = time.time()
        merge_res = call_orion(model, merge_prompt, api_key)
        final_schema = parse_json_response(merge_res["content"])
        merge_elapsed = round(time.time() - t_merge_start, 1)
        print(f"[*] Final schema merge completed in {merge_elapsed}s -> {len(final_schema.get('tables', {}))} consolidated tables.")

    total_elapsed = round(time.time() - t_start, 1)

    output_payload = {
        "dataset": dataset,
        "research_question": question,
        "model": model,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_elapsed_seconds": total_elapsed,
        "concurrency": concurrency,
        "batch_size": batch_size,
        "source_papers": [p["title"] for p in papers],
        "batch_schema_files": [str(parts_dir / f"batch_{i:02d}.json") for i in range(1, len(batches) + 1)],
        "schema": final_schema
    }

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(output_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("=" * 80)
    print(f"✅ STEP 1 PARALLEL DISCOVERY COMPLETE!")
    print(f"   Total Wall-Clock Time: {total_elapsed}s ({total_elapsed/60:.2f} min)")
    print(f"   Output Schema File:    {out_file.resolve()}")
    print("=" * 80)
    return output_payload


def main():
    parser = argparse.ArgumentParser(description="Parallelized Question-Guided Schema Discovery")
    parser.add_argument("--dataset", choices=("mse1", "mse2"), default="mse2")
    parser.add_argument("--question", type=str, help="Specific design or research question.")
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--batch-size", type=int, default=5, help="Number of papers per batch (default: 5)")
    parser.add_argument("--concurrency", type=int, default=4, help="Parallel workers (default: 4)")
    parser.add_argument("--no-resume", action="store_true", help="Force re-running batches instead of reusing checkpoints")
    parser.add_argument("--output", type=Path, help="Custom output JSON path")
    args = parser.parse_args()

    rq = args.question or DEFAULT_QUESTIONS[args.dataset]
    run_parallel_discovery(
        dataset=args.dataset,
        question=rq,
        model=args.model,
        batch_size=args.batch_size,
        concurrency=args.concurrency,
        resume=not args.no_resume,
        output_path=args.output
    )

if __name__ == "__main__":
    main()

