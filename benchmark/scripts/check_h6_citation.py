import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

leak_ev = cur.execute("""
    SELECT e.paper_id, p.title, e.statement_summary
    FROM Evidence e
    JOIN Paper p ON e.paper_id = p.paper_id
    WHERE e.paper_id != 6
      AND (e.statement_summary LIKE '%10.1016/j.theochem.2005.10.050%'
        OR e.statement_summary LIKE '%Geerlings%'
        OR e.statement_summary LIKE '%electrophilic aromatic%')
""").fetchall()

print(f"Citation leakage matches in other papers: {len(leak_ev)}")
for row in leak_ev:
    print(row)
