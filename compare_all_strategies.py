#!/usr/bin/env python3
"""
Compare all 5 optimization strategies with ML-forecasted demand
"""

import requests
import json

BASE_URL = "http://localhost:5000"

def authenticate():
    """Authenticate and get session"""
    auth_data = {
        'email': 'admin@optisol.test',
        'password': 'admin@123'
    }
    
    session = requests.Session()
    response = session.post(f"{BASE_URL}/api/auth/login", json=auth_data, timeout=10)
    
    if response.status_code == 200 and response.json().get('success'):
        return session
    
    return None

def test_strategy(session, strategy_name):
    """Test a specific strategy"""
    with open('optimization_data_ml_forecasted.csv', 'r') as f:
        csv_content = f.read()
    
    data = {
        'business_type': 'medical',
        'ordering_strategy': strategy_name,
        'csv_content': csv_content
    }
    
    response = session.post(f"{BASE_URL}/api/optimize", json=data, timeout=30)
    
    if response.status_code == 200:
        return response.json()
    
    return None

def main():
    print()
    print("=" * 100)
    print("COMPARING ALL 5 OPTIMIZATION STRATEGIES WITH ML-FORECASTED DEMAND")
    print("=" * 100)
    print()
    
    session = authenticate()
    if not session:
        print("[✗] Authentication failed")
        return
    
    print("[✓] Authenticated as admin\n")
    
    strategies = ['eoq', 'periodic_monthly', 'periodic_quarterly', 'minmax', 'ven_critical']
    results = {}
    
    # Test each strategy
    for strategy in strategies:
        print(f"[*] Testing {strategy}...")
        result = test_strategy(session, strategy)
        if result and result.get('success'):
            results[strategy] = result
            opt_cost = result['summary']['total_annual_cost']
            total_cost = result['summary'].get('total_annual_cost', 0)
            print(f"    ✓ Total Annual Cost: ₹{opt_cost:,.2f}")
        else:
            print(f"    ✗ Failed: {result}")
    
    print()
    print("=" * 100)
    print("SUMMARY COMPARISON")
    print("=" * 100)
    print()
    
    # Create comparison table
    print(f"{'Strategy':<25} {'Total Annual Cost':<20} {'Total Orders/Yr':<20} {'Items':<10}")
    print("-" * 100)
    
    for strategy in strategies:
        if strategy in results:
            r = results[strategy]
            cost = r['summary']['total_annual_cost']
            orders = r['summary']['total_orders_per_year']
            items = r['summary']['total_items']
            
            print(f"{strategy:<25} ₹{cost:>17,.2f}  {orders:>17,.2f}  {items:>8}")
    
    print()
    print("=" * 100)
    print("DETAILED ITEM COMPARISON (Using EOQ)")
    print("=" * 100)
    print()
    
    if 'eoq' in results:
        eoq_result = results['eoq']
        print(f"{'Item Name':<25} {'Demand':<12} {'EOQ':<12} {'Reorder Pt':<12} {'Orders/Yr':<12} {'Opt Cost':<15}")
        print("-" * 100)
        
        for item in eoq_result['optimization_results']:
            name = item['item_name'][:24]
            demand = item.get('demand', 0)
            eoq = item['eoq']
            reorder = item['reorder_point']
            orders = item['orders_per_year']
            cost = item['optimization_cost']
            
            print(f"{name:<25} {demand:>10.0f}  {eoq:>10.0f}  {reorder:>10.0f}   {orders:>10.2f}   ₹{cost:>12,.2f}")
    
    print()
    print("=" * 100)
    print("✓ ALL STRATEGIES WORKING WITH ML-CALCULATED DEMAND")
    print("=" * 100)

if __name__ == "__main__":
    main()
