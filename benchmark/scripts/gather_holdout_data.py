import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOLDOUT_DIR = ROOT / "benchmark" / "results" / "holdout"
DB_PATH = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cur = conn.cursor()
cur.execute("SELECT paper_id, title, doi, publication_year, journal, research_topic FROM Paper ORDER BY paper_id")
papers = [dict(r) for r in cur.fetchall()]
conn.close()

print(f"Loaded {len(papers)} papers from DB.")

folds_data = []
for p in papers:
    pid = p["paper_id"]
    if pid == 1:
        json_path = HOLDOUT_DIR / "holdout_comparison_summary.json"
    else:
        json_path = HOLDOUT_DIR / f"holdout_h{pid}_comparison_summary.json"
    
    if not json_path.exists():
        print(f"Missing json for H{pid}: {json_path}")
        continue
    
    data = json.loads(json_path.read_text(encoding="utf-8"))
    print(f"H{pid}: loaded {len(data)} questions from {json_path.name}")
    folds_data.append({
        "paper": p,
        "questions": data
    })

print(f"Total folds loaded successfully: {len(folds_data)}")

