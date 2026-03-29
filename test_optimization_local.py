#!/usr/bin/env python
"""
Test the optimization flow locally to debug EOQ calculation issues
"""

import csv
import json
from medical_optimizer import MedicalInventoryOptimizer

def _safe_num(value, default=0.0, min_value=None):
    try:
        if value is None:
            return default
        if isinstance(value, str) and value.strip() == '':
            return default
        number = float(value)
        if not math.isfinite(number):
            return default
        if min_value is not None and number < min_value:
            return default
        return number
    except Exception:
        return default

def _estimate_demand(item, business_type='medical'):
    """
    Intelligently estimate demand based on available data and business type.
    Uses current stock as proxy if no forecast available.
    """
    turnover_rates = {
        'textile': 4,
        'medical': 8,
        'restaurant': 24,
        'retail': 12,
        'general': 6
    }
    
    current_stock = float(item.get('current_stock', 0))
    turnover = turnover_rates.get(business_type, 6)
    
    if current_stock > 0:
        estimated_demand = current_stock * turnover
        return max(estimated_demand, 10)
    
    defaults = {
        'textile': 300,
        'medical': 150,
        'restaurant': 400,
        'retail': 200,
        'general': 100
    }
    return defaults.get(business_type, 100)


# Read test inventory file
print("\n" + "="*80)
print("TESTING OPTIMIZATION FLOW")
print("="*80)

with open('test_inventory_500.csv', 'r') as f:
    reader = csv.DictReader(f)
    items_raw = list(reader)

print(f"\n✓ Loaded {len(items_raw)} items from test_inventory_500.csv")
print(f"✓ Columns: {list(items_raw[0].keys())}")

# Process items with demand estimation
business_type = 'medical'
items_data = []

for item in items_raw[:10]:  # Test first 10 items
    item['current_stock'] = float(item.get('current_stock', 0))
    item['unit_cost'] = float(item.get('unit_cost', 0))
    item['ordering_cost'] = float(item.get('ordering_cost', 50))
    item['holding_cost'] = float(item.get('holding_cost', 0.2))
    
    # Apply demand estimation
    item['demand'] = _estimate_demand(item, business_type)
    item['demand_std'] = max(item['demand'] * 0.2, 1)
    
    items_data.append(item)

print(f"\n✓ Estimated demand for {len(items_data)} items")
print("\nSample items with demand estimates:")
print("-" * 100)
print(f"{'Item Name':<25} | {'Stock':>8} | {'Demand':>10} | {'Unit Cost':>10} | {'Ord Cost':>10} | {'Hold Cost':>10}")
print("-" * 100)

for item in items_data[:5]:
    print(f"{item['item_name'][:24]:<25} | {item['current_stock']:>8.0f} | {item['demand']:>10.1f} | ${item['unit_cost']:>9.2f} | ${item['ordering_cost']:>9.2f} | ${item['holding_cost']:>9.2f}")

print("\n" + "="*80)
print("RUNNING OPTIMIZATION")
print("="*80)

# Run optimization on first item
test_item = items_data[0]
print(f"\nOptimizing: {test_item['item_name']}")
print(f"  Current Stock: {test_item['current_stock']}")
print(f"  Estimated Demand: {test_item['demand']}")
print(f"  Unit Cost: ${test_item['unit_cost']}")
print(f"  Ordering Cost: ${test_item['ordering_cost']}")
print(f"  Holding Cost: ${test_item['holding_cost']}")

try:
    result = MedicalInventoryOptimizer.optimize_with_strategy(test_item, 'eoq')
    
    print(f"\n✓ Optimization Result:")
    print(f"  EOQ (Order Quantity): {result['order_quantity']}")
    print(f"  Reorder Point: {result['reorder_point']}")
    print(f"  Safety Stock: {result['safety_stock']}")
    print(f"  Orders/Year: {result['orders_per_year']}")
    print(f"  Total Annual Cost: ${result['total_annual_cost']}")
    
    if result['order_quantity'] == 0:
        print("\n❌ WARNING: EOQ is still 0! Checking why...")
        print(f"  Formula: EOQ = sqrt((2 * D * K) / h)")
        print(f"  Where: D={test_item['demand']}, K={test_item['ordering_cost']}, h={test_item['holding_cost']}")
        import math
        eoq_calc = math.sqrt((2 * test_item['demand'] * test_item['ordering_cost']) / test_item['holding_cost'])
        print(f"  Manual calc: sqrt((2 * {test_item['demand']} * {test_item['ordering_cost']}) / {test_item['holding_cost']}) = {eoq_calc}")
    else:
        print("\n✓ EOQ calculation successful!")
        
except Exception as e:
    print(f"\n❌ ERROR during optimization: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*80)
print("BATCH OPTIMIZATION TEST (first 10 items)")
print("="*80)

results = []
zero_eoq_count = 0

for idx, item in enumerate(items_data):
    try:
        result = MedicalInventoryOptimizer.optimize_with_strategy(item, 'eoq')
        results.append(result)
        
        if result['order_quantity'] == 0:
            zero_eoq_count += 1
    except Exception as e:
        print(f"Error optimizing {item['item_name']}: {e}")

print(f"\n✓ Optimized {len(results)} items")
print(f"❌ Items with zero EOQ: {zero_eoq_count}")

if results:
    print("\nResults Summary:")
    print("-" * 120)
    print(f"{'Item Name':<25} | {'Current':>8} | {'Demand':>10} | {'EOQ':>10} | {'ROP':>10} | {'SS':>10} | {'Cost':>12}")
    print("-" * 120)
    
    for item, result in zip(items_data, results):
        print(f"{item['item_name'][:24]:<25} | {item['current_stock']:>8.0f} | {item['demand']:>10.1f} | {result['order_quantity']:>10.1f} | {result['reorder_point']:>10.1f} | {result['safety_stock']:>10.1f} | ${result['total_annual_cost']:>11.2f}")

print("\n" + "="*80)
if zero_eoq_count > 0:
    print("❌ ISSUE FOUND: EOQ values are zero")
    print("Debugging required in medical_optimizer.py")
else:
    print("✓ TEST PASSED: All EOQ values calculated correctly")
print("="*80 + "\n")
