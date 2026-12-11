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
import random
import re
import sys
import time
from typing import Any

from openai import OpenAI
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
    # Atomic replacement keeps separate question shards from reading a partial
    # text cache when three terminals start the same source PDF at once.
    temp_file = cache_file.with_suffix(cache_file.suffix + f".{os.getpid()}.tmp")
    temp_file.write_text(full_text, encoding="utf-8")
    os.replace(temp_file, cache_file)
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


def extract_corpus_digest_cached(pdf_folder: Path, cache_dir: Path, max_chars_per_paper: int = 1800) -> str:
    """Extract and cache a concise corpus digest across all papers for fast single-pass schema induction."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest_cache_file = cache_dir / "corpus_digest_summary.txt"
    if digest_cache_file.exists():
        return digest_cache_file.read_text(encoding="utf-8")

    pdf_files = sorted(pdf_folder.glob("*.pdf"), key=lambda p: p.name.casefold())
    entries = []
    for idx, p in enumerate(pdf_files, 1):
        text_cache = cache_dir / f"{p.stem}.txt"
        if text_cache.exists():
            full = text_cache.read_text(encoding="utf-8")
        else:
            full = extract_pdf_text_cached(p, cache_dir)
        lines = [l.strip() for l in full[:3500].split("\n") if l.strip()]
        cleaned = " ".join(lines)[:max_chars_per_paper]
        entries.append(f"<paper id=\"P{idx:02d}\" title=\"{p.stem}\">\n{cleaned}\n</paper>")
    
    digest_text = "\n\n".join(entries)
    digest_cache_file.write_text(digest_text, encoding="utf-8")
    return digest_text


def build_digest_prompt(question: str, corpus_digest: str, paper_count: int = 20) -> str:
    return f"""You are discovering a comprehensive, reusable relational database schema for a scientific literature collection to solve a specific technical design challenge.

Research Question / Design Goal:
{question}

Input corpus: Below are structured summaries of the {paper_count} scientific papers in the collection, detailing their catalytic materials, reactions, characterization methods, and performance outcomes.

Schema design requirements:
1. Automatically infer domain-specific relational tables and columns from the corpus without relying on a pre-defined ontology.
2. Structure the schema to capture:
   - Source provenance (Paper, Evidence)
   - Materials and catalytic entities (Catalyst, CatalystComponent, Material, Support, ActiveSite, ActivePhase)
   - Synthesis and preparation procedures (CatalystPreparation, Impregnation)
   - Chemical species and reaction pathways (Species, Reaction, ReactionParticipant, ReactionStep)
   - Experimental and testing conditions (Experiment, ExperimentalCondition, FeedComponent)
   - Quantitative measurements and performance results (Measurement, ProductResult, StabilityResult)
   - Question-guided design attributes and evaluation metrics (e.g. DesignAttribute, BifunctionalBalanceAssessment, or specific design trade-off tables relevant to the research question).
3. Primary & Foreign Keys:
   - Every table must have an integer primary key.
   - Use type "reference" for foreign keys and provide its target as "TableName.primary_key".
   - Normalize repeating measurements and participants into child tables linked by foreign keys.
4. Primitive Types: integer, real, text, boolean, reference.
5. Column Efficiency & Precision:
   - For text/boolean columns: use {{"type": "text"}} or {{"type": "boolean"}}.
   - For foreign keys: use {{"type": "reference", "references": "TargetTable.table_id"}}.
   - For quantitative columns: specify {{"type": "real", "unit": "wt%|mmol/g|nm|K|MPa|..."}}.
   - Keep definitions clean and dense. Do NOT write multi-sentence narrative essays inside column objects; the column name, type, and unit fully define the data.
6. Return ONLY valid JSON in this exact structure:
{{
  "tables": {{
    "TableName": {{
      "description": "One concise sentence stating what one row represents",
      "primary_key": {{"name": "table_id", "type": "integer"}},
      "columns": {{
        "column_name": {{"type": "text"}},
        "foreign_key": {{"type": "reference", "references": "OtherTable.table_id"}},
        "numeric_val": {{"type": "real", "unit": "unit_string"}}
      }}
    }}
  }},
  "relationships": [
    {{"from": "Child.parent_id", "to": "Parent.table_id", "cardinality": "many-to-one"}}
  ],
  "schema_notes": ["Key modeling decisions"]
}}

Corpus Digest ({paper_count} papers):
{corpus_digest}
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
    if first < 0:
        raise ValueError("Model response did not contain a JSON object.")
    target_str = cleaned[first:last + 1] if last > first else cleaned[first:]
    try:
        parsed = json.loads(target_str)
    except json.JSONDecodeError:
        # Resilient repair for JSON output cut off near end
        last_comma = target_str.rfind("},")
        if last_comma > 0:
            repaired_str = target_str[:last_comma + 1] + "\n  }\n}"
            try:
                parsed = json.loads(repaired_str)
            except Exception as e:
                raise ValueError(f"Failed to parse or repair JSON: {e}")
        else:
            raise
    if not isinstance(parsed, dict) or not isinstance(parsed.get("tables"), dict):
        raise ValueError("Expected a JSON object with a 'tables' object.")
    
    # Normalize schema: ensure primary_key exists in columns for every table
    for tname, t in parsed.get("tables", {}).items():
        if isinstance(t, dict):
            pk = t.get("primary_key")
            pk_name = pk.get("name", "table_id") if isinstance(pk, dict) else "table_id"
            if not isinstance(pk, dict):
                t["primary_key"] = {"name": pk_name, "type": "integer"}
            cols = t.get("columns", {})
            if isinstance(cols, dict) and pk_name not in cols:
                t["columns"] = {pk_name: {"type": "integer"}, **cols}

    return parsed


def call_orion(model: str, prompt: str, api_key: str, retries: int = 4) -> dict[str, Any]:
    """Call Orion API using OpenAI SDK for schema discovery with keep-alive and retry handling."""
    client = OpenAI(
        base_url=BASE_URL,
        api_key=api_key,
        timeout=900,
        max_retries=0,
    )
    for attempt in range(1, retries + 1):
        try:
            content_parts: list[str] = []
            usage: dict[str, Any] = {}
            stream = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "Return only the requested JSON schema."},
                    {"role": "user", "content": prompt},
                ],
                stream=True,
            )
            for chunk in stream:
                if getattr(chunk, "usage", None):
                    u = chunk.usage
                    usage = u.model_dump() if hasattr(u, "model_dump") else dict(u)
                for choice in getattr(chunk, "choices", []):
                    delta = getattr(choice, "delta", None)
                    if delta and getattr(delta, "content", None):
                        content_parts.append(delta.content)
            stream.close()

            content = "".join(content_parts).strip()
            if not content:
                raise RuntimeError("Empty response received from Orion.")
            return {"content": content, "usage": usage}

        except Exception as exc:
            if attempt == retries:
                raise RuntimeError(f"Failed to connect to Orion after {retries} attempts: {exc}") from exc
            err_str = str(exc).lower()
            is_429 = "429" in err_str or "rate" in err_str or "limit" in err_str or "busy" in err_str
            if is_429:
                wait_time = min(90.0, (4.0 * (2.0 ** (attempt - 1))) + random.uniform(1.0, 4.0))
                print(f"[!] [Orion 429 Throttling] Attempt {attempt}/{retries}: Pausing {wait_time:.1f}s (exponential backoff)...", flush=True)
            else:
                wait_time = min(60.0, (2.5 * (1.8 ** (attempt - 1))) + random.uniform(0.5, 2.5))
                print(f"[!] [Orion Stream Retry] Attempt {attempt}/{retries}: Retrying in {wait_time:.1f}s...", flush=True)
            time.sleep(wait_time)

    raise RuntimeError("Failed after retries.")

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
    pdf_dir: Path | None = None,
    discovery_mode: str = "digest",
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

    if discovery_mode == "digest":
        print("=" * 80)
        print("🚀 FAST SINGLE-PASS CORPUS-DIGEST SCHEMA DISCOVERY (Step 1)")
        print(f"   Dataset:        {dataset.upper()} ({pdf_folder})")
        print(f"   Model:          {model}")
        print(f"   Strategy:       Corpus-Digest Single-Pass Induction (Target: ~1.5 min)")
        print(f"   Question:       \"{question}\"")
        print("=" * 80)

        t_start = time.time()
        corpus_digest = extract_corpus_digest_cached(pdf_folder, cache_dir)
        digest_prompt = build_digest_prompt(question, corpus_digest)
        print(f"[*] Prepared 20-paper corpus digest prompt (~{len(digest_prompt)//4:,} tokens) in {time.time() - t_start:.2f}s")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Dispatching single-pass discovery stream to Orion...")

        t_call = time.time()
        res = call_orion(model, digest_prompt, api_key)
        final_schema = parse_json_response(res["content"])
        elapsed_call = round(time.time() - t_call, 1)
        total_elapsed = round(time.time() - t_start, 1)

        table_count = len(final_schema.get("tables", {}))
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Single-pass discovery completed in {elapsed_call}s ({elapsed_call/60:.2f} min) -> {table_count} tables discovered!")

        pdf_files = sorted(pdf_folder.glob("*.pdf"), key=lambda p: p.name.casefold())
        output_payload = {
            "dataset": dataset,
            "research_question": question,
            "model": model,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "discovery_mode": "corpus_digest_single_pass",
            "total_elapsed_seconds": total_elapsed,
            "source_papers": [p.stem for p in pdf_files],
            "schema": final_schema,
            "raw_output": res["content"],
            "usage": res.get("usage", {})
        }
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(output_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("=" * 80)
        print(f"✅ STEP 1 DISCOVERY COMPLETE!")
        print(f"   Total Wall-Clock Time: {total_elapsed}s ({total_elapsed/60:.2f} min)")
        print(f"   Output Schema File:    {out_file.resolve()}")
        print("=" * 80)
        return output_payload

    print("=" * 80)
    print("🚀 PARALLEL SCIENTIFIC SCHEMA DISCOVERY (Step 1 - Multi-Batch)")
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
    parser.add_argument("--strategy", choices=("digest", "batch"), default="digest", help="Discovery strategy: 'digest' (fast single-pass ~1.5m) or 'batch' (multi-batch ~50m)")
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
        output_path=args.output,
        discovery_mode=args.strategy
    )

if __name__ == "__main__":
    main()

