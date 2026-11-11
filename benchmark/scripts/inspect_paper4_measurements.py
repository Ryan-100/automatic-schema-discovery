import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

measurements = cur.execute("SELECT measurement_id, metric_type, target_property_text, value_real, unit, temperature_K, notes FROM Measurement WHERE evidence_id BETWEEN 31 AND 76").fetchall()
print(f"Measurements ({len(measurements)}):")
for m in measurements:
    print(" ", m)

