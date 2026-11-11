import sqlite3
import fitz

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

# Paper 3 in DB
paper = cur.execute("SELECT paper_id, title, doi FROM Paper WHERE paper_id = 3").fetchone()
print("Paper 3 in DB:", paper)

evidences = cur.execute("SELECT evidence_id, source_location, statement_summary FROM Evidence WHERE paper_id = 3").fetchall()
print(f"\nEvidences for Paper 3 ({len(evidences)}):")
for e in evidences:
    print(f"  {e[0]}: [{e[1]}] {e[2]}")

catalysts = cur.execute("SELECT catalyst_id, catalyst_label, composition_text, support_text, description FROM Catalyst WHERE paper_id = 3").fetchall()
print(f"\nCatalysts ({len(catalysts)}):")
for c in catalysts:
    print(f"  {c}")

measurements = cur.execute("SELECT measurement_id, target_property_text, metric_type, value_real, unit, temperature_K, test_conditions_text FROM Measurement WHERE paper_id = 3").fetchall()
print(f"\nMeasurements ({len(measurements)}):")
for m in measurements:
    print(f"  {m}")

