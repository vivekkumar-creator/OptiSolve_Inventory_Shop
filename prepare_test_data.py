import pandas as pd
import random

# Load medical inventory
inv_medical = pd.read_csv('medical_inventory_500_fixed.csv')

# Create sample inventory with required columns
sample_inv = inv_medical.head(50)[['item_name', 'item_id']].copy()

# Add required columns
sample_inv['unit_cost'] = [round(random.uniform(10, 100), 2) for _ in range(len(sample_inv))]
sample_inv['current_stock'] = [random.randint(50, 200) for _ in range(len(sample_inv))]

# Save
sample_inv.to_csv('test_inventory_sample.csv', index=False)
print('[OK] Created: test_inventory_sample.csv')
print('  Items:', len(sample_inv))
print('  Item names:', list(sample_inv['item_name'].head(3).values))
print()

# Process sales data - IMPORTANT: Keep ONLY items that are in inventory
sales = pd.read_csv('medical_sales_full_year_500.csv')

# Get inventory item names
items_in_inv = set(sample_inv['item_name'].unique())
print('Looking for', len(items_in_inv), 'items in sales data...')

# Filter sales to ONLY matching items
sales_filtered = sales[sales['item_name'].isin(items_in_inv)][['date', 'item_name', 'quantity_sold']].copy()

print('Found', len(sales_filtered), 'matching sales records')
print('Items with sales:', sales_filtered['item_name'].nunique())

# If no sales, we need to create synthetic sales data
if len(sales_filtered) == 0:
    print('\n[WARN] NO MATCHING SALES FOUND - CREATING SYNTHETIC DATA')
    #Create synthetic sales for items
    synthetic_sales = []
    for item_name in items_in_inv:
        # Create 50-100 sales records per item over the year
        num_sales = random.randint(50, 100)
        dates = pd.date_range(start='2025-01-01', end='2025-12-31', periods=num_sales)
        
        for date in dates:
            synthetic_sales.append({
                'date': date.strftime('%Y-%m-%d'),
                'item_name': item_name,
                'quantity_sold': random.randint(1, 10)
            })
    
    sales_filtered = pd.DataFrame(synthetic_sales)
    print('Created', len(sales_filtered), 'synthetic sales records')

# Save
sales_filtered.to_csv('test_sales_sample.csv', index=False)
print('\n[OK] Created: test_sales_sample.csv')
print('  Sales records:', len(sales_filtered))
print('  Date range:', sales_filtered["date"].min(), 'to', sales_filtered["date"].max())
print('  Unique items:', sales_filtered["item_name"].nunique())

