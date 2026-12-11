"""Run only Stage 1 (schema discovery) and Stage 2 (population) for MSE2 LOO.

Three terminals can run disjoint shards using --shard-index 0/1/2 and
--shard-count 3. Each process reads its own ORION_API_KEY from the environment.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "benchmark" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import populate_mse2_parallel
import schema_discovery_parallel

MANIFEST_PATH = ROOT / "benchmark" / "data" / "mse2_loo_manifest.json"
PDF_DIR = ROOT / "benchmark" / "mse2_catalysis" / "pdfs"
OUTPUT_ROOT = ROOT / "benchmark" / "results" / "mse2_loo"
PDF_TEXT_CACHE = OUTPUT_ROOT / "_pdf_text_cache"
DEFAULT_MODEL = "Qwen 3.8-27B"

# Paper 20's local PDF uses a shortened title. Keep this explicit mapping
# rather than allowing a fuzzy matcher to guess the target source.
PDF_OVERRIDES = {
    20: "Copper Nanoparticles Catalyst for 3-Methylindole Synthesis.pdf",
}


def normalize_title(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def load_and_validate_manifest() -> tuple[dict[str, Any], str]:
    raw = MANIFEST_PATH.read_bytes()
    manifest = json.loads(raw)
    digest = hashlib.sha256(raw).hexdigest()
    papers = manifest.get("corpus_papers", [])
    splits = manifest.get("question_splits", [])
    paper_ids = {int(p["paper_id"]) for p in papers}
    qids = [str(s["question_id"]) for s in splits]
    if len(papers) != 20 or len(paper_ids) != 20 or len(splits) != 60 or len(set(qids)) != 60:
        raise ValueError("Manifest must contain 20 unique papers and 60 unique question splits.")
    if any(int(s["training_paper_ids"].__len__()) != 19 for s in splits):
        raise ValueError("Every question split must contain exactly 19 training paper IDs.")
    for split in splits:
        held_out = int(split["paper_id"])
        expected = paper_ids - {held_out}
        actual = {int(pid) for pid in split["training_paper_ids"]}
        if actual != expected or held_out in actual:
            raise ValueError(f"Invalid or leaky training split for {split['question_id']}.")
    counts: dict[int, int] = {}
    for split in splits:
        pid = int(split["paper_id"])
        counts[pid] = counts.get(pid, 0) + 1
    if any(counts.get(pid, 0) != 3 for pid in paper_ids):
        raise ValueError("Manifest must have exactly three questions per held-out paper.")
    return manifest, digest


def map_pdfs(papers: list[dict[str, Any]]) -> dict[int, Path]:
    available = list(PDF_DIR.glob("*.pdf"))
    if len(available) != 20:
        raise ValueError(f"Expected 20 source PDFs in {PDF_DIR}; found {len(available)}.")
    by_name = {p.name: p for p in available}
    mapping: dict[int, Path] = {}
    used: set[Path] = set()
    for paper in papers:
        pid = int(paper["paper_id"])
        if pid in PDF_OVERRIDES:
            chosen = by_name.get(PDF_OVERRIDES[pid])
            if chosen is None:
                raise FileNotFoundError(f"Expected PDF override missing: {PDF_OVERRIDES[pid]}")
        else:
            target = normalize_title(str(paper["title"]))
            ranked = sorted(
                ((difflib.SequenceMatcher(None, target, normalize_title(p.stem)).ratio(), p) for p in available),
                key=lambda item: item[0],
                reverse=True,
            )
            score, chosen = ranked[0]
            runner_up = ranked[1][0] if len(ranked) > 1 else 0.0
            if score < 0.86 or score - runner_up < 0.03:
                raise ValueError(
                    f"PDF mapping for paper {pid} is ambiguous (best={score:.3f}, next={runner_up:.3f}); review source filenames."
                )
        if chosen in used:
            raise ValueError(f"Two paper IDs map to the same PDF: {chosen.name}")
        used.add(chosen)
        mapping[pid] = chosen
    if len(mapping) != 20:
        raise ValueError("Could not map all 20 paper IDs to distinct PDFs.")
    return mapping


def atomic_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    temp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


def valid_schema(path: Path, question_id: str, manifest_hash: str, training_ids: list[int]) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return (
            data.get("question_id") == question_id
            and data.get("manifest_sha256") == manifest_hash
            and data.get("training_paper_ids") == training_ids
            and bool(data.get("schema", {}).get("tables"))
        )
    except (OSError, ValueError, TypeError):
        return False


def valid_stage2(
    path: Path,
    db_path: Path,
    schema_path: Path,
    question_id: str,
    manifest_hash: str,
    training_ids: list[int],
) -> bool:
    try:
        status = json.loads(path.read_text(encoding="utf-8"))
        if not (
            status.get("question_id") == question_id
            and status.get("manifest_sha256") == manifest_hash
            and status.get("stage1_schema_sha256") == hashlib.sha256(schema_path.read_bytes()).hexdigest()
            and status.get("training_paper_ids") == training_ids
            and status.get("paper_count") == 19
            and status.get("foreign_key_errors") == 0
            and db_path.is_file()
        ):
            return False
        with sqlite3.connect(db_path) as conn:
            table_names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "Paper" not in table_names:
                return False
            return int(conn.execute('SELECT COUNT(*) FROM "Paper"').fetchone()[0]) == 19
    except (OSError, ValueError, TypeError, sqlite3.Error):
        return False


def build_holdout_digest(
    training_ids: list[int], pdf_map: dict[int, Path], cache_dir: Path
) -> tuple[str, list[dict[str, str]]]:
    entries: list[str] = []
    metadata: list[dict[str, str]] = []
    for paper_id in training_ids:
        pdf_path = pdf_map[paper_id]
        text = schema_discovery_parallel.extract_pdf_text_cached(pdf_path, cache_dir)
        lines = [line.strip() for line in text[:3500].splitlines() if line.strip()]
        summary = " ".join(lines)[:1800]
        entries.append(f'<paper id="P{paper_id:02d}" title="{pdf_path.stem}">\n{summary}\n</paper>')
        metadata.append({"paper_id": str(paper_id), "pdf_filename": pdf_path.name})
    return "\n\n".join(entries), metadata


def run_question(
    split: dict[str, Any],
    pdf_map: dict[int, Path],
    manifest_hash: str,
    model: str,
    concurrency: int,
    force: bool,
) -> None:
    qid = str(split["question_id"])
    held_out = int(split["paper_id"])
    training_ids = [int(pid) for pid in split["training_paper_ids"]]
    out_dir = OUTPUT_ROOT / qid
    schema_path = out_dir / "stage1_schema.json"
    db_path = out_dir / "stage2.sqlite"
    stage2_status_path = out_dir / "stage2_status.json"

    if not force and valid_schema(schema_path, qid, manifest_hash, training_ids):
        print(f"[{qid}] Stage 1 already complete; reusing schema.", flush=True)
        schema_payload = json.loads(schema_path.read_text(encoding="utf-8"))
    else:
        print(f"[{qid}] Stage 1: discovering schema from 19 papers (paper {held_out} excluded).", flush=True)
        t0 = time.time()
        digest, pdf_metadata = build_holdout_digest(training_ids, pdf_map, PDF_TEXT_CACHE)
        question = str(split["question"])
        prompt = schema_discovery_parallel.build_digest_prompt(question, digest, paper_count=19)
        api_key = os.environ.get("ORION_API_KEY", "")
        response = schema_discovery_parallel.call_orion(model, prompt, api_key)
        schema = schema_discovery_parallel.parse_json_response(response["content"])
        if not schema.get("tables"):
            raise ValueError(f"{qid}: Stage 1 returned an empty schema.")
        schema_payload = {
            "dataset": "mse2_loo",
            "stage": 1,
            "question_id": qid,
            "paper_id": held_out,
            "research_question": question,
            "model": model,
            "discovery_mode": "holdout_filtered_corpus_digest",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds": round(time.time() - t0, 2),
            "manifest_sha256": manifest_hash,
            "training_paper_ids": training_ids,
            "training_papers": pdf_metadata,
            "schema": schema,
            "raw_output": response["content"],
            "usage": response.get("usage", {}),
        }
        atomic_json(schema_path, schema_payload)
        print(f"[{qid}] Stage 1 complete: {len(schema['tables'])} tables in {schema_payload['elapsed_seconds']:.1f}s.", flush=True)

    if not force and valid_stage2(stage2_status_path, db_path, schema_path, qid, manifest_hash, training_ids):
        print(f"[{qid}] Stage 2 already complete and verified; moving on.", flush=True)
        return

    print(f"[{qid}] Stage 2: extracting from 19 papers with {concurrency} workers.", flush=True)
    t0 = time.time()
    selected_pdfs = [pdf_map[pid] for pid in training_ids]
    result = populate_mse2_parallel.run_parallel_population(
        schema_path=schema_path,
        db_path=db_path,
        pdf_dir=PDF_DIR,
        pdf_paths=selected_pdfs,
        work_dir=out_dir / "stage2_parts",
        model=model,
        concurrency=concurrency,
        force=force,
    )
    with sqlite3.connect(db_path) as conn:
        paper_count = int(conn.execute('SELECT COUNT(*) FROM "Paper"').fetchone()[0])
        fk_errors = len(list(conn.execute("PRAGMA foreign_key_check")))
    if result.get("paper_count") != 19 or paper_count != 19:
        raise RuntimeError(f"{qid}: Stage 2 expected 19 source papers; worker/database counts were {result.get('paper_count')}/{paper_count}.")
    if fk_errors:
        raise RuntimeError(f"{qid}: Stage 2 database has {fk_errors} foreign-key errors.")
    status = {
        "stage": 2,
        "question_id": qid,
        "paper_id": held_out,
        "model": model,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.time() - t0, 2),
        "manifest_sha256": manifest_hash,
        "stage1_schema_sha256": hashlib.sha256(schema_path.read_bytes()).hexdigest(),
        "training_paper_ids": training_ids,
        "training_pdf_files": [p.name for p in selected_pdfs],
        "paper_count": paper_count,
        "foreign_key_errors": fk_errors,
        "total_inserted": result.get("total_inserted", {}),
    }
    atomic_json(stage2_status_path, status)
    print(f"[{qid}] Stage 2 complete: {paper_count}/19 papers, 0 FK errors, {status['elapsed_seconds']:.1f}s.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard-index", type=int, default=0, help="Zero-based shard index (0, 1, or 2).")
    parser.add_argument("--shard-count", type=int, default=3, help="Number of disjoint terminal shards.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--concurrency", type=int, default=3, help="Stage 2 parallel API requests per API key.")
    parser.add_argument("--force", action="store_true", help="Rerun completed questions in this shard.")
    parser.add_argument("--preflight", action="store_true", help="Validate manifest, PDF mapping, and shard without API calls.")
    args = parser.parse_args()
    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        parser.error("--shard-index must be between 0 and --shard-count minus one.")
    if args.concurrency < 1:
        parser.error("--concurrency must be at least 1.")

    manifest, manifest_hash = load_and_validate_manifest()
    pdf_map = map_pdfs(manifest["corpus_papers"])
    ordered = sorted(manifest["question_splits"], key=lambda row: (int(row["paper_id"]), int(row["question_number"])))
    shard = [row for index, row in enumerate(ordered) if index % args.shard_count == args.shard_index]
    if args.preflight:
        print(f"Preflight OK: {len(ordered)} total questions; shard {args.shard_index + 1}/{args.shard_count} has {len(shard)}.")
        print(f"Validated 20 distinct PDF mappings and 19 training papers per question. Manifest SHA-256: {manifest_hash}")
        print("Assigned questions: " + ", ".join(str(row["question_id"]) for row in shard))
        return 0
    if not os.environ.get("ORION_API_KEY", "").strip():
        print("ORION_API_KEY is not set in this terminal's environment.", file=sys.stderr)
        return 2

    print(f"Starting Stage 1+2 for {len(shard)} questions on shard {args.shard_index + 1}/{args.shard_count}; model={args.model}; per-key concurrency={args.concurrency}.", flush=True)
    failures = 0
    for index, split in enumerate(shard, start=1):
        print(f"\nShard progress {index}/{len(shard)}", flush=True)
        try:
            run_question(split, pdf_map, manifest_hash, args.model, args.concurrency, args.force)
        except Exception as exc:
            failures += 1
            print(f"[{split['question_id']}] FAILED: {exc}", file=sys.stderr, flush=True)
    print(f"\nShard finished: {len(shard) - failures}/{len(shard)} succeeded; {failures} failed. Stage 3 was not run.", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
