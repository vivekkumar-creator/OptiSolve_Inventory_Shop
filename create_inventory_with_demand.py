#!/usr/bin/env python3
"""
Create test inventory with pre-calculated demand values
This bypasses the forecasting issue by including demand in the CSV
"""
import pandas as pd
import sys
sys.path.insert(0, r"c:\Users\Vivek\Documents\Workspace\OptiSolve_Inventory_Shop")

from forecaster import DemandForecaster

# Load the sales data
print("[1] Loading sales data for forecasting...")
df_sales = pd.read_csv('test_sales_complete.csv')
df_sales['date'] = pd.to_datetime(df_sales['date'])

# Calculate forecasts
print("[2] Calculating demand forecasts...")
forecaster = DemandForecaster(df_sales)
forecasts = forecaster.forecast_all_items(method='simple')

# Create forecast lookup
forecast_dict = {row['item_name']: {
    'demand': row['annual_demand_forecast'],
    'demand_std': row.get('demand_std', row['annual_demand_forecast'] * 0.2)
} for _, row in forecasts.iterrows()}

print(f"[3] Forecasted {len(forecast_dict)} items")
print("\nSample forecasts:")
for i, (item, values) in enumerate(list(forecast_dict.items())[:5]):
    print(f"  {item}: {values['demand']:.2f}")

# Load inventory and add demand
print("\n[4] Creating inventory with demand...")
df_inv = pd.read_csv('test_inventory_complete.csv')

# Add demand and demand_std to inventory
df_inv['demand'] = df_inv['item_name'].map(lambda x: forecast_dict.get(x, {}).get('demand', 0))
df_inv['demand_std'] = df_inv['item_name'].map(lambda x: forecast_dict.get(x, {}).get('demand_std', 0))

# Save as new file
output_file = 'test_inventory_with_demand.csv'
df_inv.to_csv(output_file, index=False)

print(f"[5] Created: {output_file}")
print(f"   Items: {len(df_inv)}")
print(f"   Columns: {df_inv.columns.tolist()}")
print()

print("Sample items with demand:")
print(df_inv[['item_name', 'unit_cost', 'lead_time', 'ordering_cost', 'demand', 'demand_std']].head(10).to_string())
print()

# Verify all items have demand
no_demand = df_inv[df_inv['demand'] == 0]
print(f"\nItems with demand=0: {len(no_demand)}")
if len(no_demand) > 0:
    print("Items without demand:")
    for idx, row in no_demand.iterrows():
        print(f"  - {row['item_name']}")
