import sqlite3
import fitz

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

paper = cur.execute("SELECT paper_id, title, doi FROM Paper WHERE paper_id = 5").fetchone()
print("Paper 5 in DB:", paper)

evidences = cur.execute("SELECT evidence_id, source_location, statement_summary FROM Evidence WHERE paper_id = 5").fetchall()
print(f"\nEvidences for Paper 5 ({len(evidences)}):")
for e in evidences:
    print(f"  {e[0]}: [{e[1]}] {e[2]}")

catalysts = cur.execute("SELECT catalyst_id, catalyst_label, composition_text, support_text, catalyst_description FROM Catalyst WHERE paper_id = 5").fetchall()
print(f"\nCatalysts ({len(catalysts)}):")
for c in catalysts:
    print(f"  {c}")

measurements = cur.execute("SELECT measurement_id, metric_type, target_property_text, value_real, unit, temperature_K, notes FROM Measurement WHERE evidence_id IN (SELECT evidence_id FROM Evidence WHERE paper_id = 5)").fetchall()
print(f"\nMeasurements ({len(measurements)}):")
for m in measurements:
    print(f"  {m}")

# PDF check
doc = fitz.open("benchmark/mse2_catalysis/pdfs/A 13CO isotopic study on the CO promotion effect in methane dehydroaromatization reaction over a Mo_HMCM-49 catalyst.pdf")
print(f"\nPDF Page count: {len(doc)}")
print("\n--- PDF PAGE 1 ---")
print(doc[0].get_text()[:1200])

