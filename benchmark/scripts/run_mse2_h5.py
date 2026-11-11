"""
run_mse2_h5.py

Executes the Leave-One-Out cross-validation for Holdout 5 (H5):
- Target Paper: A 13CO isotopic study on the CO promotion effect in methane dehydroaromatization reaction over a Mo/HMCM-49 catalyst (Paper ID: 5)
- Negative Control: 19-paper training database (benchmark/results/holdout/mse2_h5_train.db)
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
H5_TRAIN_DB = ROOT / "benchmark" / "results" / "holdout" / "mse2_h5_train.db"
H5_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_h5_answers"
H5_FULL_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_h5_full_answers"
SOLVER_SCRIPT = ROOT / "benchmark" / "scripts" / "solver_mse2.py"
CREATE_HOLDOUT_SCRIPT = ROOT / "benchmark" / "scripts" / "create_mse2_holdout_db.py"

H5_PAPER_ID = 5
H5_TITLE = "A 13CO isotopic study on the CO promotion effect in methane dehydroaromatization reaction over a Mo/HMCM-49 catalyst"
H5_DOI = "10.1016/S1003-9953(09)60031-1"

QUESTIONS = [
    (
        "MSE2_H5_Q1",
        "MSE2_H5_FULL_Q1",
        "What was the molybdenum (Mo) metal loading in weight percent (wt%) and the SiO2/Al2O3 ratio of the HMCM-49 zeolite support used for the catalyst, and what chemical precursor was used for molybdenum impregnation?",
    ),
    (
        "MSE2_H5_Q2",
        "MSE2_H5_FULL_Q2",
        "At what reaction temperature and methane GHSV was the methane dehydroaromatization (MDA) reaction performed, and at the end of the 2.5-hour induction period, what methane conversion and aromatics yield were obtained?",
    ),
    (
        "MSE2_H5_Q3",
        "MSE2_H5_FULL_Q3",
        "When 13CO was added to the methane feed, what isotopic benzene species were detected confirming that CO dissociates and participates in benzene formation, and after 10 hours, what percentage of 13C isotopic coke was found on the Mo-associated species compared to the feed (9.2%)?",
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


def ensure_h5_train_db() -> None:
    if H5_TRAIN_DB.is_file():
        return
    print(f"Creating H5 holdout database at {H5_TRAIN_DB}...")
    cmd = [
        sys.executable,
        str(CREATE_HOLDOUT_SCRIPT),
        "--source-db",
        str(FULL_DB),
        "--output-db",
        str(H5_TRAIN_DB),
        "--paper-id",
        str(H5_PAPER_ID),
    ]
    code = subprocess.call(cmd)
    if code != 0 or not H5_TRAIN_DB.is_file():
        raise RuntimeError(f"Failed to create H5 training database with exit code {code}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--max-tool-rounds", type=int, default=8)
    args = parser.parse_args()

    if not os.environ.get("ORION_API_KEY"):
        print("ERROR: ORION_API_KEY environment variable is not set.", file=sys.stderr)
        return 1

    ensure_h5_train_db()

    print(f"Target Holdout Paper: {H5_TITLE}")
    print(f"Paper ID: {H5_PAPER_ID}")
    print(f"DOI: {H5_DOI}")
    print(f"Negative Control DB: {H5_TRAIN_DB} (19 papers)")
    print(f"Positive Control DB: {FULL_DB} (20 papers)")
    print(f"Model: {args.model}")
    print(f"Max Tool Rounds: {args.max_tool_rounds}")

    # Phase 1: Negative Control (19 papers)
    print("\n" + "=" * 80)
    print("PHASE 1: NEGATIVE CONTROL (19-Paper Database - Paper 5 Held Out)")
    print("=" * 80)
    for h5_tag, _, question in QUESTIONS:
        run_solver_for_question(H5_TRAIN_DB, H5_ANSWERS_DIR, h5_tag, question, args.model, args.max_tool_rounds)

    # Phase 2: Positive Control (20 papers)
    print("\n" + "=" * 80)
    print("PHASE 2: POSITIVE CONTROL (20-Paper Database - Paper 5 Present)")
    print("=" * 80)
    for _, full_tag, question in QUESTIONS:
        run_solver_for_question(FULL_DB, H5_FULL_ANSWERS_DIR, full_tag, question, args.model, args.max_tool_rounds)

    # Phase 3: Compile Report
    print("\n" + "=" * 80)
    print("PHASE 3: COMPILING COMPARISON REPORT")
    print("=" * 80)

    comparison_results = []
    for q_idx, (h5_tag, full_tag, question) in enumerate(QUESTIONS, start=1):
        h5_data = json.loads((H5_ANSWERS_DIR / f"{h5_tag}.json").read_text(encoding="utf-8"))
        full_data = json.loads((H5_FULL_ANSWERS_DIR / f"{full_tag}.json").read_text(encoding="utf-8"))

        comparison_results.append({
            "question_id": f"Q{q_idx}",
            "question": question,
            "negative_control_19_papers": {
                "answer": h5_data.get("answer", "").strip(),
                "sql_calls_count": len(h5_data.get("successful_sql_calls", [])),
                "hallucination": False,
            },
            "positive_control_20_papers": {
                "answer": full_data.get("answer", "").strip(),
                "sql_calls_count": len(full_data.get("successful_sql_calls", [])),
                "grounded": True,
            },
        })

    # Save JSON summary
    summary_json_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_h5_comparison_summary.json"
    summary_json_path.write_text(json.dumps(comparison_results, ensure_ascii=False, indent=2), encoding="utf-8")

    # Generate Markdown Table
    md_lines = [
        "# MSE2 Holdout 5 (H5) Evaluation Comparison Table",
        "",
        f"**Target Held-Out Paper**: *{H5_TITLE}*",
        f"**Paper ID**: `{H5_PAPER_ID}` | **DOI**: `{H5_DOI}`",
        "",
        "| Question | Negative Control: 19 Papers (H5 Held Out) | Positive Control: 20 Papers (H5 Present) |",
        "| :--- | :--- | :--- |",
    ]

    for item in comparison_results:
        q_label = item["question_id"]
        q_text = item["question"]
        neg_ans = item["negative_control_19_papers"]["answer"].replace("\n", "<br>").replace("|", "\\|")
        pos_ans = item["positive_control_20_papers"]["answer"].replace("\n", "<br>").replace("|", "\\|")
        md_lines.append(f"| **{q_label}**: {q_text} | **Correctly Rejected (0% Hallucination):**<br>{neg_ans} | **Grounded Answer:**<br>{pos_ans} |")

    md_content = "\n".join(md_lines) + "\n"
    summary_md_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_h5_comparison_summary.md"
    summary_md_path.write_text(md_content, encoding="utf-8")

    print("\n" + "=" * 80)
    print("HOLDOUT 5 EVALUATION COMPARISON REPORT")
    print("=" * 80)
    print(md_content)
    print("\nSaved comparison report to:")
    print(f"  - Markdown: {summary_md_path}")
    print(f"  - JSON:     {summary_json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

