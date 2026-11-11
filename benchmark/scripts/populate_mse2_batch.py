"""Populate remaining MSE2 PDFs in one unattended batch run.

Uses ORION_API_KEY from the launching shell without printing it. Tries one
whole-paper request first, then falls back to one-page chunks for output-limit
or malformed-JSON responses. Chunk results that look duplicate-heavy are saved
for review and are not inserted automatically.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import populate_mse2_pilot as pilot
import populate_mse2_chunked_pilot as chunker


MODEL_RATES = {
    "Qwen 3.8-27B": (2.0, 16.0),
    "Mango 1.5-9B": (1.0, 8.0),
    "Qwen 3.8-Flash-Next": (3.0, 16.0),
    "Qwen 3.8-27B-NVFP4": (3.0, 18.0),
}
CHUNK_MAX_OUTPUT_TOKENS = 16384


def normalize(value: Any) -> str:
    value = unicodedata.normalize("NFKD", str(value or "")).casefold()
    return "".join(ch for ch in value if ch.isalnum())


def paper_matches_pdf(pdf_stem: str, title: str) -> bool:
    pdf_stem = re.sub(r"\.pdf$", "", pdf_stem, flags=re.I)
    a, b = normalize(pdf_stem), normalize(title)
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    if SequenceMatcher(None, a, b).ratio() >= 0.90:
        return True
    p_words = set(re.findall(r"[a-zA-Z0-9]{3,}", pdf_stem.lower())) - {"the", "and", "for", "with", "over", "from", "pdf"}
    t_words = set(re.findall(r"[a-zA-Z0-9]{3,}", title.lower())) - {"the", "and", "for", "with", "over", "from", "pdf"}
    if p_words and len(p_words & t_words) / len(p_words) >= 0.70:
        return True
    return False


def existing_titles(db_path: Path) -> list[str]:
    with sqlite3.connect(db_path) as conn:
        return [str(row[0]) for row in conn.execute('SELECT title FROM "Paper"') if row[0]]


def get_paper_count(db_path: Path) -> int:
    with sqlite3.connect(db_path) as conn:
        return int(conn.execute('SELECT COUNT(*) FROM "Paper"').fetchone()[0])


def get_fk_errors(db_path: Path) -> list[tuple[Any, ...]]:
    with sqlite3.connect(db_path) as conn:
        return list(conn.execute("PRAGMA foreign_key_check"))


def quality_flags(parsed: dict[str, Any], schema_doc: dict[str, Any]) -> tuple[list[str], dict[str, dict[str, int]]]:
    flags: list[str] = []
    tables = parsed.get("tables") if isinstance(parsed, dict) else None
    if not isinstance(tables, dict):
        return ["missing tables object"], {}
    schema = schema_doc.get("schema", schema_doc)
    definitions = schema.get("tables", {})
    if len(tables.get("Paper", [])) != 1:
        flags.append("expected exactly one Paper row")
    if not tables.get("Evidence"):
        flags.append("no Evidence rows")

    # Label-duplication checks adapt to the discovered schema's entity names.
    candidate_checks = {
        "ChemicalSpecies": [("canonical_name", 8, 0.30)],
        "Species": [("name", 8, 0.30)],
        "Catalyst": [("catalyst_label", 5, 0.25), ("catalyst_name", 5, 0.25)],
        "Reaction": [("reaction_name", 8, 0.50)],
        "Experiment": [("experiment_name", 8, 0.35)],
    }
    stats: dict[str, dict[str, int]] = {}
    for table, candidates in candidate_checks.items():
        rows = tables.get(table, [])
        columns = definitions.get(table, {}).get("columns", {})
        selected = next((field for field, _, _ in candidates if field in columns), None)
        if selected is None:
            continue
        minimum, threshold = next((minimum, ratio) for field, minimum, ratio in candidates if field == selected)
        labels = [normalize(row.get(selected)) for row in rows if isinstance(row, dict) and normalize(row.get(selected))]
        unique = len(set(labels))
        duplicates = len(labels) - unique
        stats[table] = {"rows": len(rows), "distinct_labels": unique, "repeated_labels": duplicates}
        ratio = duplicates / len(labels) if labels else 0.0
        if len(labels) >= minimum and ratio >= threshold:
            flags.append(f"{table} repeats {duplicates}/{len(labels)} {selected} labels ({ratio:.0%}); review before inserting")
    return flags, stats

def validate_on_copy(db_path: Path, schema_doc: dict[str, Any], parsed: dict[str, Any], temp_path: Path) -> None:
    shutil.copy2(db_path, temp_path)
    try:
        pilot.validate_and_insert(temp_path, schema_doc, parsed)
    finally:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass


class BatchAbortError(RuntimeError):
    """An Orion request failed after retries; stop the batch and resume later."""


def call_with_retries(model: str, prompt: str, api_key: str) -> tuple[str, dict[str, Any] | None, str | None]:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            return pilot.stream_orion(model, prompt, api_key)
        except Exception as exc:
            last_error = exc
            message = str(exc).casefold()
            fatal = any(token in message for token in (
                "http 400", "http 401", "http 403", "invalid api key",
                "quota", "insufficient", "billing", "model not found",
            ))
            if fatal:
                raise BatchAbortError(str(exc)) from exc
            transient = any(token in message for token in (
                "http 5", "timeout", "timed out", "connection", "524", "429",
            ))
            if not transient:
                raise BatchAbortError(str(exc)) from exc
            if attempt == 2:
                raise BatchAbortError(str(exc)) from exc
            delay = 5 * (attempt + 1)
            print(f"Transient Orion error; retrying in {delay}s (attempt {attempt + 2}/3).", flush=True)
            time.sleep(delay)
    raise BatchAbortError(str(last_error) if last_error else "Orion request failed")


def extract_in_chunks(
    pdf: Path,
    pages: list[dict[str, Any]],
    schema_doc: dict[str, Any],
    api_key: str,
    model: str,
    parts_dir: Path,
    combined_path: Path,
) -> dict[str, Any]:
    chunks = chunker.make_chunks(pages, 1)
    parts_dir.mkdir(parents=True, exist_ok=True)
    saved: dict[int, dict[str, list[dict[str, Any]]]] = {}
    for index, page_chunk in enumerate(chunks):
        part_path = parts_dir / f"chunk_{index + 1:02d}.json"
        raw_path = parts_dir / f"chunk_{index + 1:02d}.raw.txt"
        if part_path.is_file():
            saved[index] = chunker.load_part(part_path, schema_doc, index)
            print(f"  Reusing saved chunk {index + 1}/{len(chunks)}.", flush=True)
            continue
        prompt = chunker.chunk_prompt(schema_doc, page_chunk, pdf.name, index, len(chunks))
        print(f"  Requesting page chunk {index + 1}/{len(chunks)}...", flush=True)
        response, _, finish_reason = call_with_retries(model, prompt, api_key)
        raw_path.write_text(response, encoding="utf-8")
        if finish_reason == "length":
            raise RuntimeError(f"Chunk {index + 1} hit the output limit; saved {raw_path}")
        parsed = pilot.parse_json_response(response)
        remapped = chunker.remap_chunk(parsed, schema_doc, index)
        part_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
        saved[index] = remapped
    merged = {name: [] for name in schema_doc.get("schema", schema_doc)["tables"]}
    for index in range(len(chunks)):
        if index not in saved:
            raise RuntimeError(f"Missing chunk {index + 1}; no combined output created")
        for table, rows in saved[index].items():
            merged[table].extend(rows)
    combined = {"tables": merged}
    combined_path.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    return combined


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", type=Path, default=Path("benchmark/results/schema_discovery/mse2_batched_run1.json"))
    parser.add_argument("--db", type=Path, default=Path("benchmark/results/schema_discovery/mse2_schema.db"))
    parser.add_argument("--pdf-dir", type=Path, default=Path("benchmark/mse2_catalysis/pdfs"))
    parser.add_argument("--work-dir", type=Path, default=Path("benchmark/results/schema_discovery/automatic_mse2_batch"), help="Separate folder for checkpoints, logs, summaries, and backups.")
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--yes", action="store_true", help="Skip the one confirmation for the whole batch")
    args = parser.parse_args()

    project_root = Path.cwd()
    schema_path = (project_root / args.schema).resolve()
    db_path = (project_root / args.db).resolve()
    pdf_dir = (project_root / args.pdf_dir).resolve()
    for path in (schema_path, db_path, pdf_dir):
        if not path.exists():
            raise FileNotFoundError(path)
    if args.model not in MODEL_RATES:
        raise ValueError(f"No cost estimate configured for {args.model!r}")
    api_key = os.environ.get("ORION_API_KEY")
    if not api_key:
        raise RuntimeError("ORION_API_KEY is not available in this PowerShell session; do not paste it into chat.")

    schema_doc = json.loads(schema_path.read_text(encoding="utf-8-sig"))
    pdfs = sorted(pdf_dir.glob("*.pdf"), key=lambda p: p.name.casefold())
    titles = existing_titles(db_path)
    remaining = [pdf for pdf in pdfs if not any(paper_matches_pdf(pdf.stem, title) for title in titles)]
    if not remaining:
        print("No unpopulated PDFs found.")
        return 0

    print(f"Database currently contains {len(titles)} papers.")
    print(f"Unpopulated PDFs found: {len(remaining)}")
    estimate_inputs = 0
    for pdf in remaining:
        pages = pilot.read_pdf(pdf)
        prompt = pilot.build_prompt(schema_doc, pages, pdf.name)
        estimate_inputs += int(len(prompt) / 4 * 1.2)
    input_rate, output_rate = MODEL_RATES[args.model]
    full_only_estimate = (estimate_inputs * input_rate + len(remaining) * pilot.MAX_OUTPUT_TOKENS * output_rate) / 1_000_000
    print(f"Estimated full-paper input: about {estimate_inputs:,} tokens.")
    print(f"Estimated upper-bound cost for full-paper attempts: about THB {full_only_estimate:.2f}.")
    print("If any paper needs page-chunk fallback, that adds requests and cost.")
    if not args.yes and input("Start the whole batch? [y/N] ").strip().casefold() != "y":
        print("Stopped before any Orion request.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = (project_root / args.work_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    backup_dir = run_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"mse2_schema_before_batch_{stamp}.db"
    shutil.copy2(db_path, backup_path)
    print(f"Saved starting database backup: {backup_path}", flush=True)

    pilot.MAX_OUTPUT_TOKENS = 16384
    report: list[dict[str, Any]] = []
    batch_stopped = False
    all_pdfs = {p.resolve(): i + 1 for i, p in enumerate(pdfs)}
    for order, pdf in enumerate(remaining, start=1):
        stable_no = all_pdfs[pdf.resolve()]
        tag = f"paper_{stable_no:02d}"
        full_json_path = run_dir / f"{tag}_full_relational.json"
        full_raw_path = run_dir / f"{tag}_full_relational.json.raw.txt"
        chunk_json_path = run_dir / f"{tag}_chunked_relational.json"
        parts_dir = run_dir / f"{tag}_parts"
        log_path = run_dir / f"{tag}.log"
        print(f"\n[{order}/{len(remaining)}] {pdf.name}", flush=True)
        item: dict[str, Any] = {"pdf": pdf.name, "status": "failed", "inserted": {}, "quality_flags": []}
        before_count = get_paper_count(db_path)
        parsed: dict[str, Any] | None = None
        extraction_mode = "full"

        try:
            if full_json_path.is_file():
                parsed = json.loads(full_json_path.read_text(encoding="utf-8-sig"))
                print("  Reusing saved full-paper JSON.", flush=True)
            elif chunk_json_path.is_file():
                parsed = json.loads(chunk_json_path.read_text(encoding="utf-8-sig"))
                extraction_mode = "chunked"
                print("  Reusing saved chunked JSON.", flush=True)
            elif parts_dir.is_dir() and any(parts_dir.glob("chunk_*.json")):
                pages = pilot.read_pdf(pdf)
                extraction_mode = "chunked"
                print("  Resuming saved page chunks before sending another full-paper request.", flush=True)
                parsed = extract_in_chunks(pdf, pages, schema_doc, api_key, args.model, parts_dir, chunk_json_path)
            else:
                pages = pilot.read_pdf(pdf)
                prompt = pilot.build_prompt(schema_doc, pages, pdf.name)
                response, usage, finish_reason = call_with_retries(args.model, prompt, api_key)
                full_raw_path.write_text(response, encoding="utf-8")
                if finish_reason == "length":
                    print("  Full-paper answer hit the output limit; switching to page chunks.", flush=True)
                    extraction_mode = "chunked"
                    parsed = extract_in_chunks(pdf, pages, schema_doc, api_key, args.model, parts_dir, chunk_json_path)
                else:
                    try:
                        parsed = pilot.parse_json_response(response)
                        full_json_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
                    except Exception as exc:
                        print(f"  Full-paper answer was not valid JSON ({exc}); switching to page chunks.", flush=True)
                        extraction_mode = "chunked"
                        parsed = extract_in_chunks(pdf, pages, schema_doc, api_key, args.model, parts_dir, chunk_json_path)

            if parsed is None:
                raise RuntimeError("No parsed extraction returned")
            item["mode"] = extraction_mode
            flags, duplicate_stats = quality_flags(parsed, schema_doc)
            item["duplicate_stats"] = duplicate_stats
            item["quality_flags"] = flags
            if flags:
                item["status"] = "review_required"
                print("  Held for review: " + "; ".join(flags), flush=True)
            else:
                temp_db = run_dir / f".{tag}_preflight.db"
                validate_on_copy(db_path, schema_doc, parsed, temp_db)
                inserted = pilot.validate_and_insert(db_path, schema_doc, parsed)
                after_count = get_paper_count(db_path)
                if after_count != before_count + 1:
                    raise RuntimeError(f"Expected Paper count to increase by 1; observed {before_count} -> {after_count}")
                fk_errors = get_fk_errors(db_path)
                if fk_errors:
                    raise RuntimeError(f"Foreign-key check after insert failed: {fk_errors[:10]}")
                item["inserted"] = inserted
                item["status"] = "inserted"
                print("  Inserted. Row counts: " + json.dumps(inserted, ensure_ascii=False), flush=True)
        except BatchAbortError as exc:
            item["error"] = str(exc)
            item["status"] = "stopped_on_orion_error"
            print(f"  Stopping the batch after Orion failed: {exc}", flush=True)
            batch_stopped = True
        except Exception as exc:
            item["error"] = str(exc)
            item["status"] = "failed_or_partial"
            print(f"  Not inserted automatically: {exc}", flush=True)
        item["backup"] = str(backup_path)
        item["log"] = str(log_path)
        log_path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
        report.append(item)
        (run_dir / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        if batch_stopped:
            print("Earlier papers stay in SQLite. Rerun the same command after Orion is healthy; inserted papers will be skipped and saved chunks reused.", flush=True)
            break

    inserted_count = sum(1 for item in report if item["status"] == "inserted")
    review_count = sum(1 for item in report if item["status"] == "review_required")
    failure_count = sum(1 for item in report if item["status"] in ("failed_or_partial", "stopped_on_orion_error"))
    print(f"\nBatch finished. Inserted {inserted_count}; held for review {review_count}; failed or partial {failure_count}.")
    print(f"Report: {run_dir / 'summary.json'}")
    print(f"Database: {db_path}")
    print("Chunked results with repeated-entity warnings were saved but were not inserted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



