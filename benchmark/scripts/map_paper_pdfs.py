import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PDF_DIR = ROOT / "benchmark" / "mse2_catalysis" / "pdfs"
DB_PATH = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("SELECT paper_id, title, doi FROM Paper ORDER BY paper_id")
papers = cur.fetchall()
conn.close()

pdfs = list(PDF_DIR.glob("*.pdf"))

mapping = {}
for pid, title, doi in papers:
    # Match by title prefix or keywords
    matched = None
    t_clean = "".join(c for c in title.lower() if c.isalnum() or c.isspace())
    best_overlap = 0
    for p in pdfs:
        p_clean = "".join(c for c in p.stem.lower() if c.isalnum() or c.isspace())
        t_words = set(t_clean.split())
        p_words = set(p_clean.split())
        overlap = len(t_words.intersection(p_words))
        if overlap > best_overlap:
            best_overlap = overlap
            matched = p.name
    mapping[pid] = {
        "title": title,
        "pdf": matched,
        "overlap": best_overlap
    }
    print(f"Paper {pid:2d} -> {matched} (overlap: {best_overlap})")

