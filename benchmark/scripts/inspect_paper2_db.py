import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

paper = cur.execute("SELECT paper_id, title, doi FROM Paper WHERE doi = '10.1016/j.catcom.2018.11.013'").fetchone()
print("Paper:", paper)
p_id = paper[0]

evidences = cur.execute("SELECT evidence_id, source_location, statement_summary FROM Evidence WHERE paper_id = ?", (p_id,)).fetchall()
print(f"\nEvidences ({len(evidences)}):")
for e in evidences:
    print(f"  {e[0]}: [{e[1]}] {e[2]}")

catalysts = cur.execute("SELECT catalyst_id, catalyst_label, catalyst_name, description FROM Catalyst WHERE paper_id = ?", (p_id,)).fetchall()
print(f"\nCatalysts ({len(catalysts)}):")
for c in catalysts:
    print(f"  {c[0]}: {c[1]} - {c[2]} ({c[3]})")

measurements = cur.execute("SELECT measurement_id, target_property_text, value_num, unit, test_conditions_text FROM Measurement WHERE paper_id = ?", (p_id,)).fetchall()
print(f"\nMeasurements ({len(measurements)}):")
for m in measurements:
    print(f"  {m[0]}: {m[1]} = {m[2]} {m[3]} | {m[4]}")

