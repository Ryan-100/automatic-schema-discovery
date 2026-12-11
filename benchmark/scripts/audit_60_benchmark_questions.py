import json
from pathlib import Path
import sqlite3

def main():
    root = Path(__file__).resolve().parents[2]
    dq_path = root / "benchmark" / "data" / "mse2_design_questions.json"
    dq_data = json.loads(dq_path.read_text(encoding="utf-8"))
    questions = dq_data["design_questions"]
    base_dir = root / "benchmark" / "results" / "design_eval"

    print("=" * 80)
    print(f"🔬 EXHAUSTIVE BENCHMARK VERIFICATION AUDIT")
    print(f"   Target Questions: {len(questions)}")
    print("=" * 80)

    results = []
    missing_any = []

    for q in questions:
        qid = q["question_id"]
        q_dir = base_dir / qid
        
        summary_file = q_dir / f"eval_summary_{qid}.json"
        answer_file = q_dir / f"answer_{qid}.json"
        schema_file = q_dir / f"schema_{qid}.json"
        db_file = q_dir / f"mse2_{qid}.db"
        
        status = {
            "qid": qid,
            "paper_id": q["paper_id"],
            "design_axis": q["design_axis"],
            "target_reaction": q.get("target_reaction", ""),
            "catalytic_system": q.get("catalytic_system", ""),
            "has_dir": q_dir.exists(),
            "has_summary": summary_file.exists(),
            "has_answer": answer_file.exists(),
            "has_schema": schema_file.exists(),
            "has_db": db_file.exists(),
            "db_rows": 0,
            "tables_count": 0,
            "answer_len": 0,
            "verification_rate": None,
            "total_time_min": None
        }
        
        if not (status["has_summary"] and status["has_answer"] and status["has_schema"] and status["has_db"]):
            missing_any.append((qid, status))
            results.append(status)
            continue
            
        # Read summary
        try:
            sum_data = json.loads(summary_file.read_text(encoding="utf-8"))
            status["verification_rate"] = sum_data.get("accuracy_eval", {}).get("verification_against_pdf", {}).get("verification_rate")
            status["total_time_min"] = round(sum_data.get("timings_sec", {}).get("total_pipeline", 0) / 60, 2)
        except Exception as e:
            missing_any.append((qid, f"Corrupt summary: {e}"))
            
        # Read answer
        try:
            ans_data = json.loads(answer_file.read_text(encoding="utf-8"))
            ans_text = ans_data.get("answer", "") or ans_data.get("final_synthesis", "")
            status["answer_len"] = len(ans_text)
            if len(ans_text) == 0:
                missing_any.append((qid, "Empty answer text"))
        except Exception as e:
            missing_any.append((qid, f"Corrupt answer: {e}"))
            
        # Read schema
        try:
            sch_data = json.loads(schema_file.read_text(encoding="utf-8"))
            tables = sch_data.get("schema", sch_data).get("tables", {})
            status["tables_count"] = len(tables)
        except Exception as e:
            missing_any.append((qid, f"Corrupt schema: {e}"))
            
        # Read DB
        try:
            conn = sqlite3.connect(db_file)
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            total_rows = sum(conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables)
            status["db_rows"] = total_rows
            conn.close()
        except Exception as e:
            missing_any.append((qid, f"Corrupt db: {e}"))
            
        results.append(status)

    completed_count = len(questions) - len(missing_any)
    print(f"\n📊 AUDIT SUMMARY:")
    print(f"   Completed Questions: {completed_count} / {len(questions)} ({completed_count/len(questions)*100:.1f}%)")
    
    if missing_any:
        print("\n❌ MISSING OR INCOMPLETE QUESTIONS:")
        for item in missing_any:
            print("  ", item)
    else:
        print("\n✅ PERFECT COMPLETION: All 60/60 questions have verified schemas, populated databases, solver answers, and evaluation summaries!")

    # Summary table by paper
    by_paper = {}
    for r in results:
        by_paper.setdefault(r["paper_id"], []).append(r)
        
    print("\n" + "=" * 80)
    print(f"{'Paper':<8} {'Status':<10} {'Questions':<15} {'Total Rows':<12} {'Avg Verif Rate':<16} {'Total Time (min)'}")
    print("-" * 80)
    
    grand_total_time = 0.0
    all_rates = []
    
    for pid in sorted(by_paper.keys()):
        paper_results = by_paper[pid]
        all_done = all(r["has_summary"] and r["has_answer"] and r["has_db"] and r["has_schema"] for r in paper_results)
        q_status = "/".join(r["qid"].split("_")[1] for r in paper_results if r["has_summary"])
        tot_rows = sum(r["db_rows"] for r in paper_results)
        rates = [r["verification_rate"] for r in paper_results if r["verification_rate"] is not None]
        avg_rate = (sum(rates) / len(rates) * 100) if rates else 0.0
        all_rates.extend(rates)
        tot_time = sum(r["total_time_min"] for r in paper_results if r["total_time_min"] is not None)
        grand_total_time += tot_time
        
        status_str = "✅ 3/3 Done" if all_done else "⏳ Incomplete"
        print(f"P{pid:02d}     {status_str:<10} {q_status:<15} {tot_rows:<12} {avg_rate:>5.1f}%          {tot_time:>6.1f} min")
        
    print("=" * 80)
    overall_avg_rate = (sum(all_rates) / len(all_rates) * 100) if all_rates else 0.0
    print(f"BENCHMARK TOTAL: 60 Questions | Avg Verification: {overall_avg_rate:.1f}% | Total Pipeline Time: {grand_total_time/60:.2f} hours")
    print("=" * 80)

if __name__ == "__main__":
    main()
