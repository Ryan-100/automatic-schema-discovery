import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]

for t in tables:
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({t})")]
    count = 0
    if "paper_id" in cols:
        count = cur.execute(f"SELECT COUNT(*) FROM {t} WHERE paper_id = 3").fetchone()[0]
    elif "evidence_id" in cols:
        count = cur.execute(f"SELECT COUNT(*) FROM {t} WHERE evidence_id IN (SELECT evidence_id FROM Evidence WHERE paper_id = 3)").fetchone()[0]
    if count > 0:
        print(f"Table {t}: {count} rows")

