#!/usr/bin/env python3
"""
Test that demand estimation works correctly in the data processor
for uploaded inventory without demand data
"""

import pandas as pd
import sys
from data_parser import DataProcessor
from medical_optimizer import MedicalInventoryOptimizer

def test_demand_estimation():
    """Test that DataProcessor properly estimates demand for zero values"""
    
    print("=" * 60)
    print("TEST: Demand Estimation in Data Processor")
    print("=" * 60)
    
    # Create sample inventory data WITHOUT demand column (like uploaded CSV)
    sample_data = {
        'item_id': [1, 2, 3, 4, 5],
        'item_name': ['Paracetamol 500mg', 'Aspirin 300mg', 'Ibuprofen 400mg', 
                      'Amoxicillin 500mg', 'Metformin 500mg'],
        'current_stock': [150, 200, 100, 300, 250],
        'unit_cost': [5.0, 3.0, 8.0, 10.0, 4.0],
        'ordering_cost': [300, 300, 300, 300, 300],
        'holding_cost': [0.20, 0.20, 0.20, 0.20, 0.20],
        'category': ['Pain Relief', 'Pain Relief', 'Pain Relief', 'Antibiotic', 'Diabetes'],
        'supplier': ['PharmaCorp', 'HealthCare Inc', 'MediSupply', 'PharmaCorp', 'HealthCare Inc'],
        'expiry_date': ['2024-12-31'] * 5,
        'shelf_life_days': [365] * 5
        # NOTE: No 'demand' column!
    }
    
    df = pd.DataFrame(sample_data)
    print("\n1. Input DataFrame (without demand column):")
    print(df[['item_name', 'current_stock']].to_string(index=False))
    
    # Process data (this should estimate demand)
    print("\n2. Processing with DataProcessor.prepare_for_optimization('medical')...")
    processor = DataProcessor(df)
    df_processed = processor.prepare_for_optimization(business_type='medical')
    
    print("\n3. Output DataFrame (with estimated demand):")
    print(df_processed[['item_name', 'current_stock', 'demand', 'ordering_cost', 'holding_cost']].to_string(index=False))
    
    # Verify demand values
    print("\n4. Demand Estimation Verification:")
    all_ok = True
    for idx, row in df_processed.iterrows():
        item_name = row['item_name']
        stock = row['current_stock']
        demand = row['demand']
        expected_demand = stock * 8  # 8x turnover for medical
        
        status = "✓" if abs(demand - expected_demand) < 1 else "✗"
        print(f"  {status} {item_name}: stock={stock} → demand={demand:.0f} (expected {expected_demand:.0f})")
        
        if demand == 0 or pd.isna(demand):
            all_ok = False
            print(f"     ERROR: Demand is zero or NaN!")
    
    # Now test optimization with estimated demand
    print("\n5. Testing EOQ Calculation with Estimated Demand:")
    
    test_item = df_processed.iloc[0].to_dict()
    print(f"\n   Item: {test_item['item_name']}")
    print(f"   Stock: {test_item['current_stock']}")
    print(f"   Demand: {test_item['demand']}")
    print(f"   Unit Cost: ${test_item['unit_cost']}")
    
    result = MedicalInventoryOptimizer.optimize_with_strategy(test_item, 'eoq')
    
    if result:
        eoq = result.get('order_quantity', 0)
        reorder_pt = result.get('reorder_point', 0)
        safety_stock = result.get('safety_stock', 0)
        
        print(f"\n   EOQ Calculation Result:")
        print(f"   - Order Quantity: {eoq:.2f}")
        print(f"   - Reorder Point: {reorder_pt:.2f}")
        print(f"   - Safety Stock: {safety_stock:.2f}")
        
        if eoq > 0:
            print(f"\n   ✓ EOQ > 0: SUCCESS! Demand estimation is working!")
        else:
            print(f"\n   ✗ EOQ = 0: FAILED! Demand is still zero!")
            all_ok = False
    
    print("\n" + "=" * 60)
    if all_ok:
        print("✓ ALL TESTS PASSED: Demand estimation fix is working!")
    else:
        print("✗ TESTS FAILED: There are still issues!")
    print("=" * 60)
    
    return all_ok

if __name__ == '__main__':
    success = test_demand_estimation()
    sys.exit(0 if success else 1)
