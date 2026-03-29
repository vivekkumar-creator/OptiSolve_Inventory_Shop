import pandas as pd
import random
from datetime import datetime, timedelta

# Load medical inventory
inv_medical = pd.read_csv('medical_inventory_500_fixed.csv')

# Create comprehensive inventory with ALL required columns
sample_inv = inv_medical.head(50)[['item_name', 'item_id']].copy()

# Add all required optimization columns
sample_inv['unit_cost'] = [round(random.uniform(10, 150), 2) for _ in range(len(sample_inv))]
sample_inv['current_stock'] = [random.randint(50, 300) for _ in range(len(sample_inv))]

# Supply chain parameters (from previous version)
sample_inv['lead_time'] = [random.randint(3, 14) for _ in range(len(sample_inv))]  # Days
sample_inv['ordering_cost'] = [round(random.uniform(100, 500), 2) for _ in range(len(sample_inv))]  # Cost per order
sample_inv['holding_cost_percent'] = [round(random.uniform(0.15, 0.35), 2) for _ in range(len(sample_inv))]  # 15-35% annual

# Expiry dates (6-24 months from now)
today = datetime.now()
sample_inv['expiry_date'] = [
    (today + timedelta(days=random.randint(180, 730))).strftime('%Y-%m-%d') 
    for _ in range(len(sample_inv))
]

# Service level (95-99%)
sample_inv['service_level'] = [round(random.uniform(0.95, 0.99), 2) for _ in range(len(sample_inv))]

# Save comprehensive inventory
sample_inv.to_csv('test_inventory_complete.csv', index=False)
print('[OK] Created: test_inventory_complete.csv')
print('  Items: {}'.format(len(sample_inv)))
print('  Columns: {}'.format(list(sample_inv.columns)))
print()

# Process sales data with ALL columns
sales = pd.read_csv('medical_sales_full_year_500.csv')

# Get inventory item names
items_in_inv = set(sample_inv['item_name'].unique())
print('Looking for {} items in sales data...'.format(len(items_in_inv)))

# Filter sales to matching items
sales_filtered = sales[sales['item_name'].isin(items_in_inv)].copy()

# Keep all important sales columns
sales_cols = ['date', 'item_name', 'quantity_sold', 'unit_price', 'batch_number', 'expiry_date']
available_cols = [col for col in sales_cols if col in sales_filtered.columns]
sales_filtered = sales_filtered[available_cols]

print('Found {} matching sales records'.format(len(sales_filtered)))
print('Items with sales: {}'.format(sales_filtered['item_name'].nunique()))

# If still no sales, create synthetic data
if len(sales_filtered) == 0 or sales_filtered['item_name'].nunique() < 20:
    print('\n[WARN] Creating synthetic sales data for better demand forecasting...')
    synthetic_sales = []
    
    for item_name in list(items_in_inv)[:40]:  # Use first 40 items
        # Create 60-150 sales records per item over the year for realistic demand
        num_transactions = random.randint(60, 150)
        
        for i in range(num_transactions):
            date = (datetime(2025, 1, 1) + timedelta(days=random.randint(0, 364))).strftime('%Y-%m-%d')
            
            synthetic_sales.append({
                'date': date,
                'item_name': item_name,
                'quantity_sold': random.randint(2, 15),  # 2-15 units per transaction
                'unit_price': round(random.uniform(10, 150), 2),
                'batch_number': 'BTH{}{}'.format(random.randint(100000, 999999), random.randint(1, 9)),
                'expiry_date': (datetime.now() + timedelta(days=random.randint(180, 730))).strftime('%Y-%m-%d')
            })
    
    sales_filtered = pd.DataFrame(synthetic_sales)
    print('Created {} synthetic sales records'.format(len(sales_filtered)))

# Save comprehensive sales
sales_filtered.to_csv('test_sales_complete.csv', index=False)
print('\n[OK] Created: test_sales_complete.csv')
print('  Sales records: {}'.format(len(sales_filtered)))
print('  Date range: {} to {}'.format(sales_filtered['date'].min(), sales_filtered['date'].max()))
print('  Unique items: {}'.format(sales_filtered['item_name'].nunique()))
print('  Total quantity sold: {}'.format(int(sales_filtered['quantity_sold'].sum())))
print()
print('[READY] Both files ready for optimization with complete data!')
