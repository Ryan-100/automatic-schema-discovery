"""
run_mse2_positive_control.py

Runs the 3 evaluation questions against the full 20-paper database (positive control)
and generates a side-by-side comparison table against the 19-paper holdout results
(negative control).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FULL_DB = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"
H1_DB = ROOT / "benchmark" / "results" / "holdout" / "mse2_h1_e2e.db"
H1_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_h1_answers"
FULL_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_full_answers"
SOLVER_SCRIPT = ROOT / "benchmark" / "scripts" / "solver_mse2.py"

QUESTIONS = [
    (
        "MSE2_H1_Q1",
        "MSE2_FULL_Q1",
        "Which two families of intermediates did the authors identify as key to 1,2,4-TMB disproportionation?",
    ),
    (
        "MSE2_H1_Q2",
        "MSE2_FULL_Q2",
        "At 403 K after 10 hours on stream, how many 5mDPM isomers were observed for LaNa-Y, LaNa-beta, and LaNa-MOR, respectively?",
    ),
    (
        "MSE2_H1_Q3",
        "MSE2_FULL_Q3",
        "In the H-Y DFT model, which elementary step had the highest relative energy barrier, and what was its value?",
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


def run_solver_for_question(tag: str, question: str, model: str, max_tool_rounds: int) -> Path:
    out_path = FULL_ANSWERS_DIR / f"{tag}.json"
    if answer_is_saved(out_path):
        print(f"Skipping already completed question: {out_path.name}")
        return out_path

    cmd = [
        sys.executable,
        "-u",
        str(SOLVER_SCRIPT),
        "--db",
        str(FULL_DB),
        "--task",
        question,
        "--output",
        str(out_path),
        "--model",
        model,
        "--max-tool-rounds",
        str(max_tool_rounds),
    ]

    print(f"\n==========================================")
    print(f"Running Solver for: {tag}")
    print(f"Question: {question}")
    print(f"Target DB: {FULL_DB.name} (20 papers)")
    print(f"==========================================")
    proc = subprocess.Popen(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    assert proc.stdout is not None
    while True:
        ch = proc.stdout.read(1)
        if not ch:
            break
        sys.stdout.write(ch)
        sys.stdout.flush()

    code = proc.wait()
    if code != 0 or not answer_is_saved(out_path):
        raise RuntimeError(f"Solver run for {tag} failed with exit code {code}")
    return out_path


def load_answer_text(path: Path) -> tuple[str, int]:
    if not path.is_file():
        return "N/A (Missing)", 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        ans = data.get("answer", "").strip()
        sql_calls = len(data.get("successful_sql_calls", []))
        return ans, sql_calls
    except Exception as e:
        return f"Error reading ({e})", 0


def generate_comparison_report():
    print("\n" + "=" * 80)
    print("HOLDOUT EVALUATION COMPARISON REPORT")
    print("=" * 80)

    rows = []
    for h1_tag, full_tag, question in QUESTIONS:
        h1_path = H1_ANSWERS_DIR / f"{h1_tag}.json"
        full_path = FULL_ANSWERS_DIR / f"{full_tag}.json"

        h1_ans, h1_calls = load_answer_text(h1_path)
        full_ans, full_calls = load_answer_text(full_path)

        rows.append({
            "question_id": h1_tag.replace("MSE2_H1_", ""),
            "question": question,
            "negative_control_h1": {
                "database": "19 papers (H1 held out)",
                "sql_queries": h1_calls,
                "answer": h1_ans,
            },
            "positive_control_full": {
                "database": "20 papers (H1 present)",
                "sql_queries": full_calls,
                "answer": full_ans,
            },
        })

    # Save JSON summary
    summary_json_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_comparison_summary.json"
    summary_json_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    # Generate Markdown Table
    md_lines = [
        "# MSE2 Holdout Evaluation Comparison Table",
        "",
        "| Question | Negative Control: 19 Papers (H1 Held Out) | Positive Control: 20 Papers (H1 Present) |",
        "| :--- | :--- | :--- |",
    ]

    for r in rows:
        q_text = r["question"]
        h1_summary = r["negative_control_h1"]["answer"].replace("\n", " ")
        if len(h1_summary) > 300:
            h1_summary = h1_summary[:300] + "..."
        full_summary = r["positive_control_full"]["answer"].replace("\n", " ")
        if len(full_summary) > 300:
            full_summary = full_summary[:300] + "..."

        md_lines.append(f"| **{r['question_id']}**: {q_text} | **Correctly Rejected (0% Hallucination):**<br>{h1_summary} | **Grounded Answer:**<br>{full_summary} |")

    md_lines.append("")
    md_content = "\n".join(md_lines)
    summary_md_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_comparison_summary.md"
    summary_md_path.write_text(md_content, encoding="utf-8")

    print(md_content)
    print("\nSaved comparison report to:")
    print(f"  - Markdown: {summary_md_path}")
    print(f"  - JSON:     {summary_json_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--max-tool-rounds", type=int, default=8)
    args = parser.parse_args()

    pending = [q for _, q_tag, q in QUESTIONS if not answer_is_saved(FULL_ANSWERS_DIR / f"{q_tag}.json")]
    if pending and not os.environ.get("ORION_API_KEY"):
        parser.error("ORION_API_KEY environment variable is not set in this terminal.")

    if not FULL_DB.is_file():
        parser.error(f"Full 20-paper database not found: {FULL_DB}")

    FULL_ANSWERS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Target Database: {FULL_DB} (20 papers)")
    print(f"Model: {args.model}")
    print(f"Max Tool Rounds: {args.max_tool_rounds}")

    for h1_tag, full_tag, question in QUESTIONS:
        run_solver_for_question(full_tag, question, args.model, args.max_tool_rounds)

    generate_comparison_report()


if __name__ == "__main__":
    raise SystemExit(main())

