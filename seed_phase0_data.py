"""
Seed Phase 0 test data into database
Creates: Admin user, Test company, Test shops, Test staff users
"""

import sqlite3
from werkzeug.security import generate_password_hash
from datetime import datetime

db_path = 'data/inventory.db'

def seed_data():
    """Insert test data into Phase 0 tables"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("=" * 70)
    print("PHASE 0 DATABASE SEEDING")
    print("=" * 70)
    
    # Step 1: Create admin user (in users table)
    print("\n[STEP 1] Creating admin user...")
    try:
        cursor.execute('''
            INSERT INTO users (full_name, email, password_hash, business_name, is_active)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            'Admin User',
            'admin@optisol.test',
            generate_password_hash('admin@123'),
            'OptiSolve Test',
            1
        ))
        conn.commit()
        
        # Get the created user_id
        cursor.execute("SELECT user_id FROM users WHERE email='admin@optisol.test'")
        admin_user_id = cursor.fetchone()[0]
        print(f"  [OK] Admin user created (ID: {admin_user_id})")
        
    except sqlite3.IntegrityError:
        cursor.execute("SELECT user_id FROM users WHERE email='admin@optisol.test'")
        admin_user_id = cursor.fetchone()[0]
        print(f"  [OK] Admin user already exists (ID: {admin_user_id})")
    
    # Step 2: Create company for admin
    print("\n[STEP 2] Creating test company...")
    try:
        cursor.execute('''
            INSERT INTO companies 
            (user_id, business_name, owner_name, email, phone, business_type, 
             gst_number, pan_number, address, city, state, pincode, 
             drug_license_number, license_validity_date, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            admin_user_id,
            'OptiSolve Pharmacy Network',
            'Admin User',
            'admin@optisol.test',
            '+91-9876543210',
            'Pharmacy',
            '27ABCDE1234F2Z5',
            'ABCDE1234F',
            '123 Medical Street',
            'Bangalore',
            'Karnataka',
            '560001',
            'DRUG/LIC/2024/001',
            '2026-12-31',
            1
        ))
        conn.commit()
        
        cursor.execute("SELECT company_id FROM companies WHERE user_id=?", (admin_user_id,))
        company_id = cursor.fetchone()[0]
        print(f"  [OK] Company created (ID: {company_id})")
        
    except sqlite3.IntegrityError:
        cursor.execute("SELECT company_id FROM companies WHERE user_id=?", (admin_user_id,))
        company_id = cursor.fetchone()[0]
        print(f"  [OK] Company already exists (ID: {company_id})")
    
    # Step 3: Create GST slabs
    print("\n[STEP 3] Creating GST slabs...")
    gst_slabs = [
        (0, 'Exempted', 'GST Exempted medicines'),
        (5, '5% GST', 'Standard rate'),
        (12, '12% GST', 'Standard rate'),
        (18, '18% GST', 'Higher rate')
    ]
    
    slab_count = 0
    for gst_percent, category, description in gst_slabs:
        try:
            cursor.execute('''
                INSERT INTO gst_slabs (user_id, gst_percent, category, description, is_active)
                VALUES (?, ?, ?, ?, ?)
            ''', (admin_user_id, gst_percent, category, description, 1))
            slab_count += 1
        except sqlite3.IntegrityError:
            pass
    
    conn.commit()
    print(f"  [OK] {slab_count} GST slabs created")
    
    # Step 4: Create shops
    print("\n[STEP 4] Creating test shops...")
    shops = [
        ('OptiSolve Main Pharmacy', 'Bangalore Fort', 'main-pharmacy', '560001'),
        ('OptiSolve Indiranagar', 'Indiranagar', 'indiranagar-branch', '560038')
    ]
    
    shop_ids = []
    for shop_name, location, city, pincode in shops:
        try:
            cursor.execute('''
                INSERT INTO shops 
                (user_id, shop_name, location, manager_name, phone, address, city, state, pincode,
                 drug_license_number, license_validity_date, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                admin_user_id,
                shop_name,
                location,
                'Shop Manager',
                '+91-9876543210',
                f'{location}, Bangalore',
                city,
                'Karnataka',
                pincode,
                'DRUG/LIC/2024/SHOP',
                '2026-12-31',
                1
            ))
            conn.commit()
            
            cursor.execute("SELECT shop_id FROM shops WHERE user_id=? AND shop_name=?", 
                          (admin_user_id, shop_name))
            shop_id = cursor.fetchone()[0]
            shop_ids.append(shop_id)
            print(f"  [OK] Shop created: {shop_name} (ID: {shop_id})")
            
        except sqlite3.IntegrityError:
            cursor.execute("SELECT shop_id FROM shops WHERE user_id=? AND shop_name=?", 
                          (admin_user_id, shop_name))
            shop_id = cursor.fetchone()[0]
            shop_ids.append(shop_id)
            print(f"  [OK] Shop already exists: {shop_name} (ID: {shop_id})")
    
    # Step 5: Create staff users (system_users)
    print("\n[STEP 5] Creating test staff users...")
    staff_users = [
        ('Pharmacist A', 'pharmacist1@optisol.test', 'pharmacist', shop_ids[0] if shop_ids else None),
        ('Pharmacist B', 'pharmacist2@optisol.test', 'pharmacist', shop_ids[1] if len(shop_ids) > 1 else None),
        ('Manager', 'manager1@optisol.test', 'manager', shop_ids[0] if shop_ids else None),
    ]
    
    user_count = 0
    for full_name, email, role, shop_id in staff_users:
        try:
            cursor.execute('''
                INSERT INTO system_users 
                (company_id, full_name, email, phone, password_hash, role, shop_id, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                company_id,
                full_name,
                email,
                '+91-9876543210',
                generate_password_hash('staff@123'),
                role,
                shop_id,
                1
            ))
            user_count += 1
        except sqlite3.IntegrityError:
            pass
    
    conn.commit()
    print(f"  [OK] {user_count} staff users created")
    
    # Summary
    print("\n" + "=" * 70)
    print("SEEDING COMPLETE")
    print("=" * 70)
    print(f"""
Test Credentials:

ADMIN USER:
  Email: admin@optisol.test
  Password: admin@123
  Company: OptiSolve Pharmacy Network

PHARMACIST 1:
  Email: pharmacist1@optisol.test
  Password: staff@123
  Shop: OptiSolve Main Pharmacy

PHARMACIST 2:
  Email: pharmacist2@optisol.test
  Password: staff@123
  Shop: OptiSolve Indiranagar

MANAGER:
  Email: manager1@optisol.test
  Password: staff@123
  Shop: OptiSolve Main Pharmacy
  
Ready to test Phase 0 APIs!
    """)
    
    conn.close()

if __name__ == '__main__':
    seed_data()
