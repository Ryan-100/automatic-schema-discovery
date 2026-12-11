"""Run five independent Boolean equivalence checks for grounded MSE2 LOO answers.

Use five terminals with --shard-index 0..4 and --shard-count 5. Each terminal
reads its own ORION_API_KEY. Stage 4 uses the held-out-paper reference answer
and the matching grounded Stage 3 v3 answer; it does not read the held-out PDF
directly. Failed grounding checks are recorded but do not block evaluation.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "benchmark" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import eval_comparative_judge as judge_api
import run_mse2_loo_stage3 as stage3

OUTPUT_ROOT = stage3.OUTPUT_ROOT
GROUND_TRUTH_ROOT = ROOT / "benchmark" / "results" / "design_eval"
DEFAULT_MODEL = judge_api.DEFAULT_MODEL
STAGE4_OUTPUT = OUTPUT_ROOT / "stage4_summary.json"
EXPECTED_GROUNDING_VERSION = "claim-ledger-v3.2"

DIMENSIONS: tuple[tuple[str, str, str], ...] = (
    (
        "numerical_equivalence",
        "Numerical equivalence",
        "Check whether relevant values, units, conditions, and quantitative comparisons in the candidate agree with the reference. Treat harmless rounding or unit conversion as acceptable. Do not accept contradictory values.",
    ),
    (
        "chemical_site_equivalence",
        "Chemical and active-site equivalence",
        "Check whether the catalyst, material composition, framework, active phase, active site, and coordination details needed for this answer agree with the reference.",
    ),
    (
        "mechanistic_equivalence",
        "Mechanistic equivalence",
        "Check whether the candidate's reaction pathway, intermediates, elementary steps, and rate-determining interpretation agree with the reference where these are relevant.",
    ),
    (
        "factual_precision",
        "Factual precision",
        "Check whether the candidate makes any materially false, contradictory, or unsupported factual claims relative to the reference. Concision is fine; do not require extra detail that is not needed to answer the question.",
    ),
    (
        "factual_recall",
        "Factual recall",
        "Check whether the candidate includes the essential findings from the reference needed to answer the question. Do not require copying every detail or sentence.",
    ),
)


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
    ordered, manifest_hash, questions = stage3.load_inputs()
    return ordered, manifest_hash, questions


def load_sources(
    split: dict[str, Any],
    question: dict[str, Any],
    manifest_hash: str,
) -> dict[str, Any]:
    qid = str(split["question_id"]).upper()
    db_path, _status_path, training_ids = stage3.verified_inputs(split, manifest_hash)
    original_answer_path = OUTPUT_ROOT / qid / "stage3_answer.json"
    db_hash = sha256_file(db_path)
    if not stage3.cached_answer_is_valid(original_answer_path, qid, manifest_hash, db_hash):
        raise ValueError(f"{qid}: original Stage 3 answer is missing or does not match its current LOO database.")
    candidate_path = OUTPUT_ROOT / qid / "stage3_grounded_v3.json"
    if not candidate_path.is_file():
        raise FileNotFoundError(f"{qid}: grounded Stage 3 v3 answer is missing: {candidate_path}")
    candidate_record = json.loads(candidate_path.read_text(encoding="utf-8"))
    grounding_check = candidate_record.get("grounding_check")
    if (
        str(candidate_record.get("question_id", "")).upper() != qid
        or candidate_record.get("grounding_version") != EXPECTED_GROUNDING_VERSION
        or candidate_record.get("manifest_sha256") != manifest_hash
        or candidate_record.get("database_sha256") != db_hash
        or candidate_record.get("original_stage3_sha256") != sha256_file(original_answer_path)
        or not isinstance(candidate_record.get("answer"), str)
        or not candidate_record["answer"].strip()
        or not isinstance(grounding_check, dict)
        or type(grounding_check.get("checks_passed")) is not bool
    ):
        raise ValueError(f"{qid}: grounded Stage 3 v3 answer does not match the current LOO inputs or is malformed.")

    gt_path = GROUND_TRUTH_ROOT / qid / f"ground_truth_direct_{qid}.json"
    if not gt_path.is_file():
        raise FileNotFoundError(f"{qid}: held-out-paper ground truth is missing: {gt_path}")
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    if (
        str(gt.get("question_id", "")).upper() != qid
        or int(gt.get("paper_id", -1)) != int(split["paper_id"])
        or str(gt.get("design_question", "")).strip() != str(question["design_question"]).strip()
        or not str(gt.get("ground_truth_answer", "")).strip()
    ):
        raise ValueError(f"{qid}: ground truth does not match the question and held-out paper.")

    return {
        "qid": qid,
        "paper_id": int(split["paper_id"]),
        "training_ids": training_ids,
        "task": str(split["question"]),
        "question_number": int(question["question_number"]),
        "candidate_path": candidate_path,
        "candidate_hash": sha256_file(candidate_path),
        "grounding_version": candidate_record["grounding_version"],
        "grounding_check_status": str(grounding_check.get("status", "unknown")),
        "grounding_checks_passed": grounding_check["checks_passed"],
        "candidate": candidate_record["answer"],
        "ground_truth_path": gt_path,
        "ground_truth_hash": sha256_file(gt_path),
        "ground_truth": str(gt["ground_truth_answer"]),
    }


def checkpoint_matches(data: dict[str, Any], source: dict[str, Any], manifest_hash: str, model: str) -> bool:
    return (
        data.get("dataset") == "mse2_loo"
        and data.get("stage") == 4
        and data.get("question_id") == source["qid"]
        and data.get("manifest_sha256") == manifest_hash
        and data.get("stage3_candidate_sha256") == source["candidate_hash"]
        and data.get("grounding_version") == source["grounding_version"]
        and data.get("ground_truth_sha256") == source["ground_truth_hash"]
        and data.get("judge_model") == model
        and isinstance(data.get("dimensions"), dict)
    )


def valid_dimension_result(key: str, value: Any) -> bool:
    return (
        isinstance(value, dict)
        and value.get("dimension") == key
        and type(value.get("acceptable")) is bool
        and isinstance(value.get("rationale"), str)
    )


def final_record_is_valid(path: Path, source: dict[str, Any], manifest_hash: str, model: str) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        dims = data.get("dimensions", {})
        if not checkpoint_matches(data, source, manifest_hash, model):
            return False
        if not all(valid_dimension_result(key, dims.get(key)) for key, _, _ in DIMENSIONS):
            return False
        expected = all(dims[key]["acceptable"] for key, _, _ in DIMENSIONS)
        return type(data.get("equivalent")) is bool and data["equivalent"] == expected
    except (OSError, ValueError, TypeError):
        return False


def dimension_prompt(
    source: dict[str, Any],
    key: str,
    label: str,
    criteria: str,
) -> tuple[str, str]:
    system = (
        "You are one independent scientific reviewer evaluating a candidate answer against a reference answer. "
        "Evaluate only the single assigned dimension. Do not assign an overall score or let strengths in other "
        "dimensions compensate for a failure in this one. Return one JSON object only."
    )
    user = f"""QUESTION ID: {source['qid']}
QUESTION:
{source['task']}

ASSIGNED DIMENSION: {label} ({key})
CRITERION:
{criteria}

REFERENCE ANSWER, prepared from the held-out source paper:
{source['ground_truth']}

CANDIDATE ANSWER, generated from the other 19 papers:
{source['candidate']}

Make one binary decision for this dimension only. Set acceptable=true only when the candidate is sufficiently faithful on this dimension. If the reference does not address this dimension, pass it only if the candidate adds no material contradiction or unsupported claim in this area. Be length-neutral and judge the scientific meaning, not wording.

Return exactly this JSON shape, with no numeric score or overall tier:
{{
  "dimension": "{key}",
  "acceptable": true,
  "rationale": "Brief explanation tied to the reference and candidate.",
  "matching_findings": ["Specific matching evidence, if any"],
  "failure_reasons": ["Specific mismatch or omission, or an empty list"]
}}"""
    return system, user


def evaluate_dimension(
    client: Any,
    model: str,
    source: dict[str, Any],
    key: str,
    label: str,
    criteria: str,
) -> dict[str, Any]:
    system, user = dimension_prompt(source, key, label, criteria)
    response = judge_api.call_judge_orion(client, model, system, user)
    if response.get("dimension") not in (None, key):
        raise ValueError(f"Judge returned dimension {response.get('dimension')!r}; expected {key!r}.")
    if type(response.get("acceptable")) is not bool:
        raise ValueError(f"Judge did not return a Boolean acceptable value for {key}.")
    return {
        "dimension": key,
        "label": label,
        "acceptable": response["acceptable"],
        "rationale": str(response.get("rationale", "")),
        "matching_findings": response.get("matching_findings", []),
        "failure_reasons": response.get("failure_reasons", []),
    }


def evaluate_question(
    split: dict[str, Any],
    question: dict[str, Any],
    manifest_hash: str,
    model: str,
    force: bool,
    inter_call_delay: float,
) -> None:
    source = load_sources(split, question, manifest_hash)
    out_dir = OUTPUT_ROOT / source["qid"]
    final_path = out_dir / "stage4_evaluation.json"
    work_path = out_dir / "stage4_working.json"
    error_path = out_dir / "stage4_error.json"
    if not force and final_record_is_valid(final_path, source, manifest_hash, model):
        print(f"[{source['qid']}] Stage 4 evaluation already verified; skipping.", flush=True)
        return

    dimensions: dict[str, Any] = {}
    if not force and work_path.exists():
        try:
            work = json.loads(work_path.read_text(encoding="utf-8"))
            if checkpoint_matches(work, source, manifest_hash, model):
                dimensions = {
                    key: value for key, value in work["dimensions"].items()
                    if key in {x[0] for x in DIMENSIONS} and valid_dimension_result(key, value)
                }
        except (OSError, ValueError, TypeError):
            dimensions = {}

    api_key = os.environ.get("ORION_API_KEY", "").strip()
    if not api_key:
        raise ValueError("ORION_API_KEY environment variable is required.")
    client = judge_api.get_client(api_key)

    for index, (key, label, criteria) in enumerate(DIMENSIONS):
        if key in dimensions:
            print(f"[{source['qid']}] {label}: reusing saved Boolean check.", flush=True)
            continue
        print(f"[{source['qid']}] Checking {label} ({index + 1}/5)...", flush=True)
        dimensions[key] = evaluate_dimension(client, model, source, key, label, criteria)
        atomic_json(work_path, {
            "dataset": "mse2_loo",
            "stage": 4,
            "question_id": source["qid"],
            "manifest_sha256": manifest_hash,
            "stage3_candidate_sha256": source["candidate_hash"],
            "grounding_version": source["grounding_version"],
            "ground_truth_sha256": source["ground_truth_hash"],
            "judge_model": model,
            "dimensions": dimensions,
            "checkpoint_updated_at_utc": datetime.now(timezone.utc).isoformat(),
        })
        if inter_call_delay and index < len(DIMENSIONS) - 1:
            time.sleep(inter_call_delay)

    equivalent = all(dimensions[key]["acceptable"] for key, _, _ in DIMENSIONS)
    record = {
        "dataset": "mse2_loo",
        "stage": 4,
        "question_id": source["qid"],
        "paper_id": source["paper_id"],
        "question_number": source["question_number"],
        "question_template": f"Question {source['question_number']}",
        "question": source["task"],
        "held_out_paper_id": source["paper_id"],
        "training_paper_ids": source["training_ids"],
        "judge_model": model,
        "evaluation_protocol": "Five independent Boolean checks against held-out ground truth; equivalent only when all five dimensions are acceptable. Grounding-check failures are recorded but do not exclude candidates.",
        "manifest_sha256": manifest_hash,
        "stage3_candidate_sha256": source["candidate_hash"],
        "grounding_version": source["grounding_version"],
        "ground_truth_sha256": source["ground_truth_hash"],
        "stage3_candidate_path": str(source["candidate_path"].resolve()),
        "grounding_check_status": source["grounding_check_status"],
        "grounding_checks_passed": source["grounding_checks_passed"],
        "ground_truth_path": str(source["ground_truth_path"].resolve()),
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dimensions": dimensions,
        "equivalent": equivalent,
        "failed_dimensions": [key for key, _, _ in DIMENSIONS if not dimensions[key]["acceptable"]],
    }
    atomic_json(final_path, record)
    work_path.unlink(missing_ok=True)
    error_path.unlink(missing_ok=True)
    print(f"[{source['qid']}] Stage 4 complete: {'EQUIVALENT' if equivalent else 'NOT EQUIVALENT'}.", flush=True)


def compile_summary(
    ordered: list[dict[str, Any]],
    questions: dict[str, dict[str, Any]],
    manifest_hash: str,
    model: str,
) -> int:
    records: list[dict[str, Any]] = []
    missing: list[str] = []
    for split in ordered:
        qid = str(split["question_id"]).upper()
        question = questions[qid]
        source = load_sources(split, question, manifest_hash)
        path = OUTPUT_ROOT / qid / "stage4_evaluation.json"
        if not final_record_is_valid(path, source, manifest_hash, model):
            missing.append(qid)
            continue
        records.append(json.loads(path.read_text(encoding="utf-8")))
    if missing:
        print(f"Stage 4 summary not ready: {len(missing)} evaluations are missing or invalid: {', '.join(missing)}", file=sys.stderr)
        return 2

    n = len(records)
    equivalent_count = sum(bool(r["equivalent"]) for r in records)
    grounding_pass_count = sum(r["grounding_checks_passed"] is True for r in records)
    dimension_summary: dict[str, dict[str, Any]] = {}
    for key, label, _criteria in DIMENSIONS:
        passed = sum(bool(r["dimensions"][key]["acceptable"]) for r in records)
        dimension_summary[key] = {
            "label": label,
            "acceptable_count": passed,
            "unacceptable_count": n - passed,
            "acceptable_percent": round(100 * passed / n, 1) if n else 0.0,
        }

    patterns: dict[str, int] = {}
    for record in records:
        failed = [key for key, _, _ in DIMENSIONS if not record["dimensions"][key]["acceptable"]]
        pattern = " + ".join(failed) if failed else "All checks passed"
        patterns[pattern] = patterns.get(pattern, 0) + 1

    co_failures: dict[str, dict[str, Any]] = {}
    for (left, left_label, _), (right, right_label, _) in itertools.combinations(DIMENSIONS, 2):
        x = [not r["dimensions"][left]["acceptable"] for r in records]
        y = [not r["dimensions"][right]["acceptable"] for r in records]
        both = sum(a and b for a, b in zip(x, y))
        left_rate = sum(x) / n if n else 0.0
        right_rate = sum(y) / n if n else 0.0
        joint = both / n if n else 0.0
        denom = math.sqrt(left_rate * (1-left_rate) * right_rate * (1-right_rate))
        phi = (joint - left_rate * right_rate) / denom if denom else None
        co_failures[f"{left}__{right}"] = {
            "dimensions": [left, right],
            "labels": [left_label, right_label],
            "both_failed_count": both,
            "phi_correlation": round(phi, 3) if phi is not None else None,
        }

    by_question_template: dict[str, dict[str, Any]] = {}
    for number in sorted({int(r["question_number"]) for r in records}):
        subset = [r for r in records if int(r["question_number"]) == number]
        key = f"Question {number}"
        by_question_template[key] = {
            "question_count": len(subset),
            "equivalent_count": sum(bool(r["equivalent"]) for r in subset),
            "equivalent_percent": round(100 * sum(bool(r["equivalent"]) for r in subset) / len(subset), 1),
            "dimension_pass_counts": {
                dim: sum(bool(r["dimensions"][dim]["acceptable"]) for r in subset)
                for dim, _, _ in DIMENSIONS
            },
        }

    summary = {
        "dataset": "mse2_loo",
        "stage": 4,
        "question_count": n,
        "evaluation_protocol": "Five separate Boolean judgments against held-out ground truth; all five must pass for equivalence. No averaged score or threshold. Grounding-check failures are recorded but do not exclude candidates.",
        "equivalent_count": equivalent_count,
        "not_equivalent_count": n - equivalent_count,
        "equivalent_percent": round(100 * equivalent_count / n, 1) if n else 0.0,
        "grounding_check_pass_count": grounding_pass_count,
        "grounding_check_fail_count": n - grounding_pass_count,
        "dimension_summary": dimension_summary,
        "failure_patterns": patterns,
        "dimension_co_failure": co_failures,
        "by_question_template": by_question_template,
        "manifest_sha256": manifest_hash,
        "compiled_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    atomic_json(STAGE4_OUTPUT, summary)

    lines = [
        "# MSE2 LOO Stage 4 Evaluation",
        "",
        f"- Questions evaluated: {n}",
        f"- Equivalent (all five checks passed): {equivalent_count} ({summary['equivalent_percent']}%)",
        f"- Not equivalent: {n-equivalent_count}",
        f"- Grounding checks passed: {grounding_pass_count}; failed: {n-grounding_pass_count}",
        "",
        "## Boolean checks",
        "",
        "| Dimension | Acceptable | Not acceptable | Pass rate |",
        "|---|---:|---:|---:|",
    ]
    for key, _, _ in DIMENSIONS:
        item = dimension_summary[key]
        lines.append(f"| {item['label']} | {item['acceptable_count']} | {item['unacceptable_count']} | {item['acceptable_percent']}% |")
    lines.extend(["", "## Results by question template", "", "| Template | Questions | Equivalent | Rate |", "|---|---:|---:|---:|"])
    for key, item in by_question_template.items():
        lines.append(f"| {key} | {item['question_count']} | {item['equivalent_count']} | {item['equivalent_percent']}% |")
    lines.extend(["", "## Failure patterns", ""])
    for key, count in sorted(patterns.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"- {key}: {count}")
    lines.extend(["", "## Dimension co-failures", "", "| Pair | Both failed | Phi correlation |", "|---|---:|---:|"])
    for item in co_failures.values():
        corr = "n/a" if item["phi_correlation"] is None else str(item["phi_correlation"])
        lines.append(f"| {item['labels'][0]} + {item['labels'][1]} | {item['both_failed_count']} | {corr} |")
    md_path = OUTPUT_ROOT / "stage4_summary.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Stage 4 summary saved: {STAGE4_OUTPUT} and {md_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard-index", type=int, default=0, help="Zero-based shard index.")
    parser.add_argument("--shard-count", type=int, default=5, help="Number of disjoint terminal shards.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--force", action="store_true", help="Re-evaluate completed questions.")
    parser.add_argument("--preflight", action="store_true", help="Validate assigned inputs without API calls.")
    parser.add_argument("--summary-only", action="store_true", help="Compile the report after all evaluations finish.")
    parser.add_argument("--inter-call-delay", type=float, default=0.5, help="Pause between the five checks for rate control.")
    args = parser.parse_args()
    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        parser.error("--shard-index must be between zero and --shard-count minus one.")
    if args.inter_call_delay < 0:
        parser.error("--inter-call-delay cannot be negative.")

    try:
        ordered, manifest_hash, questions = load_inputs()
    except Exception as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2

    if args.summary_only:
        return compile_summary(ordered, questions, manifest_hash, args.model)

    shard = [row for index, row in enumerate(ordered) if index % args.shard_count == args.shard_index]
    sources: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for split in shard:
        qid = str(split["question_id"]).upper()
        try:
            sources[qid] = load_sources(split, questions[qid], manifest_hash)
        except Exception as exc:
            errors.append(f"{qid}: {exc}")
    if errors:
        print("Stage 4 preflight blocked:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 2

    print(f"Preflight OK: shard {args.shard_index + 1}/{args.shard_count}; {len(shard)} v3.2 grounded answers and held-out references.", flush=True)
    print("Assigned questions: " + ", ".join(str(row["question_id"]) for row in shard), flush=True)
    if args.preflight:
        return 0
    if not os.environ.get("ORION_API_KEY", "").strip():
        print("Set ORION_API_KEY in this terminal before running Stage 4.", file=sys.stderr)
        return 2

    failures = 0
    for index, split in enumerate(shard, start=1):
        qid = str(split["question_id"]).upper()
        print(f"\nShard progress {index}/{len(shard)}", flush=True)
        try:
            evaluate_question(split, questions[qid], manifest_hash, args.model, args.force, args.inter_call_delay)
        except Exception as exc:
            failures += 1
            atomic_json(OUTPUT_ROOT / qid / "stage4_error.json", {
                "dataset": "mse2_loo",
                "stage": 4,
                "question_id": qid,
                "manifest_sha256": manifest_hash,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "error": str(exc),
            })
            print(f"[{qid}] FAILED: {exc}", file=sys.stderr, flush=True)
    print(f"\nStage 4 shard finished: {len(shard) - failures}/{len(shard)} succeeded; {failures} failed.", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
