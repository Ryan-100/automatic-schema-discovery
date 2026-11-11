import sqlite3

conn = sqlite3.connect(r'benchmark/results/holdout/mse2_h15_train.db')
cur = conn.cursor()
cur.execute('''
    SELECT COUNT(*) FROM Evidence 
    WHERE source_location LIKE "%d3cp01719b%" 
       OR statement_summary LIKE "%d3cp01719b%" 
       OR notes LIKE "%d3cp01719b%"
''')
count = cur.fetchone()[0]
print("Leakage count in H15 train DB:", count)
conn.close()

