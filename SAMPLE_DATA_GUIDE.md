# 📊 Sample Data Files - Usage Guide

## Available Sample Files

### 1️⃣ **sample_medical_with_prices.csv** (For Initial Setup)
**Use this for**: First-time Import & Optimize

**Contains**: 15 medical items with realistic Indian prices
- Item names (common medicines)
- Annual demand
- Unit cost in ₹ (3.20 to 1200)
- Current stock levels
- Shelf life days

**Example Prices**:
- Paracetamol 500mg: ₹3.50 cost, ₹5 selling price
- Amoxicillin 500mg: ₹12.50 cost, ₹18 selling price
- Digital Thermometer: ₹250 cost, ₹350 selling price
- Blood Pressure Monitor: ₹1200 cost, ₹1500 selling price

**How to use**:
1. Go to http://localhost:5000
2. Select "Medical Store"
3. Upload this file
4. Click "Optimize"
5. Click "Load to Daily Dashboard"

---

### 2️⃣ **sample_daily_sales_test.csv** (For Testing Sales Recording)
**Use this for**: Understanding daily sales format OR bulk import sales

**Contains**: 20 recent sales transactions (Jan 25-27, 2026)
- Date of sale
- Item name
- Quantity sold
- Unit selling price (₹)
- Customer type (retail/wholesale)

**Example Transactions**:
```
2026-01-27:
- 10 × Paracetamol @ ₹5 = ₹50
- 5 × Crocin @ ₹6 = ₹30
- 3 × Hand Sanitizer @ ₹60 = ₹180
```

**How to use**:
- This is a **reference** - shows what sales data looks like
- In dashboard, you'll record sales one-by-one using "Record Sale" button
- Or use this format if you want to bulk import sales history later

---

### 3️⃣ **sample_purchases_test.csv** (For Testing Purchase Recording)
**Use this for**: Understanding purchase format OR bulk import purchases

**Contains**: 15 purchase orders (Jan 20-27, 2026)
- Date received
- Item name
- Quantity purchased
- Unit cost (₹)
- Supplier name
- Invoice number
- Expiry date

**Example Purchases**:
```
2026-01-20 from PharmaCorp Ltd (INV-2024-001):
- 200 × Paracetamol @ ₹3.50 = ₹700
- 150 × Crocin @ ₹4.20 = ₹630

2026-01-25 from MedEquip Co (INV-ME-334):
- 15 × Digital Thermometer @ ₹250 = ₹3,750
- 8 × BP Monitor @ ₹1200 = ₹9,600
```

**How to use**:
- This is a **reference** - shows what purchase data looks like
- In dashboard, you'll record purchases using "Record Purchase" button
- Or use this format if you want to bulk import purchase history later

---

## 💰 Price Structure (Realistic Indian Medical Store)

### Low-Cost Items (₹2-10)
- **Paracetamol**: Cost ₹3.50, Sell ₹5 (43% margin)
- **Cetirizine**: Cost ₹2.80, Sell ₹4.50 (61% margin)
- **Metformin**: Cost ₹3.20, Sell ₹5 (56% margin)

### Mid-Range Items (₹10-50)
- **Amoxicillin**: Cost ₹12.50, Sell ₹18 (44% margin)
- **Azithromycin**: Cost ₹18, Sell ₹25 (39% margin)
- **Hand Sanitizer**: Cost ₹45, Sell ₹60 (33% margin)

### High-Value Items (₹100+)
- **Face Masks (Box)**: Cost ₹120, Sell ₹150 (25% margin)
- **Digital Thermometer**: Cost ₹250, Sell ₹350 (40% margin)
- **Glucose Strips**: Cost ₹380, Sell ₹450 (18% margin)

### Premium Equipment (₹1000+)
- **BP Monitor**: Cost ₹1200, Sell ₹1500 (25% margin)

---

## 🎯 Quick Test Scenario

### Step 1: Load Initial Inventory
```
Upload: sample_medical_with_prices.csv
Result: 15 items loaded with optimized EOQ, ROP
```

### Step 2: Test Recording a Sale
```
Go to Dashboard
Click "Record Sale"
Fill:
  - Item: Paracetamol 500mg (shows "Stock: 100")
  - Quantity: 20
  - Unit Price: ₹5
  - Date: 2026-01-27
Click "Record Sale"

Result:
  ✅ Sale recorded
  ✅ Stock: 100 → 80
  ✅ Revenue: ₹100
```

### Step 3: Test Recording a Purchase
```
Click "Record Purchase"
Fill:
  - Item: Paracetamol 500mg (shows "Stock: 80")
  - Quantity: 100
  - Unit Cost: ₹3.50
  - Supplier: PharmaCorp
  - Date: 2026-01-27
  - Expiry: 2027-01-27
Click "Record Purchase"

Result:
  ✅ Purchase recorded
  ✅ Stock: 80 → 180
  ✅ Cost: ₹350
```

### Step 4: Trigger Low Stock Alert
```
Record multiple sales of same item until stock drops:
- Sale 1: 40 units → Stock: 180 → 140
- Sale 2: 50 units → Stock: 140 → 90
- Sale 3: 45 units → Stock: 90 → 45

When stock ≤ Reorder Point (typically ~50):
  🔴 ALERT CREATED!
  "Paracetamol reached reorder point (45 units)
   Order 80 units soon"
```

---

## 📈 Expected Results After Loading Sample Data

### Dashboard Summary:
- **Total Items**: 15
- **Inventory Value**: ₹95,000 - ₹1,20,000 (approx)
- **Need Reorder**: 0 (initially)
- **Out of Stock**: 0

### Optimized Parameters (Examples):
```
Paracetamol 500mg:
  EOQ: 80 units
  Reorder Point: 50 units
  Safety Stock: 30 units
  Current Stock: 100 units

Digital Thermometer:
  EOQ: 15 units
  Reorder Point: 8 units
  Safety Stock: 5 units
  Current Stock: 10 units
```

---

## 🔍 Data Quality Notes

### Realistic Features:
- ✅ Actual Indian medicine names
- ✅ Real-world pricing (₹3 to ₹1200)
- ✅ Typical profit margins (18% - 61%)
- ✅ Common suppliers (PharmaCorp, MediSupply, etc.)
- ✅ Realistic shelf life (6 months to 5 years)
- ✅ Invoice numbers (INV-XXX-XXX format)
- ✅ Expiry dates (6 months to 4 years from purchase)

### Demand Patterns:
- **High demand**: Paracetamol (1200/year), Metformin (1800/year)
- **Medium demand**: Most medicines (480-960/year)
- **Low demand**: Equipment (60-240/year)

---

## 🚀 Next Steps

1. **Load the main file**: `sample_medical_with_prices.csv`
2. **Get optimization results**
3. **Load to Dashboard**
4. **Test with manual transactions** using prices from this guide
5. **Watch alerts trigger** as you record sales
6. **Record purchases** to replenish stock

**All prices are in Indian Rupees (₹)** 💰
