from database import InventoryDatabase

db = InventoryDatabase()
cursor = db.conn.cursor()

# Check for admin user
cursor.execute("SELECT user_id, email, role, is_active, full_name FROM system_users WHERE email = 'admin@optisol.test'")
row = cursor.fetchone()

if row:
    user = dict(row)
    print(f"✅ Admin user found:")
    print(f"   Email: {user['email']}")
    print(f"   Role: {user['role']}")
    print(f"   Active: {user['is_active']}")
    print(f"   Name: {user['full_name']}")
else:
    print("❌ Admin user NOT found - need to create it")

# List all users for reference
print("\n📋 All users in system:")
cursor.execute("SELECT user_id, email, role, full_name FROM system_users")
rows = cursor.fetchall()
for row in rows:
    user = dict(row)
    print(f"   {user['email']} - Role: {user['role']} - {user['full_name']}")
