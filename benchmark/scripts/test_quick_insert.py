"""
test_quick_insert.py
Tests creating the DB and inserting all 19 already-extracted papers into SQLite.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str((ROOT / "benchmark" / "scripts").resolve()))

from build_mse2_database import build_database
from populate_mse2_pilot import validate_and_insert

schema_path = ROOT / "benchmark" / "results" / "design_eval" / "P02_Q1" / "schema_P02_Q1.json"
parts_dir = ROOT / "benchmark" / "results" / "design_eval" / "P02_Q1" / "population_parts"
test_db = ROOT / "benchmark" / "results" / "design_eval" / "P02_Q1" / "test_insert.db"
test_db.unlink(missing_ok=True)

schema_doc = json.loads(schema_path.read_text(encoding="utf-8"))
tables_created = build_database(schema_path, test_db)
print(f"Created SQLite database with {tables_created} tables at {test_db.name}")

files = sorted(list(parts_dir.glob("*_relational.json")))
print(f"Testing insertion of {len(files)} extracted papers into SQLite...")

total_counts = {}
successful = 0
for f in files:
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        res = validate_and_insert(test_db, schema_doc, data)
        for t, c in res.items():
            total_counts[t] = total_counts.get(t, 0) + c
        successful += 1
    except Exception as e:
        print(f"FAILED on {f.name}: {e}")

print(f"\nSUCCESS! {successful}/{len(files)} papers inserted cleanly into SQLite!")
print("Top populated tables:")
for t, c in sorted(total_counts.items(), key=lambda x: -x[1])[:15]:
    if c > 0:
        print(f"  {t}: {c} rows")

test_db.unlink(missing_ok=True)
