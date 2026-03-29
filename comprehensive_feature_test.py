"""
Comprehensive Feature Testing Script
Tests all dashboard features systematically via API calls
"""

import requests
import json
from datetime import datetime, timedelta
import time

BASE_URL = 'http://127.0.0.1:5000'
session = requests.Session()

# Test credentials
EMAIL = 'owner@test.shop'
PASSWORD = 'owner@123'

def log(msg, status='INFO'):
    timestamp = datetime.now().strftime('%H:%M:%S')
    print(f"[{timestamp}] {status}: {msg}")

def test_login():
    """Test 1: User Login"""
    log("=" * 60)
    log("TEST 1: LOGIN", "START")
    try:
        response = session.post(f'{BASE_URL}/api/auth/login', json={
            'email': EMAIL,
            'password': PASSWORD
        })
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                log(f"✅ Login successful - User: {data.get('user', {}).get('email')}", "PASS")
                return True
        log(f"❌ Login failed: {response.text}", "FAIL")
        return False
    except Exception as e:
        log(f"❌ Login error: {e}", "ERROR")
        return False

def test_get_inventory():
    """Test 2: Fetch Inventory"""
    log("=" * 60)
    log("TEST 2: GET INVENTORY", "START")
    try:
        response = session.get(f'{BASE_URL}/api/inventory')
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                items = data.get('items', [])
                log(f"✅ Inventory loaded - {len(items)} items found", "PASS")
                return items
        log(f"❌ Failed to get inventory: {response.text}", "FAIL")
        return []
    except Exception as e:
        log(f"❌ Inventory error: {e}", "ERROR")
        return []

def test_create_customer():
    """Test 3: Create Customer"""
    log("=" * 60)
    log("TEST 3: CREATE CUSTOMER", "START")
    try:
        customer_data = {
            'name': f'Test Customer {datetime.now().strftime("%M%S")}',
            'phone': '9876543210',
            'email': f'customer{datetime.now().strftime("%M%S")}@test.com'
        }
        response = session.post(f'{BASE_URL}/api/customers', json=customer_data)
        if response.status_code == 201:
            data = response.json()
            if data.get('success'):
                log(f"✅ Customer created - ID: {data.get('customer_id')}", "PASS")
                return data.get('customer_id')
        log(f"❌ Failed to create customer: {response.text}", "FAIL")
        return None
    except Exception as e:
        log(f"❌ Customer creation error: {e}", "ERROR")
        return None

def test_create_supplier():
    """Test 4: Create Supplier"""
    log("=" * 60)
    log("TEST 4: CREATE SUPPLIER", "START")
    try:
        supplier_data = {
            'name': f'Test Supplier {datetime.now().strftime("%M%S")}',
            'phone': '9876543211',
            'email': f'supplier{datetime.now().strftime("%M%S")}@test.com'
        }
        response = session.post(f'{BASE_URL}/api/suppliers', json=supplier_data)
        if response.status_code == 201:
            data = response.json()
            if data.get('success'):
                log(f"✅ Supplier created - ID: {data.get('supplier_id')}", "PASS")
                return data.get('supplier_id')
        log(f"❌ Failed to create supplier: {response.text}", "FAIL")
        return None
    except Exception as e:
        log(f"❌ Supplier creation error: {e}", "ERROR")
        return None

def test_create_bill(items):
    """Test 5: Create Bill"""
    log("=" * 60)
    log("TEST 5: CREATE BILL", "START")
    try:
        if not items or len(items) < 2:
            log("❌ Not enough items in inventory for bill test", "FAIL")
            return None
        
        bill_data = {
            'bill_items': [
                {
                    'item_id': items[0]['item_id'],
                    'quantity': 2,
                    'rate': items[0].get('purchase_price', 100)
                },
                {
                    'item_id': items[1]['item_id'],
                    'quantity': 1,
                    'rate': items[1].get('purchase_price', 100)
                }
            ],
            'gst_percent': 5,
            'discount_percent': 0,
            'customer_id': 0,  # Walk-in customer
            'payment_method': 'cash'
        }
        
        response = session.post(f'{BASE_URL}/api/bills', json=bill_data)
        if response.status_code == 201:
            data = response.json()
            if data.get('success'):
                log(f"✅ Bill created - ID: {data.get('bill_id')}, Total: ₹{data.get('bill_total', 0)}", "PASS")
                return data.get('bill_id')
        log(f"❌ Failed to create bill: {response.text}", "FAIL")
        return None
    except Exception as e:
        log(f"❌ Bill creation error: {e}", "ERROR")
        return None

def test_get_bills():
    """Test 6: Fetch Bills"""
    log("=" * 60)
    log("TEST 6: GET BILLS", "START")
    try:
        response = session.get(f'{BASE_URL}/api/bills')
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                bills = data.get('bills', [])
                log(f"✅ Bills loaded - {len(bills)} bills found", "PASS")
                return bills
        log(f"❌ Failed to get bills: {response.text}", "FAIL")
        return []
    except Exception as e:
        log(f"❌ Bills fetch error: {e}", "ERROR")
        return []

def test_get_sales(date_from=None, date_to=None):
    """Test 7: Fetch Sales/Transactions"""
    log("=" * 60)
    log("TEST 7: GET SALES/TRANSACTIONS", "START")
    try:
        if not date_from:
            date_from = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not date_to:
            date_to = datetime.now().strftime('%Y-%m-%d')
        
        response = session.get(f'{BASE_URL}/api/sales?date_from={date_from}&date_to={date_to}')
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                sales = data.get('sales', [])
                log(f"✅ Sales loaded - {len(sales)} transactions found", "PASS")
                return sales
        log(f"❌ Failed to get sales: {response.text}", "FAIL")
        return []
    except Exception as e:
        log(f"❌ Sales fetch error: {e}", "ERROR")
        return []

def test_get_low_stock_alerts():
    """Test 8: Fetch Low Stock Alerts"""
    log("=" * 60)
    log("TEST 8: GET LOW STOCK ALERTS", "START")
    try:
        response = session.get(f'{BASE_URL}/api/alerts/low-stock')
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                alerts = data.get('alerts', [])
                count = data.get('count', 0)
                log(f"✅ Alerts loaded - {count} low-stock items", "PASS")
                return alerts
        log(f"❌ Failed to get alerts: {response.text}", "FAIL")
        return []
    except Exception as e:
        log(f"❌ Alerts fetch error: {e}", "ERROR")
        return []

def test_get_customers():
    """Test 9: Fetch Customers"""
    log("=" * 60)
    log("TEST 9: GET CUSTOMERS", "START")
    try:
        response = session.get(f'{BASE_URL}/api/customers')
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                customers = data.get('customers', [])
                log(f"✅ Customers loaded - {len(customers)} customers found", "PASS")
                return customers
        log(f"❌ Failed to get customers: {response.text}", "FAIL")
        return []
    except Exception as e:
        log(f"❌ Customers fetch error: {e}", "ERROR")
        return []

def test_get_suppliers():
    """Test 10: Fetch Suppliers"""
    log("=" * 60)
    log("TEST 10: GET SUPPLIERS", "START")
    try:
        response = session.get(f'{BASE_URL}/api/suppliers')
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                suppliers = data.get('suppliers', [])
                log(f"✅ Suppliers loaded - {len(suppliers)} suppliers found", "PASS")
                return suppliers
        log(f"❌ Failed to get suppliers: {response.text}", "FAIL")
        return []
    except Exception as e:
        log(f"❌ Suppliers fetch error: {e}", "ERROR")
        return []

def test_get_dashboard_stats():
    """Test 11: Get Dashboard Statistics"""
    log("=" * 60)
    log("TEST 11: GET DASHBOARD STATS", "START")
    try:
        # Test inventory count
        inv_response = session.get(f'{BASE_URL}/api/inventory')
        inv_data = inv_response.json() if inv_response.status_code == 200 else {}
        
        # Test today's sales
        today = datetime.now().strftime('%Y-%m-%d')
        sales_response = session.get(f'{BASE_URL}/api/sales?date_from={today}&date_to={today}')
        sales_data = sales_response.json() if sales_response.status_code == 200 else {}
        
        if inv_data.get('success') and sales_data.get('success'):
            inv_count = len(inv_data.get('items', []))
            sales_count = len(sales_data.get('sales', []))
            total_sales = sum(s.get('total_amount', 0) for s in sales_data.get('sales', []))
            log(f"✅ Dashboard stats - Inventory: {inv_count} items, Today's Sales: {sales_count} transactions, Total: ₹{total_sales}", "PASS")
            return True
        log(f"❌ Failed to get dashboard stats", "FAIL")
        return False
    except Exception as e:
        log(f"❌ Dashboard stats error: {e}", "ERROR")
        return False

def run_all_tests():
    """Run all tests systematically"""
    log("COMPREHENSIVE FEATURE TEST SUITE", "INFO")
    log(f"Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", "INFO")
    
    results = {}
    
    # Test 1: Login
    results['login'] = test_login()
    if not results['login']:
        log("❌ Cannot proceed - login failed", "CRITICAL")
        return results
    
    time.sleep(1)
    
    # Test 2: Inventory
    results['inventory'] = test_get_inventory()
    
    time.sleep(0.5)
    
    # Test 3: Create Customer
    results['create_customer'] = test_create_customer()
    
    time.sleep(0.5)
    
    # Test 4: Create Supplier
    results['create_supplier'] = test_create_supplier()
    
    time.sleep(0.5)
    
    # Test 5: Create Bill
    if results['inventory']:
        results['create_bill'] = test_create_bill(results['inventory'])
    else:
        log("⚠️ Skipping bill creation - no inventory", "WARN")
        results['create_bill'] = None
    
    time.sleep(0.5)
    
    # Test 6: Get Bills
    results['bills'] = test_get_bills()
    
    time.sleep(0.5)
    
    # Test 7: Get Sales
    results['sales'] = test_get_sales()
    
    time.sleep(0.5)
    
    # Test 8: Low Stock Alerts
    results['alerts'] = test_get_low_stock_alerts()
    
    time.sleep(0.5)
    
    # Test 9: Customers
    results['customers'] = test_get_customers()
    
    time.sleep(0.5)
    
    # Test 10: Suppliers
    results['suppliers'] = test_get_suppliers()
    
    time.sleep(0.5)
    
    # Test 11: Dashboard Stats
    results['dashboard_stats'] = test_get_dashboard_stats()
    
    # Summary
    log("=" * 60)
    log("TEST SUMMARY", "INFO")
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    log(f"Tests Passed: {passed}/{total}", "SUMMARY")
    log(f"End Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", "INFO")
    
    return results

if __name__ == '__main__':
    run_all_tests()
