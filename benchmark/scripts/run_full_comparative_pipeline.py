"""
run_full_comparative_pipeline.py

End-to-End Orchestrator for:
  Step 1: Direct-Paper Ground Truth Generation (Flat-LLM Baseline)
  Step 2: Double-Blind LLM-as-a-Judge Comparative Evaluation
  Step 3: Executive Scorecard & Markdown Report Generation

Can run across all 60 questions or a targeted subset.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description="Run Full Comparative Evaluation Pipeline.")
    parser.add_argument("--question-id", type=str, default=None, help="Specific question ID (e.g. P01_Q1)")
    parser.add_argument("--paper-id", type=int, default=None, help="Paper ID (1 to 20)")
    parser.add_argument("--all", action="store_true", help="Process all 60 design questions")
    parser.add_argument("--concurrency", type=int, default=3, help="Concurrency per step (default: 3)")
    parser.add_argument("--api-key", type=str, default=None, help="Orion API Key")
    parser.add_argument("--force", action="store_true", help="Force regenerate existing results")

    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("ORION_API_KEY", "").strip()
    if not api_key:
        print("❌ Error: ORION_API_KEY is not set.")
        print("   Set it in PowerShell via: $env:ORION_API_KEY = 'your_key'")
        sys.exit(1)

    scripts_dir = ROOT / "benchmark" / "scripts"
    gt_script = scripts_dir / "generate_direct_ground_truth.py"
    judge_script = scripts_dir / "eval_comparative_judge.py"

    target_args = []
    if args.question_id:
        target_args = ["--question-id", args.question_id]
    elif args.paper_id is not None:
        target_args = ["--paper-id", str(args.paper_id)]
    elif args.all:
        target_args = ["--all"]
    else:
        print("Please specify --question-id <ID>, --paper-id <N>, or --all")
        sys.exit(0)

    common_flags = ["--concurrency", str(args.concurrency)]
    if args.force:
        common_flags.append("--force")
    if args.api_key:
        common_flags.extend(["--api-key", args.api_key])

    print("=" * 80)
    print("🚀 LAUNCHING FULL COMPARATIVE EVALUATION PIPELINE")
    print("   Step 1: Direct-Paper Ground Truth Baseline (Flat-LLM QA)")
    print("   Step 2: Double-Blind LLM-as-a-Judge Comparative Evaluation")
    print("   Target: " + " ".join(target_args))
    print("=" * 80)

    t_start = time.time()

    # Step 1
    print("\n" + "#" * 80)
    print("STEP 1: Generating Ground Truth Reference Answers (Model: Qwen 3.8-27B)...")
    print("#" * 80)
    cmd1 = [sys.executable, str(gt_script)] + target_args + common_flags + ["--model", "Qwen 3.8-27B"]
    res1 = subprocess.run(cmd1)
    if res1.returncode != 0:
        print(f"❌ Step 1 exited with code {res1.returncode}")
        sys.exit(res1.returncode)

    # Step 2
    print("\n" + "#" * 80)
    print("STEP 2: Executing Double-Blind Scientific Judge Evaluation (Judge: Qwen 3.8-Flash-Next)...")
    print("#" * 80)
    cmd2 = [sys.executable, str(judge_script)] + target_args + common_flags + ["--model", "Qwen 3.8-Flash-Next"]
    res2 = subprocess.run(cmd2)
    if res2.returncode != 0:
        print(f"❌ Step 2 exited with code {res2.returncode}")
        sys.exit(res2.returncode)

    total_time = round((time.time() - t_start) / 60, 2)
    print("\n" + "=" * 80)
    print(f"🎉 PIPELINE COMPLETED SUCCESSFULLY IN {total_time} MINUTES!")
    print(f"   Review the aggregate markdown report at:")
    print(f"   file:///{ROOT / 'benchmark' / 'results' / 'design_eval' / 'comparative_benchmark_report.md'}")
    print("=" * 80)


if __name__ == "__main__":
    main()
