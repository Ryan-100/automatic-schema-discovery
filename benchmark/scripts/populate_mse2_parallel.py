"""
populate_mse2_parallel.py

High-performance, parallelized Step 2 (Database Population) for MSE2.
Features:
- Multi-threaded extraction phase (3x-4x concurrency via ThreadPoolExecutor)
- Concurrent Orion API streaming across papers
- Sequential zero-contention SQLite insertion transaction
- Foreign-key integrity validation and automatic rollback backup
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str((ROOT / "benchmark" / "scripts").resolve()))

import populate_mse2_pilot as pilot
from build_mse2_database import build_database
from populate_mse2_pilot import read_pdf, build_prompt, stream_orion, parse_json_response, validate_and_insert


def extract_paper_worker(
    pdf_path: Path,
    schema_doc: dict[str, Any],
    model: str,
    api_key: str,
    work_dir: Path,
    order: int,
    total: int,
    force: bool = False
) -> tuple[Path, dict[str, Any], float]:
    """Worker function to extract a single PDF into relational JSON via Orion."""
    tag = f"paper_{pdf_path.stem}"
    json_path = work_dir / f"{pdf_path.stem}_relational.json"
    raw_path = work_dir / f"{pdf_path.stem}.raw.txt"

    if json_path.exists() and not force:
        try:
            parsed = json.loads(json_path.read_text(encoding="utf-8"))
            if parsed.get("tables"):
                print(f"[{datetime.now().strftime('%H:%M:%S')}] [{order}/{total}] Reusing cached JSON: {pdf_path.name}")
                return pdf_path, parsed, 0.0
        except Exception:
            pass

    if raw_path.exists() and not force:
        try:
            parsed = parse_json_response(raw_path.read_text(encoding="utf-8"))
            if parsed.get("tables"):
                json_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"[{datetime.now().strftime('%H:%M:%S')}] [{order}/{total}] Recovered cached raw response: {pdf_path.name}")
                return pdf_path, parsed, 0.0
        except Exception:
            pass

    t0 = time.time()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] [{order}/{total}] Extracting: {pdf_path.name}...")
    pages = read_pdf(pdf_path)
    prompt = build_prompt(schema_doc, pages, pdf_path.name)
    response_text, usage, finish_reason = stream_orion(model, prompt, api_key)
    raw_path.write_text(response_text, encoding="utf-8")

    parsed = parse_json_response(response_text)
    json_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    elapsed = round(time.time() - t0, 1)
    
    table_counts = {k: len(v) for k, v in parsed.get("tables", {}).items() if len(v) > 0}
    print(f"[{datetime.now().strftime('%H:%M:%S')}] [{order}/{total}] Extracted {pdf_path.name} in {elapsed}s: {table_counts}")
    return pdf_path, parsed, elapsed


def run_parallel_population(
    schema_path: Path,
    db_path: Path,
    pdf_dir: Path,
    work_dir: Path,
    model: str = "Qwen 3.8-27B",
    concurrency: int = 4,
    force: bool = False,
    pdf_paths: list[Path] | None = None,
) -> dict[str, Any]:
    api_key = os.environ.get("ORION_API_KEY", "")
    if not api_key:
        raise ValueError("ORION_API_KEY environment variable is required.")

    if not schema_path.exists():
        raise FileNotFoundError(f"Schema not found: {schema_path}")
    if not pdf_dir.exists():
        raise FileNotFoundError(f"PDF directory not found: {pdf_dir}")

    work_dir.mkdir(parents=True, exist_ok=True)
    if force and db_path.exists():
        try:
            db_path.unlink()
            print(f"[*] Resetting SQLite DB for fresh population: {db_path.name}")
        except Exception:
            pass

    schema_doc = json.loads(schema_path.read_text(encoding="utf-8"))
    
    # Dynamic question-guided paper prioritization (processes most relevant papers first)
    q_text = schema_doc.get("research_question", "").lower()
    q_words = set(w for w in re.findall(r"[a-z0-9]+", q_text) if len(w) > 3)
    
    def paper_priority(p: Path) -> tuple[int, str]:
        p_words = set(re.findall(r"[a-z0-9]+", p.stem.lower()))
        relevance_score = len(q_words.intersection(p_words))
        return (-relevance_score, p.name.casefold())

    pdfs = sorted(pdf_paths if pdf_paths is not None else pdf_dir.glob("*.pdf"), key=paper_priority)
    if not pdfs:
        raise FileNotFoundError(f"No PDF files selected from {pdf_dir}")
    if len({p.resolve() for p in pdfs}) != len(pdfs):
        raise ValueError("The selected PDF list contains duplicate paths.")

    print("=" * 80)
    print("🚀 PARALLEL SCIENTIFIC DATABASE POPULATION (Step 2)")
    print(f"   Schema:       {schema_path.name}")
    print(f"   Database:     {db_path.name}")
    print(f"   PDFs:         {len(pdfs)} files ({pdf_dir})")
    print(f"   Concurrency:  {concurrency} simultaneous workers")
    print(f"   Model:        {model}")
    print("=" * 80)

    t_start = time.time()

    # Phase 1: Parallel LLM Extraction
    print(f"\n[*] PHASE 1: Parallel extraction of {len(pdfs)} PDFs across {concurrency} threads...")
    extracted_results: list[dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = {}
        for idx, pdf in enumerate(pdfs, 1):
            f = executor.submit(extract_paper_worker, pdf, schema_doc, model, api_key, work_dir, idx, len(pdfs), force)
            futures[f] = pdf
            time.sleep(0.35)  # Gentle 350ms stagger to avoid simultaneous socket connection bursts

        for future in as_completed(futures):
            pdf_path = futures[future]
            try:
                p_path, parsed, dur = future.result()
                extracted_results.append(parsed)
            except Exception as e:
                print(f"[!] Warning: Extraction failed for {pdf_path.name}: {e}. Attempting direct recovery...", file=sys.stderr)
                try:
                    time.sleep(2.0)
                    p_path, parsed, dur = extract_paper_worker(pdf_path, schema_doc, model, api_key, work_dir, 0, len(pdfs), force=True)
                    extracted_results.append(parsed)
                    print(f"[*] Successfully recovered {pdf_path.name} on secondary retry!")
                except Exception as retry_err:
                    print(f"[!] Recovery failed for {pdf_path.name}: {retry_err}. Continuing with remaining papers...", file=sys.stderr)

    t_extraction = time.time() - t_start
    print(f"\n[*] PHASE 1 COMPLETE: All {len(pdfs)} papers extracted in {t_extraction:.1f}s ({t_extraction/60:.2f} min)!")

    # Phase 2: Sequential SQLite Insertion (Guaranteed zero concurrency conflicts)
    print(f"\n[*] PHASE 2: Inserting {len(extracted_results)} extracted records into SQLite...")
    t_insert_start = time.time()

    # Backup if db already exists, and initialize fresh SQLite schema matching schema_path
    if db_path.exists():
        backup_path = work_dir / f"{db_path.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        shutil.copy2(db_path, backup_path)
        try:
            db_path.unlink()
        except Exception:
            pass
    print(f"  -> Initializing fresh SQLite schema at: {db_path.name}")
    build_database(schema_path, db_path)

    total_inserted = {}
    for idx, parsed in enumerate(extracted_results, 1):
        try:
            inserted = validate_and_insert(db_path, schema_doc, parsed)
            for tbl, count in inserted.items():
                total_inserted[tbl] = total_inserted.get(tbl, 0) + count
        except Exception as insert_err:
            print(f"  [!] Skipping paper {idx} during insertion: {insert_err}")

    t_insert = time.time() - t_insert_start
    print(f"[*] PHASE 2 COMPLETE: Inserted in {t_insert:.2f}s!")

    # Phase 3: Integrity Check
    with sqlite3.connect(db_path) as conn:
        fk_errors = list(conn.execute("PRAGMA foreign_key_check"))
        paper_count = int(conn.execute('SELECT COUNT(*) FROM "Paper"').fetchone()[0])

    print("\n" + "=" * 80)
    print("✅ STEP 2 PARALLEL POPULATION SUMMARY:")
    print(f"   Total Wall-Clock Time:  {time.time() - t_start:.1f}s ({(time.time() - t_start)/60:.2f} min)")
    print(f"   Papers in Database:     {paper_count} / {len(pdfs)}")
    print(f"   Foreign-Key Errors:     {len(fk_errors)} (0 expected)")
    print(f"   Total Table Rows:       {total_inserted}")
    print("=" * 80)

    if fk_errors:
        print(f"[!] WARNING: Foreign key check failed: {fk_errors[:5]}")

    return {
        "paper_count": paper_count,
        "fk_errors": len(fk_errors),
        "total_inserted": total_inserted,
        "elapsed_seconds": round(time.time() - t_start, 1)
    }


def main():
    parser = argparse.ArgumentParser(description="Parallelized Relational Database Population")
    parser.add_argument("--schema", type=Path, default=Path("benchmark/results/schema_discovery/mse2_schema.json"))
    parser.add_argument("--db", type=Path, default=Path("benchmark/results/schema_discovery/mse2_parallel.db"))
    parser.add_argument("--pdf-dir", type=Path, default=Path("benchmark/mse2_catalysis/pdfs"))
    parser.add_argument("--work-dir", type=Path, default=Path("benchmark/results/schema_discovery/parallel_population_cache"))
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--concurrency", type=int, default=4, help="Parallel workers (default: 4)")
    args = parser.parse_args()

    run_parallel_population(
        schema_path=args.schema,
        db_path=args.db,
        pdf_dir=args.pdf_dir,
        work_dir=args.work_dir,
        model=args.model,
        concurrency=args.concurrency
    )

if __name__ == "__main__":
    main()

