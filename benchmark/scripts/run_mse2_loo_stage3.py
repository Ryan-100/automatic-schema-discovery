"""Run Stage 3 answers against verified MSE2 leave-one-out databases.

Five terminals can run disjoint shards with --shard-index 0..4 and
--shard-count 5. Each process reads its own ORION_API_KEY from the environment.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "benchmark" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import run_mse2_loo_stage12 as stage12
import solver_mse2

QUESTIONS_PATH = ROOT / "benchmark" / "data" / "mse2_design_questions.json"
OUTPUT_ROOT = ROOT / "benchmark" / "results" / "mse2_loo"
DEFAULT_MODEL = solver_mse2.DEFAULT_MODEL


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def load_inputs() -> tuple[list[dict[str, Any]], str, dict[str, dict[str, Any]]]:
    manifest, manifest_hash = stage12.load_and_validate_manifest()
    questions_data = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    questions = {str(q["question_id"]).upper(): q for q in questions_data.get("design_questions", [])}
    splits = manifest["question_splits"]
    split_ids = {str(s["question_id"]).upper() for s in splits}
    if split_ids != set(questions) or len(questions) != 60:
        raise ValueError("Question file and LOO manifest must contain the same 60 question IDs.")
    for split in splits:
        qid = str(split["question_id"]).upper()
        q = questions[qid]
        if int(q["paper_id"]) != int(split["paper_id"]):
            raise ValueError(f"{qid}: question source paper disagrees with the LOO manifest.")
        if str(q["design_question"]).strip() != str(split["question"]).strip():
            raise ValueError(f"{qid}: question text disagrees with the LOO manifest.")
    ordered = sorted(splits, key=lambda row: (int(row["paper_id"]), int(row["question_number"])))
    return ordered, manifest_hash, questions


def verified_inputs(split: dict[str, Any], manifest_hash: str) -> tuple[Path, Path, list[int]]:
    qid = str(split["question_id"]).upper()
    training_ids = [int(pid) for pid in split["training_paper_ids"]]
    out_dir = OUTPUT_ROOT / qid
    schema_path = out_dir / "stage1_schema.json"
    status_path = out_dir / "stage2_status.json"
    db_path = out_dir / "stage2.sqlite"
    if not stage12.valid_schema(schema_path, qid, manifest_hash, training_ids):
        raise ValueError(f"{qid}: Stage 1 schema is missing or does not match this LOO manifest.")
    if not stage12.valid_stage2(status_path, db_path, schema_path, qid, manifest_hash, training_ids):
        raise ValueError(f"{qid}: Stage 2 database is missing or not verified for its 19-paper split.")
    return db_path, status_path, training_ids


def cached_answer_is_valid(path: Path, qid: str, manifest_hash: str, db_hash: str) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return (
            data.get("dataset") == "mse2_loo"
            and data.get("stage") == 3
            and data.get("question_id") == qid
            and data.get("manifest_sha256") == manifest_hash
            and data.get("database_sha256") == db_hash
            and bool(str(data.get("answer", "")).strip())
        )
    except (OSError, ValueError, TypeError):
        return False


def run_question(
    split: dict[str, Any],
    manifest_hash: str,
    model: str,
    max_tool_rounds: int,
    max_output_tokens: int,
    force: bool,
) -> None:
    qid = str(split["question_id"]).upper()
    paper_id = int(split["paper_id"])
    task = str(split["question"])
    out_dir = OUTPUT_ROOT / qid
    answer_path = out_dir / "stage3_answer.json"
    db_path, _status_path, training_ids = verified_inputs(split, manifest_hash)
    db_hash = sha256_file(db_path)

    if not force and cached_answer_is_valid(answer_path, qid, manifest_hash, db_hash):
        print(f"[{qid}] Stage 3 answer already complete and verified; skipping.", flush=True)
        return

    api_key = os.environ.get("ORION_API_KEY", "").strip()
    if not api_key:
        raise ValueError("ORION_API_KEY environment variable is required.")

    db = solver_mse2.ReadOnlyDatabase(db_path)
    try:
        paper_count = int(db.connection.execute('SELECT COUNT(*) FROM "Paper"').fetchone()[0])
        if paper_count != 19:
            raise ValueError(f"{qid}: solver opened a database with {paper_count} papers, expected 19.")
        print(f"[{qid}] Answering from the verified 19-paper LOO database.", flush=True)
        answer, usage = solver_mse2.run_agent(
            task=task,
            db=db,
            model=model,
            api_key=api_key,
            max_tool_rounds=max_tool_rounds,
            max_output_tokens=max_output_tokens,
        )
        report = {
            "dataset": "mse2_loo",
            "stage": 3,
            "question_id": qid,
            "paper_id": paper_id,
            "question": task,
            "model": model,
            "database": str(db_path.resolve()),
            "database_sha256": db_hash,
            "database_paper_count": paper_count,
            "held_out_paper_id": paper_id,
            "training_paper_ids": training_ids,
            "manifest_sha256": manifest_hash,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "answer": answer,
            "successful_sql_calls": [
                entry for entry in db.tool_log
                if entry.get("tool") == "run_sql" and "error" not in entry
            ],
            "tool_errors": [entry for entry in db.tool_log if "error" in entry],
            "usage_by_turn": usage,
            "tool_log": db.tool_log,
            "database_modified": False,
        }
        atomic_json(answer_path, report)
        print(f"[{qid}] Stage 3 complete; answer and SQL log saved.", flush=True)
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard-index", type=int, default=0, help="Zero-based shard index.")
    parser.add_argument("--shard-count", type=int, default=5, help="Number of disjoint terminal shards.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-tool-rounds", type=int, default=solver_mse2.DEFAULT_MAX_TOOL_ROUNDS)
    parser.add_argument("--max-output-tokens", type=int, default=4096)
    parser.add_argument("--force", action="store_true", help="Regenerate answers already verified for this database.")
    parser.add_argument("--preflight", action="store_true", help="Validate assigned LOO inputs without API calls.")
    args = parser.parse_args()
    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        parser.error("--shard-index must be between zero and --shard-count minus one.")
    if not 1 <= args.max_tool_rounds <= 20:
        parser.error("--max-tool-rounds must be between 1 and 20.")
    if not 128 <= args.max_output_tokens <= 16384:
        parser.error("--max-output-tokens must be between 128 and 16384.")

    try:
        ordered, manifest_hash, _questions = load_inputs()
    except Exception as exc:
        print(f"Preflight error: {exc}", file=sys.stderr)
        return 2

    shard = [row for index, row in enumerate(ordered) if index % args.shard_count == args.shard_index]
    errors: list[str] = []
    for split in shard:
        try:
            verified_inputs(split, manifest_hash)
        except Exception as exc:
            errors.append(f"{split['question_id']}: {exc}")
    if errors:
        print("Stage 3 blocked: some assigned Stage 1/2 inputs are not verified:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 2

    print(
        f"Preflight OK: shard {args.shard_index + 1}/{args.shard_count}; "
        f"{len(shard)} verified LOO databases; manifest SHA-256 {manifest_hash}.",
        flush=True,
    )
    print("Assigned questions: " + ", ".join(str(row["question_id"]) for row in shard), flush=True)
    if args.preflight:
        return 0

    if not os.environ.get("ORION_API_KEY", "").strip():
        print("Set ORION_API_KEY in this terminal before running Stage 3.", file=sys.stderr)
        return 2

    failures = 0
    for index, split in enumerate(shard, start=1):
        print(f"\nShard progress {index}/{len(shard)}", flush=True)
        try:
            run_question(
                split,
                manifest_hash,
                args.model,
                args.max_tool_rounds,
                args.max_output_tokens,
                args.force,
            )
        except Exception as exc:
            failures += 1
            qid = str(split["question_id"]).upper()
            error_path = OUTPUT_ROOT / qid / "stage3_error.json"
            atomic_json(error_path, {
                "dataset": "mse2_loo",
                "stage": 3,
                "question_id": qid,
                "manifest_sha256": manifest_hash,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "error": str(exc),
            })
            print(f"[{qid}] FAILED: {exc}", file=sys.stderr, flush=True)
    print(f"\nStage 3 shard finished: {len(shard) - failures}/{len(shard)} succeeded; {failures} failed.", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
