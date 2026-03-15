import csv
import random
from datetime import datetime, timedelta

# Base medicines with their variations
medicines_base = [
    # Paracetamol variations
    {"generic": "Paracetamol", "category": "Analgesic/Antipyretic", "bases": [
        ("Calpol", "500mg Tablet", 2.50, 2.00, 650, 730),
        ("Dolo", "650mg Tablet", 2.80, 2.20, 600, 730),
        ("Tylenol", "500mg Tablet", 3.00, 2.40, 550, 730),
        ("Paracip", "500mg Tablet", 2.30, 1.80, 700, 730),
        ("Paracetamol", "250mg Pediatric Syrup", 1.50, 1.20, 800, 365),
    ]},
    # Antibiotics
    {"generic": "Amoxicillin", "category": "Antibiotic", "bases": [
        ("Augmentin", "250mg Capsule", 5.75, 4.50, 480, 545),
        ("Amoxicillin", "500mg Tablet", 4.50, 3.60, 520, 545),
        ("Moxclav", "625mg Tablet", 6.00, 4.80, 450, 545),
        ("Amoxicillin", "125mg Syrup", 2.50, 2.00, 600, 365),
    ]},
    # Ibuprofen variations
    {"generic": "Ibuprofen", "category": "Analgesic", "bases": [
        ("Brufen", "400mg Tablet", 4.25, 3.30, 420, 730),
        ("Combiflam", "400mg+325mg Tablet", 5.50, 4.40, 380, 730),
        ("Ibugesic", "400mg Capsule", 4.00, 3.20, 450, 730),
        ("Ibugesic Plus", "400mg+325mg Tablet", 5.25, 4.20, 400, 730),
    ]},
    # Metformin variations
    {"generic": "Metformin", "category": "Antidiabetic", "bases": [
        ("Glycomet", "500mg Tablet", 1.80, 1.40, 1200, 730),
        ("Metformin", "750mg Tablet", 2.00, 1.60, 1100, 730),
        ("Glucophage", "500mg Tablet", 2.50, 2.00, 900, 730),
        ("Metformin", "1000mg Tablet", 2.30, 1.84, 1000, 730),
    ]},
    # Omeprazole variations
    {"generic": "Omeprazole", "category": "Gastric Protection", "bases": [
        ("Omez", "20mg Capsule", 3.50, 2.80, 680, 730),
        ("Prilosec", "20mg Tablet", 4.00, 3.20, 620, 730),
        ("Omeprazole", "20mg Capsule", 3.20, 2.56, 700, 730),
        ("Pan", "20mg Tablet", 3.00, 2.40, 750, 730),
    ]},
    # Vitamins
    {"generic": "Vitamin B Complex", "category": "Vitamin Supplement", "bases": [
        ("Becosules", "Capsule", 5.50, 4.40, 400, 365),
        ("Neurobion", "Tablet", 6.00, 4.80, 350, 365),
        ("Revital", "Tablet", 5.00, 4.00, 450, 365),
    ]},
    # Cough medicines
    {"generic": "Cough Suppressant", "category": "Cough Medicine", "bases": [
        ("Benadryl DM", "Syrup", 8.50, 6.80, 220, 180),
        ("Corex DX", "Cough Syrup", 7.50, 6.00, 300, 180),
        ("Ascoril", "Cough Syrup", 9.00, 7.20, 200, 180),
        ("Tusq", "Cough Syrup", 8.00, 6.40, 250, 180),
    ]},
    # Antibiotics ointments
    {"generic": "Topical Antibiotic", "category": "Topical", "bases": [
        ("Neosporin", "Ointment", 5.50, 4.30, 115, 730),
        ("Soframycin", "Ointment", 6.00, 4.80, 100, 730),
        ("Polymyxin", "Ointment", 5.00, 4.00, 130, 730),
    ]},
    # Pain relief
    {"generic": "Pain Relief", "category": "Topical Analgesic", "bases": [
        ("Volini", "Gel", 9.50, 7.60, 180, 730),
        ("Moov", "Gel", 8.50, 6.80, 200, 730),
        ("Iodex", "Gel", 7.50, 6.00, 220, 730),
    ]},
    # Antacids
    {"generic": "Antacid", "category": "Digestive", "bases": [
        ("Gelusil", "Tablet", 3.80, 3.00, 350, 545),
        ("Digene", "Tablet", 3.50, 2.80, 380, 545),
        ("Eno", "Powder", 2.50, 2.00, 500, 545),
        ("Ranitac", "Tablet", 4.00, 3.20, 320, 545),
    ]},
    # Antiseptics
    {"generic": "Antiseptic", "category": "Disinfectant", "bases": [
        ("Savlon", "Liquid", 6.80, 5.40, 125, 545),
        ("Dettol", "Liquid", 7.00, 5.60, 110, 545),
        ("Hexisol", "Solution", 6.50, 5.20, 140, 545),
    ]},
    # Diabetes management
    {"generic": "Diabetes Care", "category": "Diagnostic", "bases": [
        ("AccuChek", "Test Strips", 28.00, 22.40, 85, 365),
        ("OneTouch", "Test Strips", 30.00, 24.00, 75, 365),
        ("Contour", "Test Strips", 25.00, 20.00, 95, 365),
    ]},
    # Bandages
    {"generic": "Bandage", "category": "First Aid", "bases": [
        ("3M Sterile", "Bandage 10x10", 4.25, 3.40, 200, 1095),
        ("Johnson", "Bandage 10x10", 4.00, 3.20, 220, 1095),
        ("Elastoplast", "Bandage 10x5", 3.50, 2.80, 250, 1095),
    ]},
]

# Manufacturers
manufacturers = ["Cipla", "GSK", "Ranbaxy", "Novartis", "Abbott", "Merck", "Pfizer", 
                 "Glaxo", "Mylan", "Lupin", "Sun Pharma", "Astra", "Akorn", "Bayer"]

suppliers = ["Pharma Supplier A", "Global Pharma", "Premium Pharma", "Local Distributor",
             "Medical Supplies Inc", "Pharma Wholesale", "Direct Supplier"]

# Generate 500+ items
items = []
item_id = 1

for med_group in medicines_base:
    for brand, form, unit_cost, supply_price, base_stock, shelf_life in med_group["bases"]:
        # Generate 10-15 variations per medicine brand
        num_variations = random.randint(10, 15)
        
        for var in range(num_variations):
            # Add variations like different pack sizes, batches
            pack_sizes = ["Strip of 10", "Strip of 15", "Pack of 20", "Blister Pack", "Bottle"]
            strength_variations = [
                f"{random.randint(250, 1000)}mg",
                f"{random.randint(50, 500)}mg",
                f"{random.choice([5, 10, 15, 20])}ml",
                f"{random.choice([1, 2, 5, 10])} units"
            ]
            
            item_name = f"{brand} {random.choice(strength_variations)} {random.choice(pack_sizes)}"
            
            # Vary stock levels
            current_stock = max(int(base_stock * random.uniform(0.5, 1.5)), 10)
            reorder_level = max(int(current_stock * 0.3), 5)
            max_stock = int(current_stock * 2)
            
            # Vary costs slightly
            unit_cost_var = unit_cost * random.uniform(0.85, 1.15)
            supply_price_var = supply_price * random.uniform(0.85, 1.15)
            annual_demand = int(base_stock * random.uniform(1.5, 3.5))
            
            item = [
                item_name,
                f"MED{item_id:04d}",
                med_group["generic"],
                random.choice(strength_variations),
                random.choice(["Tablet", "Capsule", "Liquid", "Ointment", "Injection", "Strip"]),
                med_group["category"],
                random.choice(manufacturers),
                round(unit_cost_var, 2),
                round(supply_price_var, 2),
                current_stock,
                reorder_level,
                max_stock,
                shelf_life,
                (datetime.now() + timedelta(days=shelf_life)).strftime("%Y-%m-%d"),
                annual_demand,
                random.choice(suppliers),
                5,  # GST percentage
                f"BTH{datetime.now().strftime('%Y%m')}{random.randint(10000, 99999)}",
                random.choice(["Room Temperature", "-2 to 8°C", "Cool Place"]),
                random.choice(["Dry Place", "Refrigerated", "Away from Light"]),
                random.randint(3, 14),  # lead time
                random.choice([90, 95, 98]),  # service level
                random.randint(10, 25),  # holding cost
                random.randint(30, 100),  # ordering cost
                round(random.uniform(0.5, 5), 2)  # wastage rate
            ]
            
            items.append(item)
            item_id += 1

# Write to CSV
with open("medical_inventory_500.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "item_name", "item_id", "generic_name", "strength", "form", "category", "manufacturer",
        "unit_cost", "supply_price", "current_stock", "reorder_level", "max_stock",
        "shelf_life_days", "expiry_date", "annual_demand", "supplier", "gst_percentage",
        "batch_number", "storage_temp", "storage_condition", "lead_time_days", "service_level",
        "holding_cost_percentage", "ordering_cost", "wastage_rate"
    ])
    writer.writerows(items)

print(f"✅ Generated {len(items)} medical inventory items")
print(f"📊 File saved: medical_inventory_500.csv")
print(f"💊 Products range from basic pain relief to complex diagnostic equipment")
print(f"🏭 Multiple brands, pack sizes, and strengths for realism")
