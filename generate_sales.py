import csv
import random
from datetime import datetime, timedelta

medicines = [
    ("MED001", "Paracetamol", 2.50, "2027-03-13"),
    ("MED002", "Amoxicillin", 5.75, "2027-02-15"),
    ("MED003", "Ibuprofen", 4.25, "2027-03-13"),
    ("MED004", "Metformin", 1.80, "2027-03-13"),
    ("MED005", "Omeprazole", 3.50, "2027-03-13"),
    ("MED006", "Atorvastatin", 8.50, "2027-03-13"),
    ("MED007", "Aspirin", 1.50, "2027-03-13"),
    ("MED008", "Vitamin C", 3.25, "2027-03-13"),
    ("MED009", "Multivitamin", 7.25, "2027-03-13"),
    ("MED010", "Cough Syrup", 8.50, "2026-09-13"),
    ("MED011", "Antibiotic Ointment", 5.50, "2027-03-13"),
    ("MED012", "Pain Relief Gel", 9.50, "2027-03-13"),
    ("MED013", "Antacid Tablets", 3.80, "2027-02-15"),
    ("MED014", "Antiseptic Liquid", 6.80, "2027-02-15"),
    ("MED015", "Insulin Injection", 45.00, "2026-06-13"),
    ("MED016", "Diabetes Test Strips", 28.00, "2027-03-13"),
    ("MED017", "Bandages Sterile", 4.25, "2028-03-13"),
    ("MED018", "Thermometer Digital", 12.50, "2029-03-13"),
    ("MED019", "Blood Pressure Monitor", 85.00, "2030-03-13"),
    ("MED020", "First Aid Kit", 22.50, "2029-03-13"),
    ("MED021", "Syrup for Cough", 7.50, "2026-09-13"),
    ("MED022", "Eye Drops", 15.00, "2027-03-13"),
    ("MED023", "Muscle Relaxant", 6.75, "2027-03-13"),
    ("MED024", "Allergy Tablet", 4.50, "2027-03-13"),
    ("MED025", "Sleeping Pill", 8.75, "2027-03-13"),
]

customers = ["Rajesh Kumar", "Clinic ABC", "Hospital XYZ", "Pharmacy Center", "City Clinic",
             "Health Plus", "Priya Singh", "Vikram Patel", "Dr. Sharma", "Medical Center"]
payments = ["Cash", "Card", "UPI", "Bank Transfer"]
doctors = ["Dr. Sharma", "Dr. Patel", "Dr. Singh", "Dr. Roy", "Dr. Verma", "Dr. Nair", "Dr. Das", "OTC"]
notes = ["Regular Customer", "Bulk Order", "Walk-in", "Clinic Order", "Emergency", "Weekly Refill", "Prescription Fill"]

rows = []
start = datetime(2025, 1, 1)

# Generate 1050 transactions
for i in range(1050):
    # Spread across year: 3 transactions per day average
    day_offset = i // 3
    if day_offset > 364:
        day_offset = 364
    
    date = start + timedelta(days=day_offset)
    med = medicines[i % 25]
    qty = random.randint(1, 6)
    disc = random.choice([0, 0, 0, 5, 10, 15])
    
    price = med[2]
    total = price * qty
    gst_amount = (total * (100 - disc) / 100) * 0.05
    final = total - (total * disc / 100) + gst_amount
    
    row = [
        f"INV{i+1:04d}",
        date.strftime("%Y-%m-%d"),
        f"{random.randint(9, 18)}:{random.randint(0, 59):02d}",
        med[0],
        med[1],
        qty,
        price,
        round(total, 2),
        disc,
        round(gst_amount, 2),
        round(final, 2),
        random.choice(customers),
        f"987654{3200 + (i % 200)}",
        random.choice(payments),
        "Yes" if random.random() > 0.3 else "No",
        f"BTH202503{random.randint(10, 99)}{random.randint(10, 99)}",
        med[3],
        random.choice(doctors),
        random.choice(notes)
    ]
    rows.append(row)

# Write CSV
with open("medical_sales_full_year.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "invoice_id", "transaction_date", "transaction_time", "medicine_id", "medicine_name",
        "quantity_sold", "unit_price", "total_price", "discount_percentage", "gst_amount",
        "final_amount", "customer_name", "customer_phone", "payment_method", "prescription_provided",
        "batch_number", "expiry_date", "prescription_doctor", "notes"
    ])
    writer.writerows(rows)

print(f"✅ Successfully generated 1050 transactions")
print(f"📊 File saved: medical_sales_full_year.csv")
print(f"📈 Date range: 2025-01-01 to 2025-12-31")
print(f"💊 Medicines: 25 different products")
print(f"🏥 Customers: Mix of individuals and clinics")
