"""
Generate realistic sales history for medical store testing
Includes seasonal patterns, trends, and random variations
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Set random seed for reproducibility
np.random.seed(42)

# Medical items with base daily sales
items = [
    {'name': 'Paracetamol 500mg', 'base_daily': 3.3, 'seasonality_factor': 1.5, 'price': 3.50},
    {'name': 'Crocin Pain Relief', 'base_daily': 2.6, 'seasonality_factor': 1.4, 'price': 4.20},
    {'name': 'Amoxicillin 500mg', 'base_daily': 2.0, 'seasonality_factor': 1.8, 'price': 12.50},
    {'name': 'Azithromycin 500mg', 'base_daily': 1.3, 'seasonality_factor': 1.6, 'price': 18.00},
    {'name': 'Cetirizine 10mg', 'base_daily': 4.0, 'seasonality_factor': 2.0, 'price': 2.80},
    {'name': 'Ibuprofen 400mg', 'base_daily': 2.3, 'seasonality_factor': 1.3, 'price': 5.50},
    {'name': 'Omeprazole 20mg', 'base_daily': 1.6, 'seasonality_factor': 1.1, 'price': 8.20},
    {'name': 'Metformin 500mg', 'base_daily': 4.9, 'seasonality_factor': 1.0, 'price': 3.20},
    {'name': 'Vitamin C Tablets', 'base_daily': 2.6, 'seasonality_factor': 1.5, 'price': 6.50},
    {'name': 'Cotton Bandage', 'base_daily': 1.0, 'seasonality_factor': 1.2, 'price': 15.00},
    {'name': 'Hand Sanitizer 500ml', 'base_daily': 3.3, 'seasonality_factor': 1.3, 'price': 45.00},
    {'name': 'Face Masks (Box of 50)', 'base_daily': 1.3, 'seasonality_factor': 1.4, 'price': 120.00},
    {'name': 'Digital Thermometer', 'base_daily': 0.33, 'seasonality_factor': 1.6, 'price': 250.00},
    {'name': 'Blood Pressure Monitor', 'base_daily': 0.16, 'seasonality_factor': 1.1, 'price': 1200.00},
    {'name': 'Glucose Test Strips (50)', 'base_daily': 0.66, 'seasonality_factor': 1.0, 'price': 380.00}
]

# Generate 12 months of sales history
start_date = datetime(2025, 1, 29)
end_date = datetime(2026, 1, 28)

sales_data = []

# Generate daily sales for each item
current_date = start_date
while current_date <= end_date:
    
    # Seasonal factors
    month = current_date.month
    
    # Monsoon season (June-September): Cold/flu medicines spike
    monsoon_boost = 1.4 if month in [6, 7, 8, 9] else 1.0
    
    # Winter season (November-February): Overall increase
    winter_boost = 1.3 if month in [11, 12, 1, 2] else 1.0
    
    # Festival season (October-November): Slight increase
    festival_boost = 1.15 if month in [10, 11] else 1.0
    
    # Weekend factor (slightly lower sales)
    weekend_factor = 0.85 if current_date.weekday() in [5, 6] else 1.0
    
    for item in items:
        # Base demand
        base = item['base_daily']
        
        # Apply seasonal factors
        seasonal_demand = base * monsoon_boost * winter_boost * festival_boost * weekend_factor
        
        # Item-specific seasonality (cold/flu meds more affected)
        if item['seasonality_factor'] > 1.5:
            seasonal_demand *= 1.0 + (item['seasonality_factor'] - 1.0) * (monsoon_boost - 1.0)
        
        # Add random variation (±30%)
        random_factor = np.random.uniform(0.7, 1.3)
        daily_sales = max(0, seasonal_demand * random_factor)
        
        # Round to integer (can't sell 2.3 tablets)
        quantity = int(np.round(daily_sales))
        
        # Add occasional spikes (promotions, epidemics, etc.)
        if np.random.random() < 0.05:  # 5% chance of spike
            quantity = int(quantity * np.random.uniform(2, 4))
        
        # Add zero sales days occasionally for slow-moving items
        if item['base_daily'] < 1 and np.random.random() < 0.3:
            quantity = 0
        
        if quantity > 0:  # Only record if there were sales
            sales_data.append({
                'date': current_date.strftime('%Y-%m-%d'),
                'item_name': item['name'],
                'quantity_sold': quantity,
                'unit_price': item['price'],
                'total_amount': round(quantity * item['price'], 2)
            })
    
    current_date += timedelta(days=1)

# Create DataFrame
df_sales = pd.DataFrame(sales_data)

# Add some summary statistics
print("=" * 60)
print("SALES HISTORY GENERATED - 12 MONTHS DATA")
print("=" * 60)
print(f"Date Range: {df_sales['date'].min()} to {df_sales['date'].max()}")
print(f"Total Transactions: {len(df_sales):,}")
print(f"Total Revenue: ₹{df_sales['total_amount'].sum():,.2f}")
print(f"\nItems: {df_sales['item_name'].nunique()}")
print(f"Average Daily Transactions: {len(df_sales) / 365:.1f}")
print("\nTop 5 Revenue Generators:")
print(df_sales.groupby('item_name')['total_amount'].sum().sort_values(ascending=False).head())
print("\nTop 5 Best Sellers (Quantity):")
print(df_sales.groupby('item_name')['quantity_sold'].sum().sort_values(ascending=False).head())

# Save to CSV
output_file = 'c:/Users/NNZRRI9/OneDrive - Deere & Co/Documents/Factory Projects/Inventory Shop/data/sales_history_12months.csv'
df_sales.to_csv(output_file, index=False)

print(f"\n✅ Sales history saved to: {output_file}")
print("=" * 60)
