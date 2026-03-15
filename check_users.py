import sqlite3
import os

db_path = 'data/inventory.db'

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("=== Users in Database ===")
    cursor.execute("SELECT user_id, email FROM users LIMIT 10")
    users = cursor.fetchall()
    for user in users:
        print(f"User ID: {user[0]}, Email: {user[1]}")
    
    if not users:
        print("No users found. Creating test user...")
    
    conn.close()
else:
    print(f"Database not found at {db_path}")
