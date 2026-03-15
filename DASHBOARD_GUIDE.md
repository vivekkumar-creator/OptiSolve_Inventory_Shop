# 📊 OptiSolve Daily Dashboard - User Guide

## 🎯 Overview

OptiSolve now has **TWO powerful modes**:

### 1️⃣ **Import & Optimize** (One-time Setup)
- Upload your historical sales data
- Get optimized EOQ, reorder points, safety stock
- Set baseline inventory parameters

### 2️⃣ **Daily Dashboard** (Daily Operations)
- Track real-time inventory levels
- Record daily sales and purchases
- Get stockout alerts
- Know exactly when and what to order

---

## 🚀 Getting Started

### Step 1: Initial Setup (First Time Only)

1. **Open OptiSolve** → http://localhost:5000
2. **Select Business Type** (Medical Store, Textile, Restaurant, etc.)
3. **Upload Data**:
   - **Option A**: Upload transaction history (CSV/Excel with date, item, quantity, price)
   - **Option B**: Upload aggregated data (item, annual demand, cost, lead time)
4. **Click "Optimize"** to get recommendations
5. **Review Results**: EOQ, reorder points, safety stock for each item
6. **Click "Load to Daily Dashboard"** ✅

Your inventory is now set up!

---

## 📈 Daily Operations

### Access Dashboard
- Click **"Daily Dashboard"** in the menu
- OR go to http://localhost:5000/dashboard.html

### Dashboard Overview

#### Summary Cards (Top Section)
- **Total Items**: Number of products in inventory
- **Need Reorder**: Items below reorder point ⚠️
- **Out of Stock**: Critical stockouts ❌
- **Inventory Value**: Total stock value in ₹
- **Today's Sales**: Sales count and amount
- **Active Alerts**: Unread notifications 🔔

#### Active Alerts Section
- Shows **CRITICAL** (red) and **WARNING** (yellow) alerts
- Examples:
  - "Paracetamol is at critical level (15 units)"
  - "Cotton Fabric has reached reorder point (45 units)"
- **Action**: Click "Dismiss" once handled

#### Current Inventory Table
- View all items with:
  - Current stock levels
  - Reorder points
  - Status badges (OK/LOW/CRITICAL/OUT OF STOCK)
- **Search**: Type item name to filter
- **Status Colors**:
  - 🟢 **OK**: Stock above reorder point
  - 🟡 **LOW**: At or below reorder point
  - 🔴 **CRITICAL**: At or below safety stock
  - ⚫ **OUT OF STOCK**: Zero inventory

#### Items to Reorder Table
- Shows items needing immediate attention
- Displays:
  - Current stock (in red)
  - Suggested order quantity (in blue)
  - Unit cost and total cost
- **When to use**: Daily/weekly to plan purchases

#### Recent Activity
- **Sales Tab**: Last 7 days of sales
- **Purchases Tab**: Last 7 days of stock receipts
- Shows: Item, quantity, price, date, supplier

---

## ⚡ Quick Actions

### 📤 Record Sale

1. Click **"Record Sale"** button
2. Fill in:
   - **Item Name**: Select from dropdown
   - **Quantity**: Units sold
   - **Unit Price**: Selling price per unit
   - **Sale Date**: Date of sale (defaults to today)
3. Click **"Record Sale"**

**What Happens**:
- Stock is reduced automatically
- Sale is logged in transaction history
- If stock goes below reorder point → Alert is created
- Dashboard updates in real-time

**Example**:
```
Item: Paracetamol 500mg
Quantity: 20
Unit Price: ₹5
Date: 2026-01-27
→ Stock: 50 → 30
→ Alert: "Paracetamol reached reorder point!"
```

### 📥 Record Purchase

1. Click **"Record Purchase"** button
2. Fill in:
   - **Item Name**: Select from dropdown
   - **Quantity**: Units received
   - **Unit Cost**: Purchase cost per unit
   - **Supplier**: Vendor name (optional)
   - **Purchase Date**: Receipt date
   - **Expiry Date**: For medical items (optional)
3. Click **"Record Purchase"**

**What Happens**:
- Stock is increased automatically
- Purchase logged with supplier info
- Low stock alerts are cleared
- Dashboard updates

**Example**:
```
Item: Paracetamol 500mg
Quantity: 100
Unit Cost: ₹3
Supplier: PharmaCorp
Date: 2026-01-27
Expiry: 2027-01-27
→ Stock: 30 → 130
→ Alert cleared ✅
```

---

## 📊 How to Use Daily

### Morning Routine (5 minutes)
1. **Open Dashboard**
2. **Check Alerts** → Note items to reorder
3. **Review "Items to Reorder"** table
4. **Place orders** for items below reorder point

### Throughout the Day
- **Record each sale** as it happens (OR)
- **Record sales in batch** at end of day

### When Stock Arrives
- **Record purchase** immediately
- Dashboard auto-updates stock levels

### Weekly Review
- Check **Recent Activity** to spot trends
- Verify **Inventory Value**
- Review out-of-stock incidents

---

## 🎯 Real-World Example: Medical Store

### Initial State (After Optimization)
```
Paracetamol 500mg:
  Current Stock: 100
  Reorder Point: 50
  Safety Stock: 30
  EOQ: 80
```

### Day 1 - Sales
**Morning**: 10 customers buy Paracetamol
- Record Sale: 10 units × ₹5 = ₹50
- Stock: 100 → 90 ✅ Status: OK

**Evening**: 15 more sales
- Record Sale: 15 units × ₹5 = ₹75
- Stock: 90 → 75 ✅ Status: OK

### Day 2 - More Sales
**Throughout day**: 30 units sold
- Record Sales: 30 units
- Stock: 75 → 45 ⚠️ Status: LOW
- **Alert Created**: "Paracetamol reached reorder point!"
- **Dashboard shows**: Order 80 units (EOQ)

### Day 3 - Place Order
**You order** 80 units from supplier at ₹3/unit
- Total cost: ₹240

### Day 5 - Stock Arrives
**Record Purchase**:
- 80 units × ₹3 = ₹240, Supplier: PharmaCorp
- Stock: 45 → 125 ✅
- Alert cleared

### Day 6-10 - Continue Sales
Daily sales averaging 10 units/day
- Stock gradually decreases: 125 → 75 → ...
- Cycle repeats when hitting reorder point

---

## 🔄 Workflow Summary

```
┌─────────────────────────────────────────┐
│  ONE-TIME: Import & Optimize            │
│  → Set up items, EOQ, reorder points    │
└───────────────┬─────────────────────────┘
                ↓
┌───────────────────────────────────────────────┐
│  DAILY: Track Inventory                       │
│                                               │
│  1. Check Dashboard                           │
│  2. Review Alerts                             │
│  3. Record Sales as they happen               │
│  4. When stock arrives → Record Purchase      │
│  5. Dashboard auto-calculates when to order   │
│  6. Order items showing in "Items to Reorder" │
│                                               │
│  ↻ Repeat daily ↻                             │
└───────────────────────────────────────────────┘
```

---

## 💡 Pro Tips

### 1. **Auto-Refresh**
- Dashboard refreshes every 30 seconds automatically
- Click 🔄 **Refresh** for instant update

### 2. **Stock Status Colors**
- **Green (OK)**: No action needed
- **Yellow (LOW)**: Plan to order soon
- **Red (CRITICAL)**: Order TODAY
- **Black (OUT)**: URGENT - losing sales!

### 3. **Order Timing**
When item hits **reorder point**:
- Lead time = 7 days
- You have enough stock to last 7 days
- Order NOW so stock arrives before running out

### 4. **Seasonal Adjustments**
If you uploaded transaction data with festivals:
- System auto-calculates seasonal demand
- Reorder points adjust for Diwali, weddings, etc.
- Trust the suggested order quantities!

### 5. **Multi-User**
- Multiple staff can record sales
- All updates sync to same database
- Real-time inventory visibility

### 6. **Data Accuracy**
- Record EVERY sale (don't skip!)
- Record purchases immediately on receipt
- Accurate data = Accurate recommendations

---

## 🆘 Troubleshooting

### "No inventory data" shown
**Solution**: Go to Import & Optimize → Upload data → Optimize → Load to Dashboard

### "Insufficient stock" error when recording sale
**Problem**: Trying to sell more than available
**Check**: View current stock in inventory table
**Fix**: Either reduce quantity OR record the purchase you already received

### Alerts keep appearing
**Cause**: Stock is genuinely low!
**Action**: Place order for suggested quantity
**After ordering**: Record purchase when stock arrives → Alert clears

### Dashboard not updating
1. Click **Refresh** button
2. Check if sales/purchases were actually recorded
3. Open browser console (F12) to check for errors

---

## 📱 Future Features (Coming Soon)

- 📧 Email alerts for stockouts
- 📊 Advanced analytics and charts
- 📱 Mobile app
- 🤖 Auto-generate purchase orders
- 📦 Supplier integration
- 🏪 Multi-location support
- 📈 Profit margin tracking

---

## 🎓 Best Practices

### For Medical Stores
- Record expiry dates when logging purchases
- Monitor short-shelf-life items closely
- Keep critical medicines (Paracetamol, Crocin) always in stock

### For Textile Shops
- Track seasonal demand (wedding season = high)
- Update costs when suppliers change prices
- Monitor fast-moving vs slow-moving fabrics

### For Restaurants
- Record daily purchases (vegetables, ingredients)
- Track wastage/spoilage separately
- Adjust for weekend demand spikes

---

## 📞 Support

**Questions?** Check:
- README.md - Installation and setup
- QUICKSTART.md - Basic usage
- SEASONALITY_GUIDE.md - Forecasting features

**Issues?** Review:
- Browser console (F12) for errors
- Ensure server is running on port 5000
- Check data/ folder for inventory.db file

---

**🎉 You're all set! Start tracking your inventory like a pro! 🎉**
