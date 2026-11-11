import sqlite3

conn = sqlite3.connect(r'benchmark/results/holdout/mse2_h18_train.db')
cur = conn.cursor()
cur.execute('''
    SELECT COUNT(*) FROM Evidence 
    WHERE source_location LIKE "%C7CP03440G%" 
       OR statement_summary LIKE "%C7CP03440G%" 
       OR notes LIKE "%C7CP03440G%"
''')
count = cur.fetchone()[0]
print("Leakage count in H18 train DB:", count)
conn.close()

