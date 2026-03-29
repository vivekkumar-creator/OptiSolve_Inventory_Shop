from database import InventoryDatabase
from werkzeug.security import generate_password_hash

db = InventoryDatabase()
cursor = db.conn.cursor()

# Create admin user with password hash
admin_email = 'admin@optisol.test'
admin_password = 'admin@123'
admin_name = 'System Administrator'
admin_phone = '9876543210'

# Generate password hash
password_hash = generate_password_hash(admin_password)

try:
    # Insert admin user into system_users
    # Note: Admin uses company_id=1 and shop_id=1 (the platform admin)
    cursor.execute('''
        INSERT INTO system_users 
        (company_id, full_name, email, phone, password_hash, role, shop_id, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', (1, admin_name, admin_email, admin_phone, password_hash, 'Admin', 1, 1))
    
    db.conn.commit()
    
    print("✅ Admin user created successfully!")
    print(f"   Email: {admin_email}")
    print(f"   Password: {admin_password}")
    print(f"   Role: Admin")
    print(f"   Status: Active")
    
    # Verify it was created
    cursor.execute("SELECT user_id, email, role FROM system_users WHERE email = ?", (admin_email,))
    admin = cursor.fetchone()
    if admin:
        admin_dict = dict(admin)
        print(f"\n✓ Verified - Admin ID: {admin_dict['user_id']}, Role: {admin_dict['role']}")
    
except Exception as e:
    print(f"❌ Error creating admin user: {e}")
    db.conn.rollback()
