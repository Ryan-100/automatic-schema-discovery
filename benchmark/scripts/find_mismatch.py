"""
find_mismatch.py
Find which paper had the unresolved local reference Experiment.computational_model_id='cm1'
"""
import json
from pathlib import Path

parts_dir = Path("benchmark/results/design_eval/P02_Q1/population_parts")
for p in sorted(parts_dir.glob("*_relational.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    tables = d.get("tables", {})
    models = {r.get("local_id") for r in tables.get("ComputationalModel", [])}
    exps = tables.get("Experiment", [])
    for exp in exps:
        cm = exp.get("computational_model_id")
        if cm and cm not in models:
            print(f"MISMATCH in {p.name}:")
            print(f"  Experiment {exp.get('local_id')} references computational_model_id={cm!r}")
            print(f"  Available ComputationalModel local_ids: {models}")

