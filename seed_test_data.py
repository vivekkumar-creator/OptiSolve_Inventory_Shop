"""
Seed test data for comprehensive testing
Populates master tables with sample inventory, customers, and suppliers
"""

import sqlite3
from database import InventoryDatabase
from datetime import datetime, timedelta
import random

def seed_test_data():
    db = InventoryDatabase()
    cursor = db.conn.cursor()
    
    # Get test user ID
    cursor.execute("SELECT user_id FROM system_users WHERE email = ?", ("owner@test.shop",))
    user_data = cursor.fetchone()
    if not user_data:
        print("❌ Test user not found")
        return False
    
    user_id = user_data['user_id']
    print(f"✅ Found user: {user_id}")
    
    # Clear existing test data for this user
    cursor.execute("DELETE FROM items WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM item_master_extended WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM customer_master WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM supplier_master WHERE user_id = ?", (user_id,))
    db.conn.commit()
    print("✅ Cleared existing test data")
    
    # Sample pharmacy items for simpler items table
    sample_items = [
        ("Aspirin 500mg", "medical", 8.50, 20, 10, 5, 100),
        ("Ibuprofen 400mg", "medical", 12.00, 15, 8, 5, 80),
        ("Omeprazole 20mg", "medical", 45.00, 10, 6, 2, 50),
        ("Amoxicillin 500mg", "medical", 35.00, 25, 15, 8, 200),
        ("Vitamin C 1000mg", "medical", 150.00, 8, 5, 2, 30),
        ("Cough Syrup", "medical", 80.00, 6, 4, 1, 20),
        ("Antibiotic Cream", "medical", 55.00, 18, 12, 6, 100),
        ("Multivitamin Tablet", "medical", 120.00, 12, 8, 3, 60),
        ("Insulin Pen", "medical", 450.00, 4, 2, 0, 10),
        ("Blood Pressure Monitor", "medical", 1200.00, 5, 3, 1, 15),
    ]
    
    print("\n📦 Seeding inventory items into items table...")
    for item_data in sample_items:
        item_name, btype, unit_cost, eoq, rp, current, max_stock = item_data
        try:
            cursor.execute('''
                INSERT INTO items 
                (user_id, item_name, business_type, unit_cost, eoq, 
                 reorder_point, current_stock, max_stock, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (user_id, item_name, btype, unit_cost, eoq, rp, current, max_stock))
            print(f"  ✅ {item_name} - Stock: {current}, Cost: ₹{unit_cost}")
        except Exception as e:
            print(f"  ❌ {item_name}: {e}")
    
    # Sample customers
    sample_customers = [
        ("Rajesh Kumar", "9876543210", "rajesh@example.com"),
        ("Priya Singh", "9876543211", "priya@example.com"),
        ("Amit Patel", "9876543212", "amit@example.com"),
        ("Neha Sharma", "9876543213", "neha@example.com"),
        ("Vikram Mehta", "9876543214", "vikram@example.com"),
    ]
    
    print("\n👥 Seeding customers...")
    for name, phone, email in sample_customers:
        try:
            cursor.execute('''
                INSERT INTO customer_master 
                (user_id, customer_name, phone, email, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
            ''', (user_id, name, phone, email))
            print(f"  ✅ {name}")
        except Exception as e:
            print(f"  ❌ {name}: {e}")
    
    # Sample suppliers
    sample_suppliers = [
        ("PharmaCorp Distributors", "9988776655", "sales@pharmacorp.com"),
        ("HealthCare Supplies Ltd", "9988776656", "info@hcsupplies.com"),
        ("MediDistribution Inc", "9988776657", "orders@medidist.com"),
        ("GenericMeds Wholesale", "9988776658", "wholesale@genericmeds.com"),
        ("Premium Pharma Group", "9988776659", "contact@premiumpharma.com"),
    ]
    
    print("\n🏢 Seeding suppliers...")
    for name, phone, email in sample_suppliers:
        try:
            cursor.execute('''
                INSERT INTO supplier_master 
                (user_id, supplier_name, phone, email, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
            ''', (user_id, name, phone, email))
            print(f"  ✅ {name}")
        except Exception as e:
            print(f"  ❌ {name}: {e}")
    
    db.conn.commit()
    
    # Verify data
    cursor.execute("SELECT COUNT(*) as count FROM items WHERE user_id = ?", (user_id,))
    item_count = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM customer_master WHERE user_id = ?", (user_id,))
    customer_count = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM supplier_master WHERE user_id = ?", (user_id,))
    supplier_count = cursor.fetchone()['count']
    
    print("\n" + "="*60)
    print("📊 TEST DATA SUMMARY")
    print("="*60)
    print(f"✅ Items created: {item_count}")
    print(f"✅ Customers created: {customer_count}")
    print(f"✅ Suppliers created: {supplier_count}")
    print("="*60)
    
    return True

if __name__ == '__main__':
    seed_test_data()
