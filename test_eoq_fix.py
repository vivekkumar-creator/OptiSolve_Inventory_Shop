#!/usr/bin/env python3
"""
Quick test to verify EOQ now receives ML-calculated demand correctly
"""

import requests
import json
import time

BASE_URL = "http://localhost:5000"

def authenticate():
    """Authenticate and get session"""
    print("[*] Authenticating as admin...")
    
    auth_data = {
        'email': 'admin@optisol.test',
        'password': 'admin@123'
    }
    
    session = requests.Session()
    response = session.post(
        f"{BASE_URL}/api/auth/login",
        json=auth_data,
        timeout=10
    )
    
    if response.status_code == 200:
        result = response.json()
        if result.get('success'):
            print("[✓] Authentication successful!")
            return session
    
    print(f"[✗] Authentication failed: {response.text}")
    return None

def test_eoq_with_ml_data(session):
    """Test EOQ strategy with ML-forecasted data"""
    print("=" * 80)
    print("TESTING EOQ STRATEGY WITH ML-FORECASTED DEMAND")
    print("=" * 80)
    
    # Use the optimization_data_ml_forecasted.csv created by test_ml_forecasting.py
    with open('optimization_data_ml_forecasted.csv', 'r') as f:
        csv_content = f.read()
    
    data = {
        'business_type': 'medical',
        'ordering_strategy': 'eoq',
        'csv_content': csv_content
    }
    
    print("\n[*] Sending optimization request for EOQ strategy...")
    print(f"[*] CSV contains: {csv_content.count(chr(10))-1} items (excluding header)")
    print(f"[*] Strategy: EOQ")
    print()
    
    try:
        response = session.post(
            f"{BASE_URL}/api/optimize",
            json=data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            
            if result.get('success'):
                print("[✓] Optimization successful!")
                print()
                
                # Print results table
                print("OPTIMIZATION RESULTS:")
                print("-" * 120)
                print(f"{'Item Name':<25} {'Unit Cost':<12} {'Demand':<12} {'EOQ':<12} {'Orders/Yr':<12} {'Opt Cost':<15}")
                print("-" * 120)
                
                total_opt_cost = 0
                for item in result.get('optimization_results', []):
                    item_name = item.get('item_name', 'Unknown')[:24]
                    unit_cost = item.get('unit_cost', 0)
                    # The demand should now be included
                    demand = item.get('demand', item.get('annual_demand', 0))
                    eoq = item.get('eoq', item.get('order_quantity', 0))
                    orders_per_year = item.get('orders_per_year', 0)
                    opt_cost = item.get('optimization_cost', 0)
                    
                    total_opt_cost += opt_cost
                    
                    # Color code: if demand is 0, it's red, otherwise green
                    demand_status = "❌ ZERO" if demand == 0 else f"✓ {demand:.0f}"
                    eoq_status = "❌ ZERO" if eoq == 0 else f"✓ {eoq:.0f}"
                    
                    print(f"{item_name:<25} {unit_cost:>10.2f}₹  {demand_status:<12} {eoq_status:<12} {orders_per_year:>10.2f}   ₹{opt_cost:>12.2f}")
                
                print("-" * 120)
                print(f"{'TOTAL OPTIMIZATION COST':<50} ₹{total_opt_cost:>12.2f}")
                print()
                
                # Summary
                print("SUMMARY:")
                print(f"  ✓ Total items optimized: {result.get('summary', {}).get('total_items', 0)}")
                print(f"  ✓ Total annual cost: ₹{result.get('summary', {}).get('total_annual_cost', 0):.2f}")
                print(f"  ✓ Total orders/year: {result.get('summary', {}).get('total_orders_per_year', 0):.2f}")
                print(f"  ✓ Strategy used: {result.get('ordering_strategy', 'Unknown')}")
                
                # Check if EOQ is working (demand should NOT be 0)
                print()
                print("VALIDATION:")
                any_zero_demand = any(item.get('demand', item.get('annual_demand', 0)) == 0 
                                      for item in result.get('optimization_results', []))
                
                if any_zero_demand:
                    print("  ❌ ERROR: Some items still have 0 demand!")
                    print("  The fix did not work properly.")
                    return False
                else:
                    print("  ✓ SUCCESS: All items have non-zero demand!")
                    print("  ✓ EOQ fix is working correctly!")
                    return True
            else:
                print(f"[✗] Optimization failed: {result.get('error', 'Unknown error')}")
                return False
        else:
            print(f"[✗] API error: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("[✗] Could not connect to server. Is it running?")
        print(f"[*] Start the server with: python app.py")
        return False
    except Exception as e:
        print(f"[✗] Error: {str(e)}")
        return False

if __name__ == "__main__":
    print()
    print("Make sure the Flask server is running (python app.py)")
    print()
    
    # Give server time to start if just launched
    time.sleep(2)
    
    # Authenticate first
    session = authenticate()
    if not session:
        print("\n[✗] Failed to authenticate. Cannot proceed.")
        exit(1)
    
    success = test_eoq_with_ml_data(session)
    
    print()
    print("=" * 80)
    if success:
        print("✓ EOQ FIX VERIFIED - WORKING CORRECTLY")
    else:
        print("✗ EOQ FIX FAILED - NEEDS INVESTIGATION")
    print("=" * 80)
