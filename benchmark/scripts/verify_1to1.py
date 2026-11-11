import sqlite3
from pathlib import Path

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")
all_pdfs = sorted(p.name for p in pdf_dir.glob("*.pdf"))

db_papers = cur.execute("SELECT paper_id, title, doi FROM Paper ORDER BY paper_id").fetchall()

print("ALL 20 PDFS:")
for i, p in enumerate(all_pdfs, start=1):
    print(f" {i:02d}: {p}")

print("\nALL 20 DB PAPERS:")
for p in db_papers:
    print(f" {p[0]:02d}: {p[1]} (DOI: {p[2]})")

