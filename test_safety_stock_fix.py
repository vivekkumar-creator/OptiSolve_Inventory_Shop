#!/usr/bin/env python3
"""
Test that safety stock is no longer 0
Verify demand_std has minimum values
"""

import pandas as pd
from data_parser import DataProcessor
from medical_optimizer import MedicalInventoryOptimizer

def test_safety_stock_fix():
    """Test that demand_std has minimum value and safety_stock is calculated properly"""
    
    print("=" * 70)
    print("TEST: Safety Stock Fix (demand_std minimum value)")
    print("=" * 70)
    
    # Create sample inventory
    sample_data = {
        'item_id': [1, 2, 3],
        'item_name': ['Paracetamol 500mg', 'Aspirin 300mg', 'Ibuprofen 400mg'],
        'current_stock': [150, 200, 100],
        'unit_cost': [5.0, 3.0, 8.0],
        'ordering_cost': [300, 300, 300],
        'holding_cost': [0.20, 0.20, 0.20],
        'category': ['Pain Relief', 'Pain Relief', 'Pain Relief'],
        'supplier': ['PharmaCorp', 'HealthCare Inc', 'MediSupply'],
        'expiry_date': ['2024-12-31', '2024-12-31', '2024-12-31'],
        'shelf_life_days': [365, 365, 365]
    }
    
    df = pd.DataFrame(sample_data)
    print("\n1. Input Data (without demand_std column):")
    print(df[['item_name', 'current_stock']].to_string(index=False))
    
    # Process with DataProcessor
    processor = DataProcessor(df)
    df_processed = processor.prepare_for_optimization(business_type='medical')
    
    print("\n2. After DataProcessor (with estimated demands and demand_std):")
    print(df_processed[['item_name', 'demand', 'demand_std']].to_string(index=False))
    
    # Check demand_std minimum
    print("\n3. Demand Standard Deviation Analysis:")
    all_ok = True
    for idx, row in df_processed.iterrows():
        demand_std = row['demand_std']
        if demand_std < 5:
            print(f"   ✗ {row['item_name']}: demand_std = {demand_std:.2f} (TOO LOW! Should be >= 5)")
            all_ok = False
        else:
            print(f"   ✓ {row['item_name']}: demand_std = {demand_std:.2f} (OK)")
    
    # Now test safety stock calculation
    print("\n4. Safety Stock Calculation Test:")
    test_item = df_processed.iloc[0].to_dict()
    
    result = MedicalInventoryOptimizer.optimize_with_strategy(test_item, 'eoq')
    
    if result:
        safety_stock = result.get('safety_stock', 0)
        print(f"\n   Item: {test_item['item_name']}")
        print(f"   Demand: {test_item['demand']:.0f} units/year")
        print(f"   Demand Std Dev: {test_item['demand_std']:.2f}")
        print(f"   Lead Time: 3 days (medical default)")
        print(f"   Service Level: 0.99 (99%)")
        print(f"\n   ✓ Safety Stock: {safety_stock:.2f} units")
        
        if safety_stock > 0:
            print(f"   ✓ SUCCESS! Safety stock is no longer 0!")
        else:
            print(f"   ✗ FAILED! Safety stock is still 0!")
            all_ok = False
    
    # Test all items
    print("\n5. Full Optimization Results:")
    for idx, item_data in df_processed.iterrows():
        item_dict = item_data.to_dict()
        result = MedicalInventoryOptimizer.optimize_with_strategy(item_dict, 'eoq')
        ss = result.get('safety_stock', 0)
        status = "✓" if ss > 0 else "✗"
        print(f"   {status} {item_dict['item_name']}: Safety Stock = {ss:.2f}")
    
    print("\n" + "=" * 70)
    if all_ok and safety_stock > 0:
        print("✓ SAFETY STOCK FIX TEST PASSED")
        print("  - demand_std has minimum values (>= 5)")
        print("  - safety_stock is calculated correctly (> 0)")
    else:
        print("✗ SAFETY STOCK FIX TEST FAILED")
    print("=" * 70)
    
    return all_ok and safety_stock > 0

if __name__ == '__main__':
    import sys
    success = test_safety_stock_fix()
    sys.exit(0 if success else 1)
