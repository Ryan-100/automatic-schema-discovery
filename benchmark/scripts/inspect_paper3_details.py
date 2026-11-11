import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

print("--- CATALYST ---")
for r in cur.execute("SELECT catalyst_id, catalyst_label, composition_text, support_text, catalyst_description FROM Catalyst WHERE paper_id = 3").fetchall():
    print(" ", r)

print("--- CATALYST PROPERTY ---")
for r in cur.execute("SELECT property_name, property_value_num, property_unit_text, notes FROM CatalystProperty WHERE catalyst_id IN (SELECT catalyst_id FROM Catalyst WHERE paper_id = 3)").fetchall():
    print(" ", r)

print("--- CATALYST PREPARATION ---")
for r in cur.execute("SELECT preparation_step_name, precursor_text, temperature_K, duration_h, atmosphere_text FROM CatalystPreparation WHERE catalyst_id IN (SELECT catalyst_id FROM Catalyst WHERE paper_id = 3)").fetchall():
    print(" ", r)

print("--- REACTION PATHWAY & STEPS ---")
for r in cur.execute("SELECT step_id, step_label, step_type, description FROM ReactionStep WHERE pathway_id IN (SELECT pathway_id FROM ReactionPathway WHERE reaction_id IN (SELECT reaction_id FROM Reaction WHERE paper_id = 3))").fetchall():
    print(" ", r)

print("--- MEASUREMENTS ---")
for r in cur.execute("SELECT measurement_id, metric_type, target_property_text, value_real, unit, temperature_K, notes FROM Measurement WHERE evidence_id IN (SELECT evidence_id FROM Evidence WHERE paper_id = 3)").fetchall():
    print(" ", r)

