import sqlite3

conn = sqlite3.connect(r'benchmark/results/holdout/mse2_h17_train.db')
cur = conn.cursor()
cur.execute('''
    SELECT COUNT(*) FROM Evidence 
    WHERE source_location LIKE "%C6CY00119J%" 
       OR statement_summary LIKE "%C6CY00119J%" 
       OR notes LIKE "%C6CY00119J%"
''')
count = cur.fetchone()[0]
print("Leakage count in H17 train DB:", count)
conn.close()

