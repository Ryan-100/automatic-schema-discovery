import sqlite3

conn = sqlite3.connect(r'benchmark/results/holdout/mse2_h14_train.db')
cur = conn.cursor()
cur.execute('''
    SELECT COUNT(*) FROM Evidence 
    WHERE source_location LIKE "%jp021881u%" 
       OR statement_summary LIKE "%jp021881u%" 
       OR notes LIKE "%jp021881u%"
''')
count = cur.fetchone()[0]
print("Leakage count in H14 train DB:", count)
conn.close()

