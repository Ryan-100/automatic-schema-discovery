import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

def print_table(name, query):
    cur.execute(query)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    print(f"\n--- {name} ({len(rows)}) ---")
    for r in rows:
        print(dict(zip(cols, r)))

print_table("Catalyst", "SELECT * FROM Catalyst WHERE paper_id = 3")
print_table("CatalystPreparation", "SELECT * FROM CatalystPreparation WHERE catalyst_id IN (11, 12)")
print_table("Measurement", "SELECT * FROM Measurement WHERE evidence_id BETWEEN 23 AND 30")
print_table("ReactionStep", "SELECT * FROM ReactionStep WHERE pathway_id IN (SELECT pathway_id FROM ReactionPathway WHERE reaction_id IN (SELECT reaction_id FROM Reaction WHERE paper_id = 3))")
print_table("Evidence", "SELECT * FROM Evidence WHERE paper_id = 3")

