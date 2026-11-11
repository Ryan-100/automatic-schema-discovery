import sqlite3

c_e2e = sqlite3.connect("benchmark/results/holdout/mse2_h1_e2e.db")
c_full = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")

t_e2e = set(r[0] for r in c_e2e.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
t_full = set(r[0] for r in c_full.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))

print("In Full DB but not H1 e2e:", t_full - t_e2e)
print("In H1 e2e but not Full DB:", t_e2e - t_full)
