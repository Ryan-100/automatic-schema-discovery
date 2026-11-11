import sqlite3

conn = sqlite3.connect(r'benchmark/results/holdout/mse2_h20_train.db')
cur = conn.cursor()
cur.execute('''
    SELECT COUNT(*) FROM Evidence 
    WHERE source_location LIKE "%s10562-020-03308-7%" 
       OR statement_summary LIKE "%s10562-020-03308-7%" 
       OR notes LIKE "%s10562-020-03308-7%"
''')
count = cur.fetchone()[0]
print("Leakage count in H20 train DB:", count)
conn.close()

