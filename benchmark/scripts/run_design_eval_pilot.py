"""
run_design_eval_pilot.py

End-to-End Orchestrator for the Question-Guided Catalysis Evaluation Workflow.
Executes the full 3-stage loop depicted in the research architecture diagram:

  [20 Papers] ───────────────────┐
       │                         │
       ▼                         ▼
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│  1. SCHEMA   │  ────>  │    2. DB     │  ────>  │  3. SOLVER   │  ────>  [Answer Evaluation]
│  DISCOVERY   │         │  POPULATION  │         │     (QA)     │
└──────────────┘         └──────────────┘         └──────────────┘
       ▲                                                 ▲
       │                                                 │
       └─────────────── [Design Question] ───────────────┘

Modes:
  1. Pilot Mode (1 question, ~13.5 min):
       python benchmark/scripts/run_design_eval_pilot.py --question-id P02_Q1

  2. Paper Mode (all 3 questions for 1 paper, ~40 min):
       python benchmark/scripts/run_design_eval_pilot.py --paper-id 2

  3. Full Benchmark Mode (all 60 questions, ~13.5 hours, auto-resumes):
       python benchmark/scripts/run_design_eval_pilot.py --all
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str((ROOT / "benchmark" / "scripts").resolve()))

import schema_discovery_parallel
import populate_mse2_parallel
import solver_mse2
import eval_schema_stability
import eval_answer_accuracy


def load_all_design_questions() -> List[Dict[str, Any]]:
    """Retrieve all design questions from mse2_design_questions.json."""
    dq_file = ROOT / "benchmark" / "data" / "mse2_design_questions.json"
    if not dq_file.exists():
        raise FileNotFoundError(f"Design questions file not found: {dq_file}")
    data = json.loads(dq_file.read_text(encoding="utf-8"))
    return data.get("design_questions", [])


def run_pipeline_for_question(q_spec: Dict[str, Any], args: Any) -> Dict[str, Any]:
    """Execute the full 4-stage pipeline for a single design question."""
    qid = q_spec["question_id"].upper()
    out_dir = ROOT / "benchmark" / "results" / "design_eval" / qid
    out_dir.mkdir(parents=True, exist_ok=True)

    schema_out = out_dir / f"schema_{qid}.json"
    db_out = out_dir / f"mse2_{qid}.db"
    answer_out = out_dir / f"answer_{qid}.json"
    eval_out = out_dir / f"eval_summary_{qid}.json"
    pdf_dir = ROOT / "benchmark" / "mse2_catalysis" / "pdfs"

    # Check resume
    is_rerun_solver = getattr(args, "rerun_solver", False)
    is_rerun_population = getattr(args, "rerun_population", False)
    if eval_out.exists() and not (args.force or is_rerun_solver or is_rerun_population):
        print(f"[*] Skipping {qid} (already completed at {eval_out.name}). Use --force to rerun.")
        return json.loads(eval_out.read_text(encoding="utf-8"))

    print("\n" + "=" * 80)
    print(f"🔬 RUNNING PIPELINE: [{qid}] (Paper {q_spec['paper_id']:02d})")
    print(f"   Reaction:         {q_spec['target_reaction']}")
    print(f"   Catalytic System: {q_spec['catalytic_system']}")
    print(f"   Design Axis:      {q_spec['design_axis']}")
    print(f"   Question:         {q_spec['design_question']}")
    print(f"   Output Directory: {out_dir}")
    print("=" * 80)

    overall_t0 = time.time()
    telemetry = {
        "question_id": qid,
        "paper_id": q_spec["paper_id"],
        "design_axis": q_spec["design_axis"],
        "design_question": q_spec["design_question"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "timings_sec": {},
    }

    # ==========================================
    # STAGE 1: Parallel Schema Discovery
    # ==========================================
    print(f"\n{'-'*25} STAGE 1: SCHEMA DISCOVERY {'-'*25}")
    t1_start = time.time()
    schema_res = schema_discovery_parallel.run_parallel_discovery(
        dataset=args.dataset,
        question=q_spec["design_question"],
        model=args.model,
        batch_size=args.batch_size,
        concurrency=args.concurrency,
        resume=True if (is_rerun_solver or is_rerun_population) else not args.force,
        output_path=schema_out,
        pdf_dir=pdf_dir,
        discovery_mode=getattr(args, "discovery_mode", "digest"),
    )
    t1_dur = round(time.time() - t1_start, 2)
    telemetry["timings_sec"]["stage1_discovery"] = t1_dur
    tables_count = len(schema_res.get("schema", {}).get("tables", {}))
    print(f"✅ Stage 1 Complete in {t1_dur}s ({t1_dur/60:.2f} min). Discovered {tables_count} relational tables.")

    # ==========================================
    # STAGE 2: Parallel Database Population
    # ==========================================
    print(f"\n{'-'*25} STAGE 2: DB POPULATION {'-'*25}")
    t2_start = time.time()
    pop_work_dir = out_dir / "population_parts"
    if db_out.exists() and is_rerun_solver:
        print(f"[*] Reusing already populated SQLite DB: {db_out.name}")
        t2_dur = 0.0
    elif db_out.exists() and not args.force and not is_rerun_population:
        print(f"[*] Reusing already populated SQLite DB: {db_out.name}")
        t2_dur = 0.0
    else:
        if db_out.exists() and (is_rerun_population or args.force):
            try:
                db_out.unlink()
            except Exception:
                pass
        pop_res = populate_mse2_parallel.run_parallel_population(
            schema_path=schema_out,
            db_path=db_out,
            pdf_dir=pdf_dir,
            work_dir=pop_work_dir,
            model=args.model,
            concurrency=args.concurrency,
            force=args.force,
        )
        t2_dur = round(time.time() - t2_start, 2)
    telemetry["timings_sec"]["stage2_population"] = t2_dur
    print(f"✅ Stage 2 Complete in {t2_dur}s ({t2_dur/60:.2f} min). SQLite DB: {db_out.name}.")

    # ==========================================
    # STAGE 3: Autonomous SQL Solving (QA)
    # ==========================================
    print(f"\n{'-'*25} STAGE 3: AUTONOMOUS SQL SOLVER {'-'*25}")
    t3_start = time.time()
    solver_db = solver_mse2.ReadOnlyDatabase(db_out)
    api_key = os.environ.get("ORION_API_KEY", "")
    answer, usage_by_turn = solver_mse2.run_agent(
        task=q_spec["design_question"],
        db=solver_db,
        model=args.model,
        api_key=api_key,
        max_tool_rounds=8,
        max_output_tokens=getattr(solver_mse2, "MAX_OUTPUT_TOKENS", 4096),
    )
    t3_dur = round(time.time() - t3_start, 2)
    telemetry["timings_sec"]["stage3_solver"] = t3_dur

    sql_rounds = len([t for t in solver_db.tool_log if t.get("tool") == "run_sql"])
    answer_payload = {
        "question_id": qid,
        "design_question": q_spec["design_question"],
        "answer": answer,
        "tool_rounds": sql_rounds,
        "tool_log": solver_db.tool_log,
        "usage": usage_by_turn,
        "runtime_seconds": t3_dur,
    }
    answer_out.write_text(json.dumps(answer_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ Stage 3 Complete in {t3_dur}s. SQL Rounds: {sql_rounds}.")

    # ==========================================
    # STAGE 4: Scientific Accuracy & Stability Evaluation
    # ==========================================
    print(f"\n{'-'*25} STAGE 4: AUTOMATED SCIENTIFIC EVALUATION {'-'*25}")
    target_pdf = None
    title_clean = re.sub(r"[^a-zA-Z0-9]+", " ", q_spec.get("source_paper_title", "")).strip().lower()
    for p in pdf_dir.glob("*.pdf"):
        stem_clean = re.sub(r"[^a-zA-Z0-9]+", " ", p.stem).strip().lower()
        if f"{q_spec['paper_id']:02d}" in p.stem or (title_clean and title_clean[:25] in stem_clean) or (stem_clean and stem_clean[:25] in title_clean):
            target_pdf = p
            break
    
    pdf_text = eval_answer_accuracy.extract_pdf_clean_text(target_pdf) if target_pdf else ""
    entities = eval_answer_accuracy.text_mine_entities(answer)
    verif = eval_answer_accuracy.verify_entities_against_source(entities, pdf_text)
    
    generic_schema_path = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_batched_run1.json"
    stability_cmp = {}
    if generic_schema_path.exists():
        stability_cmp = eval_schema_stability.compare_two_schemas(generic_schema_path, schema_out)

    total_dur = round(time.time() - overall_t0, 2)
    telemetry["timings_sec"]["total_pipeline"] = total_dur
    telemetry["accuracy_eval"] = {
        "entities_extracted": entities,
        "verification_against_pdf": verif,
    }
    telemetry["stability_eval"] = {
        "vs_generic_baseline_score": stability_cmp.get("composite_stability_score"),
        "table_jaccard": stability_cmp.get("table_metrics", {}).get("normalized_jaccard"),
        "column_f1": stability_cmp.get("column_metrics", {}).get("column_f1"),
        "domain_coverage": stability_cmp.get("domain_coverage_b", {}).get("coverage_score"),
    }

    eval_out.write_text(json.dumps(telemetry, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "=" * 80)
    print(f"🏁 [{qid}] COMPLETE — Total Time: {total_dur/60:.2f} min | Verified Entities: {verif['verification_rate']*100:.1f}%")
    print("=" * 80)
    return telemetry


def main():
    parser = argparse.ArgumentParser(description="End-to-End Orchestrator for Question-Guided Catalysis Evaluation.")
    parser.add_argument("--question-id", type=str, default=None, help="Single question ID (e.g. P02_Q1)")
    parser.add_argument("--paper-id", type=int, default=None, help="Run all 3 questions for a specific paper (1-20)")
    parser.add_argument("--all", action="store_true", help="Run all 60 design questions sequentially (with auto-resume)")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of questions to process")
    parser.add_argument("--concurrency", type=int, default=3, help="Max parallel requests to Orion (limit 3 per key)")
    parser.add_argument("--batch-size", type=int, default=5, help="Number of papers per discovery batch")
    parser.add_argument("--discovery-mode", choices=("digest", "batch"), default="digest", help="Schema discovery mode: 'digest' (fast single-pass ~1.5m) or 'batch' (multi-batch ~50m)")
    parser.add_argument("--model", type=str, default="Qwen 3.8-27B", help="Model name on Orion cluster")
    parser.add_argument("--dataset", type=str, default="mse2", help="Dataset name (mse2)")
    parser.add_argument("--force", action="store_true", help="Force rerun even if output already exists")
    parser.add_argument("--rerun-population", action="store_true", help="Re-run Stage 2 (Population) and Stage 3 (Solver) while reusing discovered schema")
    parser.add_argument("--rerun-solver", action="store_true", help="Re-run only Stage 3 (SQL solver) using existing schema and database")
    parser.add_argument("--dry-run", action="store_true", help="Validate setup without calling Orion API")
    args = parser.parse_args()

    all_questions = load_all_design_questions()

    # Determine targets
    if args.question_id:
        target_questions = [q for q in all_questions if q["question_id"].upper() == args.question_id.upper()]
        if not target_questions:
            print(f"Error: Question ID '{args.question_id}' not found.", file=sys.stderr)
            sys.exit(1)
    elif args.paper_id:
        target_questions = [q for q in all_questions if q["paper_id"] == args.paper_id]
        if not target_questions:
            print(f"Error: Paper ID '{args.paper_id}' not found (must be 1-20).", file=sys.stderr)
            sys.exit(1)
    elif args.all:
        target_questions = all_questions
    else:
        # Default: P02_Q1 pilot
        target_questions = [q for q in all_questions if q["question_id"].upper() == "P02_Q1"]

    if args.limit:
        target_questions = target_questions[:args.limit]

    print("=" * 80)
    print("🚀 QUESTION-GUIDED CATALYSIS BENCHMARK SUITE")
    print(f"   Target Questions: {len(target_questions)} question(s)")
    print(f"   Concurrency:      {args.concurrency} workers per call")
    print(f"   Model:            {args.model}")
    print(f"   Estimated Time:   ~{len(target_questions) * 13.5 / 60:.1f} hours ({len(target_questions) * 13.5:.1f} min)")
    print("=" * 80)

    if args.dry_run:
        print(f"\n[DRY RUN] Identified {len(target_questions)} questions to run:")
        for q in target_questions:
            print(f"  • [{q['question_id']}] Paper {q['paper_id']:02d}: {q['design_question'][:80]}...")
        print("\nConfiguration valid. Exiting without making API calls.")
        sys.exit(0)

    api_key = os.environ.get("ORION_API_KEY", "")
    if not api_key:
        print("\n❌ ERROR: ORION_API_KEY environment variable is not set.", file=sys.stderr)
        print("Set it in PowerShell before running:", file=sys.stderr)
        print("  $env:ORION_API_KEY = \"your_api_key_here\"", file=sys.stderr)
        sys.exit(1)

    suite_t0 = time.time()
    results = []
    for idx, q_spec in enumerate(target_questions, 1):
        print(f"\n>>> PROGRESS: [{idx}/{len(target_questions)}] Starting {q_spec['question_id']}...")
        try:
            res = run_pipeline_for_question(q_spec, args)
            results.append(res)
        except Exception as e:
            print(f"\n❌ [ERROR] Question {q_spec['question_id']} failed with error: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
            print(f"[*] Moving to next question...", file=sys.stderr)
            continue

    suite_dur = round(time.time() - suite_t0, 2)
    print("\n" + "=" * 80)
    print(f"🏆 ALL {len(target_questions)} QUESTIONS COMPLETED IN {suite_dur/60:.2f} MINUTES ({suite_dur/3600:.2f} HOURS)")
    print("=" * 80)


if __name__ == "__main__":
    main()
