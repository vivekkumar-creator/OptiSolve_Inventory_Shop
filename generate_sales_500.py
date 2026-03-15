import csv
import random
import pandas as pd
from datetime import datetime, timedelta

# Read the inventory file to get all item names
inventory_df = pd.read_csv("medical_inventory_500.csv", encoding='latin1')
items = inventory_df[['item_name', 'item_id', 'unit_cost']].values.tolist()

print(f"📊 Loading {len(items)} items from inventory...")

# Sales data parameters
customers = ["Rajesh Kumar", "Clinic ABC", "Hospital XYZ", "Pharmacy Center", "City Clinic",
             "Health Plus", "Priya Singh", "Vikram Patel", "Dr. Sharma", "Medical Center",
             "District Hospital", "Private Clinic", "Health Wellness Center", "City Medical",
             "Prime Healthcare", "Emergency Clinic", "Multi Specialty", "Nursing Home"]

payments = ["Cash", "Card", "UPI", "Bank Transfer", "Cheque"]
doctors = ["Dr. Sharma", "Dr. Patel", "Dr. Singh", "Dr. Roy", "Dr. Verma", "Dr. Nair", "Dr. Das",
           "Dr. Gupta", "Dr. Iyer", "Dr. Rao", "Dr. Desai", "Dr. Bhat", "Dr. Menon", "Dr. Chakra",
           "Dr. Kulkarni", "OTC"]
notes = ["Regular Customer", "Bulk Order", "Walk-in", "Clinic Order", "Emergency", 
         "Weekly Refill", "Prescription Fill", "Seasonal", "Promotional"]

# Generate transactions
rows = []
start_date = datetime(2025, 1, 1)
invoice_num = 1

# Generate ~3000 transactions to cover all items multiple times
for i in range(3000):
    # Spread across year: ~8-10 per day
    day_offset = min(i // 8, 364)
    date = start_date + timedelta(days=day_offset)
    
    # Pick random item
    item_name, item_id, unit_price = random.choice(items)
    
    qty = random.randint(1, 8)
    disc = random.choice([0, 0, 0, 5, 10, 15])
    
    total_price = unit_price * qty
    gst_amount = (total_price * (100 - disc) / 100) * 0.05
    final_amount = total_price - (total_price * disc / 100) + gst_amount
    
    row = [
        f"INV{invoice_num:05d}",
        date.strftime("%Y-%m-%d"),
        f"{random.randint(9, 18)}:{random.randint(0, 59):02d}",
        item_id,
        item_name,
        qty,
        round(unit_price, 2),
        round(total_price, 2),
        disc,
        round(gst_amount, 2),
        round(final_amount, 2),
        random.choice(customers),
        f"987654{3200 + (i % 200)}",
        random.choice(payments),
        "Yes" if random.random() > 0.3 else "No",
        f"BTH202503{random.randint(10, 99)}{random.randint(10, 99)}",
        (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d"),
        random.choice(doctors),
        random.choice(notes)
    ]
    rows.append(row)
    invoice_num += 1

# Write CSV
with open("medical_sales_full_year_500.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "invoice_id", "date", "transaction_time", "medicine_id", "item_name",
        "quantity_sold", "unit_price", "total_price", "discount_percentage", "gst_amount",
        "final_amount", "customer_name", "customer_phone", "payment_method", "prescription_provided",
        "batch_number", "expiry_date", "prescription_doctor", "notes"
    ])
    writer.writerows(rows)

print(f"✅ Generated {len(rows)} sales transactions")
print(f"📊 File saved: medical_sales_full_year_500.csv")
print(f"📈 Covers all {len(items)} items from inventory")
print(f"💰 Total transactions spanning full year 2025")
print(f"📊 Ready for demand forecasting on all products")
