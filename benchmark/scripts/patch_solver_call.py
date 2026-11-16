"""
patch_solver_call.py
Fixes solver_mse2.run_agent call arguments and adds DB reuse in run_design_eval_pilot.py.
"""
from pathlib import Path

target_file = Path("benchmark/scripts/run_design_eval_pilot.py")
content = target_file.read_text(encoding="utf-8")

old_snippet = '''    # ==========================================
    # STAGE 2: Parallel Database Population
    # ==========================================
    print(f"\\n{'-'*25} STAGE 2: DB POPULATION {'-'*25}")
    t2_start = time.time()
    pop_work_dir = out_dir / "population_parts"
    pop_res = populate_mse2_parallel.run_parallel_population(
        schema_path=schema_out,
        db_path=db_out,
        pdf_dir=pdf_dir,
        work_dir=pop_work_dir,
        model=args.model,
        concurrency=args.concurrency,
    )
    t2_dur = round(time.time() - t2_start, 2)
    telemetry["timings_sec"]["stage2_population"] = t2_dur
    print(f"✅ Stage 2 Complete in {t2_dur}s ({t2_dur/60:.2f} min). Populated SQLite DB at {db_out.name}.")

    # ==========================================
    # STAGE 3: Autonomous SQL Solving (QA)
    # ==========================================
    print(f"\\n{'-'*25} STAGE 3: AUTONOMOUS SQL SOLVER {'-'*25}")
    t3_start = time.time()
    solver_db = solver_mse2.ReadOnlyDatabase(db_out)
    agent_res = solver_mse2.run_agent(
        db=solver_db,
        question=q_spec["design_question"],
        model=args.model,
        max_tool_rounds=8,
    )
    t3_dur = round(time.time() - t3_start, 2)
    telemetry["timings_sec"]["stage3_solver"] = t3_dur

    answer_payload = {
        "question_id": qid,
        "design_question": q_spec["design_question"],
        "answer": agent_res.get("answer", ""),
        "tool_rounds": agent_res.get("tool_rounds", 0),
        "tool_log": solver_db.tool_log,
        "runtime_seconds": t3_dur,
    }
    answer_out.write_text(json.dumps(answer_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ Stage 3 Complete in {t3_dur}s. SQL Rounds: {agent_res.get('tool_rounds')}.")

    # ==========================================
    # STAGE 4: Scientific Accuracy & Stability Evaluation
    # ==========================================
    print(f"\\n{'-'*25} STAGE 4: AUTOMATED SCIENTIFIC EVALUATION {'-'*25}")
    target_pdf = None
    for p in pdf_dir.glob("*.pdf"):
        if f"{q_spec['paper_id']:02d}" in p.stem or q_spec["source_paper_title"][:20].lower() in p.stem.lower():
            target_pdf = p
            break
    
    pdf_text = eval_answer_accuracy.extract_pdf_clean_text(target_pdf) if target_pdf else ""
    entities = eval_answer_accuracy.text_mine_entities(agent_res.get("answer", ""))
    verif = eval_answer_accuracy.verify_entities_against_source(entities, pdf_text)'''

new_snippet = '''    # ==========================================
    # STAGE 2: Parallel Database Population
    # ==========================================
    print(f"\\n{'-'*25} STAGE 2: DB POPULATION {'-'*25}")
    t2_start = time.time()
    pop_work_dir = out_dir / "population_parts"
    if db_out.exists() and not args.force:
        print(f"[*] Reusing already populated SQLite DB: {db_out.name}")
        t2_dur = 0.0
    else:
        pop_res = populate_mse2_parallel.run_parallel_population(
            schema_path=schema_out,
            db_path=db_out,
            pdf_dir=pdf_dir,
            work_dir=pop_work_dir,
            model=args.model,
            concurrency=args.concurrency,
        )
        t2_dur = round(time.time() - t2_start, 2)
    telemetry["timings_sec"]["stage2_population"] = t2_dur
    print(f"✅ Stage 2 Complete in {t2_dur}s ({t2_dur/60:.2f} min). SQLite DB: {db_out.name}.")

    # ==========================================
    # STAGE 3: Autonomous SQL Solving (QA)
    # ==========================================
    print(f"\\n{'-'*25} STAGE 3: AUTONOMOUS SQL SOLVER {'-'*25}")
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
    print(f"\\n{'-'*25} STAGE 4: AUTOMATED SCIENTIFIC EVALUATION {'-'*25}")
    target_pdf = None
    for p in pdf_dir.glob("*.pdf"):
        if f"{q_spec['paper_id']:02d}" in p.stem or q_spec["source_paper_title"][:20].lower() in p.stem.lower():
            target_pdf = p
            break
    
    pdf_text = eval_answer_accuracy.extract_pdf_clean_text(target_pdf) if target_pdf else ""
    entities = eval_answer_accuracy.text_mine_entities(answer)
    verif = eval_answer_accuracy.verify_entities_against_source(entities, pdf_text)'''

content_norm = content.replace("\r\n", "\n")
old_snippet_norm = old_snippet.replace("\r\n", "\n")
new_snippet_norm = new_snippet.replace("\r\n", "\n")

if old_snippet_norm in content_norm:
    content_norm = content_norm.replace(old_snippet_norm, new_snippet_norm)
    target_file.write_text(content_norm, encoding="utf-8")
    print("SUCCESS: Patched run_design_eval_pilot.py with corrected run_agent arguments and DB caching.")
else:
    print("ERROR: old_snippet not found in content.")

