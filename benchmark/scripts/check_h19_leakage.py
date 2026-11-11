import sqlite3

conn = sqlite3.connect(r'benchmark/results/holdout/mse2_h19_train.db')
cur = conn.cursor()
cur.execute('''
    SELECT COUNT(*) FROM Evidence 
    WHERE source_location LIKE "%ja4113808%" 
       OR statement_summary LIKE "%ja4113808%" 
       OR notes LIKE "%ja4113808%"
''')
count = cur.fetchone()[0]
print("Leakage count in H19 train DB:", count)
conn.close()

