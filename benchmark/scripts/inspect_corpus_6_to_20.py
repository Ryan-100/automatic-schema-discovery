import sqlite3
import json

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

for pid in range(6, 21):
    title = cur.execute("SELECT title, doi FROM Paper WHERE paper_id = ?", (pid,)).fetchone()
    evidences = cur.execute("SELECT evidence_id, source_location, statement_summary FROM Evidence WHERE paper_id = ?", (pid,)).fetchall()
    catalysts = cur.execute("SELECT catalyst_id, catalyst_label, composition_text, support_text FROM Catalyst WHERE paper_id = ?", (pid,)).fetchall()
    measurements = cur.execute("SELECT measurement_id, metric_type, target_property_text, value_real, unit FROM Measurement WHERE evidence_id IN (SELECT evidence_id FROM Evidence WHERE paper_id = ?)", (pid,)).fetchall()
    
    print(f"\n==================================================")
    print(f"PAPER {pid}: {title[0]} (DOI: {title[1]})")
    print(f"Catalysts ({len(catalysts)}): {catalysts[:3]}")
    print(f"Measurements ({len(measurements)}): {measurements[:4]}")
    print(f"Evidences ({len(evidences)}):")
    for e in evidences[:4]:
        print(f"  [{e[1]}] {e[2][:120]}...")

