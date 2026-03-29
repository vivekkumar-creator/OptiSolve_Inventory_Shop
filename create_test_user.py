#!/usr/bin/env python3
"""
Create test user for optimization testing
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import InventoryDatabase
from werkzeug.security import generate_password_hash

# Create database and initialize
db = InventoryDatabase()
conn = db.conn
cursor = conn.cursor()

# Create test company if not exists
cursor.execute("SELECT company_id FROM companies LIMIT 1")
company = cursor.fetchone()
if not company:
    cursor.execute(
        "INSERT INTO companies (name, created_at, updated_at) VALUES (?, datetime('now'), datetime('now'))",
        ('Test Company',)
    )
    company_id = cursor.lastrowid
    conn.commit()
else:
    company_id = company[0]

# Create test shop
cursor.execute(
    "INSERT INTO shops (user_id, shop_name, location, is_active, created_at, updated_at) VALUES (?, ?, ?, 1, datetime('now'), datetime('now'))",
    (1, 'Test Medical Shop', 'Test Location')
)
shop_id = cursor.lastrowid
conn.commit()

# Create test user (owner role)
password_hash = generate_password_hash('owner@123')
cursor.execute(
    '''INSERT INTO system_users 
       (company_id, shop_id, full_name, email, phone, password_hash, role, is_active, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'))''',
    (company_id, shop_id, 'Test Owner', 'owner@test.shop', '9999999999', password_hash, 'owner')
)
user_id = cursor.lastrowid
conn.commit()

# Also create an admin user
password_hash_admin = generate_password_hash('admin@123')
cursor.execute(
    '''INSERT INTO system_users 
       (company_id, shop_id, full_name, email, phone, password_hash, role, is_active, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'))''',
    (company_id, 1, 'Test Admin', 'admin@test.shop', '9999999998', password_hash_admin, 'admin')
)
admin_id = cursor.lastrowid
conn.commit()

print("✅ Test users created:")
print(f"  Owner: owner@test.shop / owner@123 (user_id={user_id}, shop_id={shop_id})")
print(f"  Admin: admin@test.shop / admin@123 (user_id={admin_id})")

db.close()
