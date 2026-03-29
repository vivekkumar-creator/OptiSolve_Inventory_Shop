import sqlite3, os

db_path = os.path.join('data', 'inventory.db') if os.path.exists(os.path.join('data','inventory.db')) else 'inventory.db'
print('Using db:', db_path)

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
c = conn.cursor()

c.execute('SELECT COUNT(*) as cnt FROM sales')
print('Total sales rows:', c.fetchone()[0])

c.execute('SELECT MIN(sale_date) as mn, MAX(sale_date) as mx FROM sales WHERE sale_date IS NOT NULL')
row = c.fetchone()
print('Date range:', row[0], 'to', row[1])

c.execute("SELECT COUNT(*) as cnt FROM sales WHERE sale_date >= date('now', '-12 months')")
print('Rows in last 12 months:', c.fetchone()[0])

c.execute("SELECT COUNT(*) as cnt FROM sales WHERE total_amount IS NULL OR total_amount = 0")
print('Rows with NULL/0 total_amount:', c.fetchone()[0])

c.execute('SELECT user_id, COUNT(*) as cnt, MIN(sale_date) as mn, MAX(sale_date) as mx FROM sales GROUP BY user_id')
for r in c.fetchall():
    print(f'  user_id={r[0]}: {r[1]} rows, dates {r[2]} to {r[3]}')

conn.close()
