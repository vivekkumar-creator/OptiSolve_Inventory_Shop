#!/usr/bin/env python3
"""
Integration test: Simulate full upload + optimize flow
Tests the complete flow: CSV → DataProcessor → JSON → Optimizer
"""

import json
import pandas as pd
import os
from data_parser import DataProcessor, CSVParser
from medical_optimizer import MedicalInventoryOptimizer

def test_upload_optimize_flow():
    """Test the complete flow from CSV upload to optimization"""
    
    print("=" * 70)
    print("INTEGRATION TEST: Upload + Optimize Flow")
    print("=" * 70)
    
    # Step 1: Create test inventory CSV file (simulating user upload)
    print("\n1. Creating test inventory file (simulating user upload)...")
    test_csv = {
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
        # NOTE: NO demand column - just like user upload
    }
    
    df_uploaded = pd.DataFrame(test_csv)
    import tempfile
    temp_dir = tempfile.gettempdir()
    test_csv_path = os.path.join(temp_dir, 'test_upload_integration.csv')
    df_uploaded.to_csv(test_csv_path, index=False)
    
    print("   Input CSV columns:", list(df_uploaded.columns))
    print("   Has 'demand' column?", 'demand' in df_uploaded.columns)
    print("   File saved to:", test_csv_path)
    
    # Step 2: Parse the CSV (like app.py does)
    print("\n2. Parsing CSV file...")
    parser = CSVParser(test_csv_path)
    df_parsed = parser.parse()
    print("   Parsed CSV columns:", list(df_parsed.columns))
    print("   Demand values after parsing:", df_parsed['demand'].unique())
    
    # Step 3: Process for optimization (like app.py upload endpoint does)
    print("\n3. Processing with DataProcessor (preparing for optimization)...")
    processor = DataProcessor(df_parsed)
    df_processed = processor.prepare_for_optimization(business_type='medical')
    
    # Step 4: Save to JSON (like app.py does)
    print("\n4. Saving to JSON (like uploaded files are saved)...")
    items_list = df_processed.to_dict('records')
    print(f"   First item in JSON: {items_list[0]}")
    print(f"   Demand in JSON: {items_list[0].get('demand', 'MISSING!')}")
    
    # Step 5: Load from JSON and run optimization (like /api/optimize does)
    print("\n5. Loading from JSON and running optimization...")
    print("   Simulating /api/optimize endpoint with firstTime mode...\n")
    
    all_success = True
    for idx, item in enumerate(items_list, 1):
        item_name = item.get('item_name', 'Unknown')
        demand = item.get('demand', 0)
        
        # This is what happens in /api/optimize
        result = MedicalInventoryOptimizer.optimize_with_strategy(item, 'eoq')
        
        if result:
            eoq = result.get('order_quantity', 0)
            status = "✓" if eoq > 0 else "✗"
            
            print(f"   {status} Item {idx}: {item_name}")
            print(f"      Demand: {demand:.0f} units/year")
            print(f"      EOQ: {eoq:.2f} units")
            
            if eoq == 0:
                all_success = False
                print(f"      ERROR: EOQ is zero!")
            
            print()
    
    # Summary
    print("=" * 70)
    if all_success:
        print("✓ INTEGRATION TEST PASSED")
        print("  CSV upload → DataProcessor → JSON → Optimizer flow is working!")
    else:
        print("✗ INTEGRATION TEST FAILED")
        print("  Some EOQ calculations resulted in zero!")
    print("=" * 70)
    
    return all_success

if __name__ == '__main__':
    import sys
    success = test_upload_optimize_flow()
    sys.exit(0 if success else 1)
