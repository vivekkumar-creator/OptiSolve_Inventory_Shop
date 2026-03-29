"""
Test Optimization Tab End-to-End
Uploads sample data and runs optimization
"""

import requests
import json
import time
import os
import glob

BASE_URL = 'http://localhost:5000'
USER_EMAIL = 'testowner@pharmacy.com'
USER_PASSWORD = 'password123'

def test_optimization():
    print("=" * 60)
    print("OPTIMIZATION TAB - END-TO-END TEST")
    print("=" * 60)
    
    # Clear old uploads to force fresh processing
    print("\n0️⃣ Cleaning up old uploads...")
    for f in glob.glob('uploads/*'):
        try:
            os.remove(f)
        except:
            pass
    print("✓ Cleared uploads")
    
    session = requests.Session()
    
    # 1. Login
    print("\n1️⃣ Logging in...")
    login_resp = session.post(f'{BASE_URL}/api/auth/login', json={
        'email': USER_EMAIL,
        'password': USER_PASSWORD
    })
    
    if login_resp.status_code != 200:
        print(f"❌ Login failed: {login_resp.text}")
        return
    
    user = login_resp.json().get('user', {})
    uid = user.get('user_id')
    print(f"✓ Logged in as: {user.get('full_name')} (ID: {uid})")
    
    # 2. Clear existing inventory
    print("\n2️⃣ Clearing existing inventory...")
    clear_resp = session.post(f'{BASE_URL}/api/inventory/clear')
    if clear_resp.status_code == 200:
        print("✓ Inventory cleared")
    
    # 3. Upload inventory file
    print("\n3️⃣ Uploading inventory CSV...")
    with open('test_inventory_sample.csv', 'rb') as f:
        files = {'file': f}
        data = {'type': 'inventory'}
        upload_inv = session.post(f'{BASE_URL}/api/upload', files=files, data=data)
    
    if upload_inv.status_code != 200:
        print(f"❌ Inventory upload failed: {upload_inv.text}")
        return
    
    upload_id = upload_inv.json().get('data', {}).get('upload_id')
    print(f"✓ Inventory uploaded: {upload_id}")
    
    # 4. Upload sales file
    print("\n4️⃣ Uploading sales CSV...")
    with open('test_sales_sample.csv', 'rb') as f:
        files = {'file': f}
        data = {'type': 'sales'}
        upload_sales = session.post(f'{BASE_URL}/api/upload', files=files, data=data)
    
    if upload_sales.status_code != 200:
        print(f"❌ Sales upload failed: {upload_sales.text}")
        return
    
    sales_id = upload_sales.json().get('data', {}).get('upload_id')
    print(f"✓ Sales uploaded: {sales_id}")
    
    # 5. Run optimization
    print("\n5️⃣ Running optimization...")
    opt_resp = session.post(f'{BASE_URL}/api/optimize', json={
        'mode': 'firstTime',
        'upload_id': upload_id,
        'sales_history_id': sales_id,
        'business_type': 'general',
        'ordering_strategy': 'eoq'
    })
    
    if opt_resp.status_code != 200:
        print(f"❌ Optimization failed: {opt_resp.text}")
        return
    
    opt_data = opt_resp.json()
    results = opt_data.get('optimization_results', [])
    summary = opt_data.get('summary', {})
    
    print(f"✓ Optimization complete!")
    print(f"  Items optimized: {len(results)}")
    print(f"  Total annual cost: INR {summary.get('total_annual_cost', 0):.2f}")
    print(f"  Orders per year: {summary.get('total_orders_per_year', 0):.2f}")
    
    # 6. Show sample results
    print("\n6️⃣ Sample Optimization Results:")
    print("-" * 80)
    print(f"{'Item':<40} {'EOQ':<8} {'ROP':<8} {'Annual Cost'}")
    print("-" * 80)
    
    for item in results[:5]:
        item_name = item.get('item_name', 'N/A')[:38]
        print(f"{item_name:<40} {item.get('eoq', 0):<8.1f} {item.get('reorder_point', 0):<8.1f} INR {item.get('total_annual_cost', 0):.2f}")
    
    if len(results) > 5:
        print(f"... and {len(results) - 5} more items")
    
    print("-" * 80)
    
    # 7. Save results to database
    print("\n7️⃣ Saving optimization results to inventory...")
    saved_count = 0
    for item in results:
        save_resp = session.post(f'{BASE_URL}/api/inventory/update-optimization', json={
            'item_name': item.get('item_name'),
            'eoq': item.get('eoq'),
            'reorder_point': item.get('reorder_point'),
            'safety_stock': item.get('safety_stock')
        })
        
        if save_resp.status_code == 200:
            saved_count += 1
    
    print(f"✓ Saved {saved_count} items to inventory database")
    
    # 8. Verify inventory now exists
    print("\n8️⃣ Verifying final inventory status...")
    check_final = session.get(f'{BASE_URL}/api/inventory/check')
    final_count = check_final.json().get('item_count', 0)
    print(f"✓ Inventory database has {final_count} items")
    
    print("\n" + "=" * 60)
    print("OPTIMIZATION TAB TEST COMPLETE!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Go to http://localhost:5000/shop-dashboard")
    print("2. Click 'Optimization' tab")
    print("3. Click 'Run Optimization'")
    print("4. See results displayed in the table!")

if __name__ == '__main__':
    try:
        test_optimization()
    except Exception as e:
        print(f"\nError: {str(e)}")
        import traceback
        traceback.print_exc()

