#!/usr/bin/env python3
"""
Test optimization with different medical strategies
Uses pre-calculated demand values to bypass forecasting issue
"""
import requests
import json
import time

BASE_URL = "http://localhost:5000"
SESSION = requests.Session()

# Test credentials
CREDS = {
    'email': 'owner@test.shop',
    'password': 'owner@123'
}

STRATEGIES = [
    'eoq',
    'periodic_monthly', 
    'periodic_quarterly',
    'min_max',
    'ven_critical'
]

def log(msg):
    print(f"\n{'='*70}")
    print(msg)
    print('='*70)

def login():
    """Login and get session"""
    log("[1] Logging in...")
    r = SESSION.post(f"{BASE_URL}/api/auth/login", json=CREDS)
    if r.status_code == 200:
        print(f"[OK] Login successful")
        return True
    else:
        print(f"[FAIL] Login failed: {r.text}")
        return False

def clear_inventory():
    """Clear existing inventory"""
    log("[2] Clearing inventory...")
    r = SESSION.post(f"{BASE_URL}/api/inventory/clear")
    print(f"[OK] Cleared")
    return True

def upload_files():
    """Upload inventory with demand and sales"""
    log("[3] Uploading files...")
    
    # Upload inventory with demand pre-calculated
    with open('test_inventory_with_demand.csv', 'rb') as f:
        files = {'file': f}
        data = {'type': 'inventory'}
        r = SESSION.post(f"{BASE_URL}/api/upload", files=files, data=data)
    
    if r.status_code != 200:
        print(f"[FAIL] Inventory upload failed")
        return False
    
    inv_result = r.json()
    inventory_id = inv_result.get('data', {}).get('upload_id')
    print(f"[OK] Inventory uploaded (id={inventory_id})")
    
    return {'inventory_id': inventory_id}

def run_optimization_with_strategy(file_ids, strategy):
    """Run optimization with specific strategy"""
    log(f"[4] Running optimization with strategy: {strategy}")
    
    payload = {
        'mode': 'firstTime',
        'upload_id': file_ids['inventory_id'],
        'ordering_strategy': strategy,
        'business_type': 'medical'
    }
    
    r = SESSION.post(f"{BASE_URL}/api/optimize", json=payload)
    
    if r.status_code != 200:
        print(f"[FAIL] Optimization failed: {r.text[:200]}")
        return None
    
    result = r.json()
    print(f"[OK] Optimization completed")
    return result

def analyze_results(result, strategy):
    """Analyze optimization results"""
    log(f"[5] Results for strategy: {strategy}")
    
    if not result or 'optimization_results' not in result:
        print("[FAIL] No results")
        return False
    
    items = result['optimization_results']
    print(f"Total items: {len(items)}")
    
    # Show first 5 items
    print(f"\n[RESULTS] Sample Results (First 5 items):")
    print(f"{'Item':<35} {'EOQ':>10} {'ROP':>10} {'Annual Cost':>15}")
    print("-" * 72)
    
    eoq_values = []
    for item in items[:5]:
        eoq = item.get('eoq', 0)
        rop = item.get('reorder_point', 0)
        cost = item.get('total_annual_cost', 0)
        eoq_values.append(eoq)
        
        item_name = item.get('item_name', 'Unknown')
        print(f"{item_name:<35} {eoq:>10.2f} {rop:>10.2f} INR {cost:>13.2f}")
    
    # Summary
    print(f"\n[STATS] Summary:")
    items_with_eoq = [x for x in items if x.get('eoq', 0) > 0]
    items_zero_eoq = [x for x in items if x.get('eoq', 0) == 0]
    
    print(f"Items with EOQ > 0: {len(items_with_eoq)}/{len(items)}")
    
    if items_with_eoq:
        eoq_vals = [x['eoq'] for x in items_with_eoq]
        print(f"  EOQ Range: {min(eoq_vals):.2f} - {max(eoq_vals):.2f}")
        print(f"  Avg EOQ: {sum(eoq_vals)/len(eoq_vals):.2f}")
        
        total_cost = sum(x.get('total_annual_cost', 0) for x in items)
        print(f"  Total Annual Cost: INR {total_cost:,.2f}")
        return True
    else:
        print(f"[WARN] All EOQ values are 0!")
        return False

def main():
    """Test all strategies"""
    print("\n" + "="*70)
    print("OPTIMIZATION TEST - DIFFERENT STRATEGIES")
    print("="*70)
    
    if not login():
        return
    
    clear_inventory()
    time.sleep(0.5)
    
    file_ids = upload_files()
    if not file_ids:
        return
    
    time.sleep(1)
    
    # Test each strategy
    results_summary = {}
    for strategy in STRATEGIES:
        result = run_optimization_with_strategy(file_ids, strategy)
        if result:
            success = analyze_results(result, strategy)
            results_summary[strategy] = success
    
    # Final summary
    log("FINAL SUMMARY")
    print("\nStrategy Test Results:")
    for strategy, success in results_summary.items():
        status = "[OK]" if success else "[FAIL]"
        print(f"  {status} {strategy}")
    
    working_strategies = [s for s, success in results_summary.items() if success]
    if working_strategies:
        print(f"\nWorking strategies: {', '.join(working_strategies)}")
    else:
        print("\nNo strategies produced valid results")

if __name__ == '__main__':
    main()
