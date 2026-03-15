import pandas as pd
import os

print("=" * 80)
print("VALIDATING INVENTORY FILES")
print("=" * 80)

# Check inventory file
inventory_file = "medical_inventory_complete.csv"
if os.path.exists(inventory_file):
    df_inv = pd.read_csv(inventory_file)
    print(f"\n✅ File Found: {inventory_file}")
    print(f"📊 Shape: {df_inv.shape[0]} rows x {df_inv.shape[1]} columns")
    print(f"\n📋 Columns ({df_inv.shape[1]}):")
    for i, col in enumerate(df_inv.columns, 1):
        print(f"   {i:2d}. {col}")
    
    print(f"\n📈 Data Preview:")
    print(df_inv[['item_name', 'unit_cost', 'annual_demand', 'current_stock']].head(10).to_string())
    
    print(f"\n✓ Data Types:")
    print(df_inv.dtypes)
    
    print(f"\n✓ Missing Values:")
    print(df_inv.isnull().sum())
    
    print(f"\n✓ Summary Statistics:")
    print(df_inv[['unit_cost', 'annual_demand', 'current_stock']].describe())
else:
    print(f"❌ File not found: {inventory_file}")

print("\n" + "=" * 80)
print("VALIDATING SALES HISTORY FILE")
print("=" * 80)

sales_file = "medical_sales_full_year.csv"
if os.path.exists(sales_file):
    df_sales = pd.read_csv(sales_file)
    print(f"\n✅ File Found: {sales_file}")
    print(f"📊 Shape: {df_sales.shape[0]} rows x {df_sales.shape[1]} columns")
    print(f"\n📋 Columns ({df_sales.shape[1]}):")
    for i, col in enumerate(df_sales.columns, 1):
        print(f"   {i:2d}. {col}")
    
    print(f"\n📈 Data Preview:")
    print(df_sales[['invoice_id', 'transaction_date', 'medicine_name', 'quantity_sold', 'final_amount']].head(10).to_string())
    
    print(f"\n✓ Total Transactions: {len(df_sales)}")
    print(f"✓ Date Range: {df_sales['transaction_date'].min()} to {df_sales['transaction_date'].max()}")
    print(f"✓ Total Revenue: ${df_sales['final_amount'].sum():,.2f}")
    print(f"✓ Unique Medicines: {df_sales['medicine_name'].nunique()}")
    print(f"✓ Total Quantity Sold: {df_sales['quantity_sold'].sum()} units")
else:
    print(f"❌ File not found: {sales_file}")

print("\n" + "=" * 80)
print("✅ VALIDATION COMPLETE")
print("=" * 80)
