import sqlite3
import json

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
conn.row_factory = sqlite3.Row
cur = conn.cursor()

corpus_summary = {}

for p_id in range(6, 21):
    paper = dict(cur.execute("SELECT * FROM Paper WHERE paper_id = ?", (p_id,)).fetchone())
    cats = [dict(r) for r in cur.execute("SELECT * FROM Catalyst WHERE paper_id = ?", (p_id,)).fetchall()]
    methods = [dict(r) for r in cur.execute("SELECT * FROM Method WHERE paper_id = ?", (p_id,)).fetchall()]
    rxns = [dict(r) for r in cur.execute("SELECT * FROM Reaction WHERE paper_id = ?", (p_id,)).fetchall()]
    exps = [dict(r) for r in cur.execute("SELECT * FROM Experiment WHERE paper_id = ?", (p_id,)).fetchall()]
    meas = [dict(r) for r in cur.execute("""
        SELECT m.* FROM Measurement m
        WHERE m.experiment_id IN (SELECT experiment_id FROM Experiment WHERE paper_id = ?)
           OR m.reaction_id IN (SELECT reaction_id FROM Reaction WHERE paper_id = ?)
           OR m.method_id IN (SELECT method_id FROM Method WHERE paper_id = ?)
    """, (p_id, p_id, p_id)).fetchall()]
    
    corpus_summary[p_id] = {
        "paper": paper,
        "catalysts": cats,
        "methods": methods,
        "reactions": rxns,
        "experiments": exps,
        "measurements": meas,
    }

with open("benchmark/results/corpus_6_to_20_summary.json", "w", encoding="utf-8") as f:
    json.dump(corpus_summary, f, indent=2, ensure_ascii=False)

print("Saved benchmark/results/corpus_6_to_20_summary.json successfully.")

