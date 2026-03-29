#!/usr/bin/env python3
"""
Test optimization with complete inventory and sales data
"""
import requests
import json
import pandas as pd
import time

BASE_URL = "http://localhost:5000"
SESSION = requests.Session()

# Test credentials
CREDS = {
    'email': 'owner@test.shop',
    'password': 'owner@123'
}

def log(msg):
    print(f"\n{'='*60}")
    print(msg)
    print('='*60)

def login():
    """Login and get session"""
    log("[1] Logging in...")
    r = SESSION.post(f"{BASE_URL}/api/auth/login", json=CREDS)
    if r.status_code == 200:
        print(f"[OK] Login successful: {r.json()['message']}")
        return True
    else:
        print(f"[FAIL] Login failed: {r.text}")
        return False

def clear_inventory():
    """Clear existing inventory"""
    log("[2] Clearing inventory...")
    r = SESSION.post(f"{BASE_URL}/api/inventory/clear")
    if r.status_code == 200:
        print(f"[OK] Inventory cleared")
        return True
    else:
        print(f"[WARN] Clear failed (may not exist): {r.status_code}")
        return True

def upload_files():
    """Upload inventory and sales CSV files"""
    log("[3] Uploading inventory and sales files...")
    
    # Upload inventory
    with open('test_inventory_complete.csv', 'rb') as f:
        files = {'file': f}
        data = {'type': 'inventory'}
        r = SESSION.post(f"{BASE_URL}/api/upload", files=files, data=data)
    
    if r.status_code != 200:
        print(f"[FAIL] Inventory upload failed: {r.text}")
        return False
    
    inv_result = r.json()
    inventory_id = inv_result.get('data', {}).get('upload_id')
    print(f"[OK] Inventory uploaded (id={inventory_id})")
    
    # Upload sales
    with open('test_sales_complete.csv', 'rb') as f:
        files = {'file': f}
        data = {'type': 'sales'}
        r = SESSION.post(f"{BASE_URL}/api/upload", files=files, data=data)
    
    if r.status_code != 200:
        print(f"[FAIL] Sales upload failed: {r.text}")
        return False
    
    sales_result = r.json()
    sales_id = sales_result.get('data', {}).get('upload_id')
    print(f"[OK] Sales uploaded (id={sales_id})")
    
    return {'inventory_id': inventory_id, 'sales_id': sales_id}

def run_optimization(file_ids):
    """Run optimization with uploaded files"""
    log("[4] Running optimization...")
    
    payload = {
        'mode': 'firstTime',
        'upload_id': file_ids['inventory_id'],
        'sales_history_id': file_ids['sales_id'],
        'business_type': 'medical'
    }
    
    print(f"Payload: {json.dumps(payload, indent=2)}")
    
    r = SESSION.post(f"{BASE_URL}/api/optimize", json=payload)
    
    if r.status_code != 200:
        print(f"[FAIL] Optimization failed: {r.text}")
        return None
    
    result = r.json()
    print(f"[OK] Optimization completed")
    print(f"Full response: {json.dumps(result, indent=2, default=str)[:2000]}")
    print(f"Status: {result.get('status')}")
    
    return result

def analyze_results(result):
    """Analyze optimization results"""
    log("[5] Analyzing results...")
    
    if not result or 'optimization_results' not in result:
        print("[FAIL] No optimization_results in response")
        return False
    
    items = result['optimization_results']
    print(f"Total items: {len(items)}")
    
    # Check first few items
    print(f"\n[RESULTS] Sample Results (First 10 items):")
    print(f"{'Item Name':<35} {'EOQ':>10} {'ROP':>10} {'Safety Stock':>15} {'Annual Cost':>12}")
    print("-" * 85)
    
    eoq_values = []
    for item in items[:10]:
        eoq = item.get('eoq', 0)
        rop = item.get('reorder_point', 0)
        safety = item.get('safety_stock', 0)
        cost = item.get('annual_cost', 0)
        eoq_values.append(eoq)
        
        print(f"{item.get('item_name', 'Unknown'): <35} {eoq:>10.2f} {rop:>10.2f} {safety:>15.2f} INR {cost:>11.2f}")
    
    # Summary statistics
    print("\n[STATS] Summary Statistics:")
    print(f"Total items with results: {len(items)}")
    
    items_with_eoq = [x for x in items if x.get('eoq', 0) > 0]
    items_zero_eoq = [x for x in items if x.get('eoq', 0) == 0]
    
    print(f"Items with EOQ > 0: {len(items_with_eoq)}")
    print(f"Items with EOQ = 0: {len(items_zero_eoq)}")
    
    if items_with_eoq:
        eoq_vals = [x['eoq'] for x in items_with_eoq]
        print(f"  Min EOQ: {min(eoq_vals):.2f}")
        print(f"  Max EOQ: {max(eoq_vals):.2f}")
        print(f"  Avg EOQ: {sum(eoq_vals)/len(eoq_vals):.2f}")
    else:
        print("  ❌ NO ITEMS HAVE EOQ > 0 - DEMAND FORECASTING NOT WORKING")
    
    # Check recommendations
    print(f"\n[TIPS] Sample Recommendations:")
    if 'recommendations' in items[0]:
        for rec in items[0].get('recommendations', [])[:3]:
            print(f"  - {rec}")
    
    return len(items_with_eoq) > 0

def save_results(result):
    """Try to save results to database"""
    log("[6] Saving optimization results to database...")
    
    if not result or 'optimization_results' not in result:
        print("[FAIL] No results to save")
        return False
    
    payload = {
        'items': result['optimization_results']
    }
    
    r = SESSION.post(f"{BASE_URL}/api/inventory/update-optimization", json=payload)
    
    if r.status_code == 200:
        print(f"[OK] Results saved: {r.json()['message']}")
        return True
    else:
        print(f"[FAIL] Save failed: {r.text}")
        return False

def main():
    """Main test flow"""
    print("\n" + "="*60)
    print("OPTIMIZATION TEST WITH COMPLETE DATA")
    print("="*60)
    
    if not login():
        return
    
    clear_inventory()
    
    file_ids = upload_files()
    if not file_ids:
        return
    
    # Wait a moment for processing
    time.sleep(1)
    
    result = run_optimization(file_ids)
    if not result:
        return
    
    success = analyze_results(result)
    
    if success:
        print("\n[OK] OPTIMIZATION WORKING CORRECTLY - EOQ > 0 FOR ITEMS")
        save_results(result)
    else:
        print("\n[FAIL] OPTIMIZATION NOT WORKING - DEMAND FORECASTING FAILED")
        print("   Need to debug forecaster.py")

if __name__ == '__main__':
    main()
