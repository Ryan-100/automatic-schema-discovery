import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

papers = cur.execute("SELECT paper_id, title, doi FROM Paper ORDER BY paper_id").fetchall()
print(f"Total papers in DB: {len(papers)}")
for p in papers:
    print(f"ID {p[0]}: {p[1]} (DOI: {p[2]})")

