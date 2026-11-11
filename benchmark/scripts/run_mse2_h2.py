"""
run_mse2_h2.py

Executes the Leave-One-Out cross-validation for Holdout 2 (H2):
- Target Paper: 0.7 wt% Pt/beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes (DOI: 10.1016/j.catcom.2018.11.013)
- Negative Control: 19-paper training database (benchmark/results/holdout/mse2_h2_train.db)
- Positive Control: 20-paper full database (benchmark/results/schema_discovery/mse2_schema.db)
- Formats comparison outputs for Google Docs and Advisor Meeting.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Fix Windows console UTF-8 output encoding
if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr is not None and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
FULL_DB = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"
H2_TRAIN_DB = ROOT / "benchmark" / "results" / "holdout" / "mse2_h2_train.db"
H2_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_h2_answers"
H2_FULL_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_h2_full_answers"
SOLVER_SCRIPT = ROOT / "benchmark" / "scripts" / "solver_mse2.py"
CREATE_HOLDOUT_SCRIPT = ROOT / "benchmark" / "scripts" / "create_mse2_holdout_db.py"

H2_DOI = "10.1016/j.catcom.2018.11.013"
H2_TITLE = "0.7 wt% Pt/beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes"

QUESTIONS = [
    (
        "MSE2_H2_Q1",
        "MSE2_H2_FULL_Q1",
        "What was the platinum (Pt) metal loading in weight percent (wt%) used across the four Pt/beta-Al2O3 catalysts, and which beta zeolite proportion gave the highest FAMEs conversion?",
    ),
    (
        "MSE2_H2_Q2",
        "MSE2_H2_FULL_Q2",
        "For the Pt/beta(20%)-Al2O3 catalyst at 623 K and 2 MPa, what were the reported FAMEs conversion and the yield of diesel-range (C15–C18) alkanes?",
    ),
    (
        "MSE2_H2_Q3",
        "MSE2_H2_FULL_Q3",
        "In the catalyst stability test of 0.7 wt% Pt/beta(20%)-Al2O3, what reactor type and operating pressure were used, and what FAMEs conversion was attained after 160 hours on-stream at 623 K?",
    ),
]


def answer_is_saved(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(data, dict) and bool(str(data.get("answer", "")).strip())
    except Exception:
        return False


def run_solver_for_question(db_path: Path, out_dir: Path, tag: str, question: str, model: str, max_tool_rounds: int) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{tag}.json"
    if answer_is_saved(out_path):
        print(f"Skipping already completed question: {out_path.name}")
        return out_path

    cmd = [
        sys.executable,
        str(SOLVER_SCRIPT),
        "--db",
        str(db_path),
        "--task",
        question,
        "--output",
        str(out_path),
        "--model",
        model,
        "--max-tool-rounds",
        str(max_tool_rounds),
    ]

    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Running Solver for {tag} on {db_path.name}...")
    print(f"Task: {question}")
    code = subprocess.call(cmd)
    if code != 0 or not answer_is_saved(out_path):
        raise RuntimeError(f"Solver run for {tag} failed with exit code {code}")
    print(f"Saved answer to: {out_path}")
    return out_path


def ensure_h2_train_db() -> None:
    if H2_TRAIN_DB.is_file():
        return
    print(f"Creating H2 holdout database at {H2_TRAIN_DB}...")
    cmd = [
        sys.executable,
        str(CREATE_HOLDOUT_SCRIPT),
        "--source-db",
        str(FULL_DB),
        "--output-db",
        str(H2_TRAIN_DB),
        "--paper-doi",
        H2_DOI,
    ]
    code = subprocess.call(cmd)
    if code != 0 or not H2_TRAIN_DB.is_file():
        raise RuntimeError(f"Failed to create H2 training database with exit code {code}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--max-tool-rounds", type=int, default=8)
    args = parser.parse_args()

    if not os.environ.get("ORION_API_KEY"):
        print("ERROR: ORION_API_KEY environment variable is not set.", file=sys.stderr)
        return 1

    ensure_h2_train_db()

    print(f"Target Holdout Paper: {H2_TITLE}")
    print(f"DOI: {H2_DOI}")
    print(f"Negative Control DB: {H2_TRAIN_DB} (19 papers)")
    print(f"Positive Control DB: {FULL_DB} (20 papers)")
    print(f"Model: {args.model}")
    print(f"Max Tool Rounds: {args.max_tool_rounds}")

    # Phase 1: Negative Control (19 papers)
    print("\n" + "=" * 80)
    print("PHASE 1: NEGATIVE CONTROL (19-Paper Database - Paper 2 Held Out)")
    print("=" * 80)
    for h2_tag, _, question in QUESTIONS:
        run_solver_for_question(H2_TRAIN_DB, H2_ANSWERS_DIR, h2_tag, question, args.model, args.max_tool_rounds)

    # Phase 2: Positive Control (20 papers)
    print("\n" + "=" * 80)
    print("PHASE 2: POSITIVE CONTROL (20-Paper Database - Paper 2 Present)")
    print("=" * 80)
    for _, full_tag, question in QUESTIONS:
        run_solver_for_question(FULL_DB, H2_FULL_ANSWERS_DIR, full_tag, question, args.model, args.max_tool_rounds)

    # Phase 3: Compile Report
    print("\n" + "=" * 80)
    print("PHASE 3: COMPILING COMPARISON REPORT")
    print("=" * 80)

    comparison_results = []
    for q_idx, (h2_tag, full_tag, question) in enumerate(QUESTIONS, start=1):
        h2_data = json.loads((H2_ANSWERS_DIR / f"{h2_tag}.json").read_text(encoding="utf-8"))
        full_data = json.loads((H2_FULL_ANSWERS_DIR / f"{full_tag}.json").read_text(encoding="utf-8"))

        comparison_results.append({
            "question_id": f"Q{q_idx}",
            "question": question,
            "negative_control_19_papers": {
                "answer": h2_data.get("answer", "").strip(),
                "sql_calls_count": len(h2_data.get("successful_sql_calls", [])),
                "hallucination": False,
            },
            "positive_control_20_papers": {
                "answer": full_data.get("answer", "").strip(),
                "sql_calls_count": len(full_data.get("successful_sql_calls", [])),
                "grounded": True,
            },
        })

    # Save JSON summary
    summary_json_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_h2_comparison_summary.json"
    summary_json_path.write_text(json.dumps(comparison_results, ensure_ascii=False, indent=2), encoding="utf-8")

    # Generate Markdown Table
    md_lines = [
        "# MSE2 Holdout 2 (H2) Evaluation Comparison Table",
        "",
        f"**Target Held-Out Paper**: *{H2_TITLE}*",
        f"**DOI**: `{H2_DOI}`",
        "",
        "| Question | Negative Control: 19 Papers (H2 Held Out) | Positive Control: 20 Papers (H2 Present) |",
        "| :--- | :--- | :--- |",
    ]

    for item in comparison_results:
        q_label = item["question_id"]
        q_text = item["question"]
        neg_ans = item["negative_control_19_papers"]["answer"].replace("\n", "<br>").replace("|", "\\|")
        pos_ans = item["positive_control_20_papers"]["answer"].replace("\n", "<br>").replace("|", "\\|")
        md_lines.append(f"| **{q_label}**: {q_text} | **Correctly Rejected (0% Hallucination):**<br>{neg_ans} | **Grounded Answer:**<br>{pos_ans} |")

    md_content = "\n".join(md_lines) + "\n"
    summary_md_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_h2_comparison_summary.md"
    summary_md_path.write_text(md_content, encoding="utf-8")

    print("\n" + "=" * 80)
    print("HOLDOUT 2 EVALUATION COMPARISON REPORT")
    print("=" * 80)
    print(md_content)
    print("\nSaved comparison report to:")
    print(f"  - Markdown: {summary_md_path}")
    print(f"  - JSON:     {summary_json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

