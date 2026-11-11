import sqlite3

conn = sqlite3.connect(r'benchmark/results/holdout/mse2_h16_train.db')
cur = conn.cursor()
cur.execute('''
    SELECT COUNT(*) FROM Evidence 
    WHERE source_location LIKE "%Tajima%" 
       OR statement_summary LIKE "%Tajima%" 
       OR notes LIKE "%Tajima%"
       OR statement_summary LIKE "%First Carbon-Carbon Bond%"
''')
count = cur.fetchone()[0]
print("Leakage count in H16 train DB:", count)
conn.close()

