# OptiSolve - Complete System Overview

## 📊 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      OptiSolve Platform                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌────────────────────┐        ┌─────────────────────────┐ │
│  │  MODE 1: IMPORT    │        │   MODE 2: DAILY USE     │ │
│  │  & OPTIMIZE        │        │   DASHBOARD             │ │
│  │  (One-Time Setup)  │───────▶│   (Every Day)           │ │
│  └────────────────────┘        └─────────────────────────┘ │
│                                                              │
│  📄 index.html              📊 dashboard.html               │
│  Upload sales history       Real-time tracking              │
│  Get optimization          Record sales/purchases           │
│  Load to database          View alerts & reorders           │
│                                                              │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
        ┌─────────────────────────────────────┐
        │      Flask REST API Backend         │
        │      (backend/app.py)               │
        ├─────────────────────────────────────┤
        │                                     │
        │  Optimization Endpoints:            │
        │  • POST /api/upload                 │
        │  • POST /api/optimize               │
        │  • POST /api/inventory/load...      │
        │                                     │
        │  Daily Operations Endpoints:        │
        │  • GET  /api/dashboard              │
        │  • GET  /api/inventory              │
        │  • POST /api/sales/record           │
        │  • POST /api/purchases/record       │
        │  • GET  /api/reorder-items          │
        │  • GET  /api/alerts                 │
        │  • GET  /api/sales/recent           │
        │  • GET  /api/purchases/recent       │
        │                                     │
        └───────────┬─────────────────────────┘
                    │
        ┌───────────┴─────────────┬───────────────┐
        │                         │               │
        ▼                         ▼               ▼
┌───────────────┐    ┌──────────────────┐  ┌──────────────┐
│ Optimization  │    │    Database      │  │   Industry   │
│   Engine      │    │  (database.py)   │  │   Models     │
├───────────────┤    ├──────────────────┤  ├──────────────┤
│optimizer.py   │    │ SQLite (local)   │  │ Medical      │
│               │    │                  │  │ Textile      │
│• EOQ          │    │ Tables:          │  │ Restaurant   │
│• ROP          │    │ • items          │  │ Retail       │
│• Safety Stock │    │ • sales          │  │              │
│• ABC Analysis │    │ • purchases      │  │ Custom       │
│• Multi-item   │    │ • alerts         │  │ constraints  │
│               │    │ • stock_movements│  │              │
└───────────────┘    └──────────────────┘  └──────────────┘
```

---

## 🔄 Data Flow

### Initial Setup Flow
```
Shop Owner
    │
    ├─ 1. Select Business Type (Medical/Textile/Restaurant)
    │
    ├─ 2. Upload Data (Transaction history or aggregated)
    │     │
    │     └─▶ data_parser.py
    │           ├─ Detect format (transactional vs aggregated)
    │           ├─ Calculate annual demand
    │           └─ Prepare for optimization
    │
    ├─ 3. Run Optimization
    │     │
    │     └─▶ optimizer.py + industry_models.py
    │           ├─ Calculate EOQ
    │           ├─ Calculate Reorder Point
    │           ├─ Calculate Safety Stock
    │           ├─ Apply industry constraints
    │           └─ Return optimized parameters
    │
    ├─ 4. Review Results (Chart + Table)
    │
    └─ 5. Load to Daily Dashboard ✅
          │
          └─▶ database.py
                └─ Insert items into database
                    ├─ items table (EOQ, ROP, current stock)
                    └─ Ready for daily use!
```

### Daily Operations Flow
```
Shop Owner opens Dashboard
    │
    ├─▶ GET /api/dashboard
    │     └─ Returns: Total items, alerts, sales, inventory value
    │
    ├─▶ GET /api/inventory
    │     └─ Returns: All items with current stock, status
    │
    ├─▶ GET /api/reorder-items
    │     └─ Returns: Items below reorder point
    │
    └─▶ GET /api/alerts
          └─ Returns: Active warnings (CRITICAL/WARNING)

Customer makes purchase:
    │
    └─▶ Shop Owner clicks "Record Sale"
          │
          ├─ Enters: Item, Quantity, Price, Date
          │
          └─▶ POST /api/sales/record
                │
                └─ database.py
                      ├─ Validate stock availability
                      ├─ Insert into sales table
                      ├─ Update current_stock (reduce)
                      ├─ Insert into stock_movements
                      ├─ Check if below reorder point
                      │   └─ If yes: Create alert
                      └─ Return new stock level

Stock arrives from supplier:
    │
    └─▶ Shop Owner clicks "Record Purchase"
          │
          ├─ Enters: Item, Quantity, Cost, Supplier, Expiry
          │
          └─▶ POST /api/purchases/record
                │
                └─ database.py
                      ├─ Insert into purchases table
                      ├─ Update current_stock (increase)
                      ├─ Insert into stock_movements
                      ├─ Clear low-stock alerts
                      └─ Return new stock level
```

---

## 📁 Project Structure

```
Inventory Shop/
│
├── backend/
│   ├── app.py                      # Flask REST API (25 endpoints)
│   ├── optimizer.py                # Core optimization algorithms
│   ├── industry_models.py          # Industry-specific models
│   ├── data_parser.py              # File parsing (Excel/CSV/Tally)
│   ├── sales_forecasting.py        # Seasonal forecasting
│   └── database.py                 # ⭐ NEW: SQLite inventory DB
│
├── frontend/
│   ├── index.html                  # Import & Optimize UI
│   ├── app.js                      # Import & Optimize logic
│   ├── styles.css                  # Main styles
│   ├── dashboard.html              # ⭐ NEW: Daily Dashboard UI
│   ├── dashboard.js                # ⭐ NEW: Dashboard logic
│   └── dashboard-styles.css        # ⭐ NEW: Dashboard styles
│
├── data/
│   ├── sample_medical.csv          # Sample aggregated data
│   ├── sample_medical_transactions.csv  # Sample transaction data
│   ├── sample_textile_transactions.csv
│   └── inventory.db                # ⭐ NEW: SQLite database (created at runtime)
│
├── uploads/                        # Temp upload folder
│
├── .venv/                          # Virtual environment
│
├── requirements.txt                # Python dependencies
├── README.md                       # Main documentation
├── QUICKSTART.md                   # Quick start guide
├── DASHBOARD_GUIDE.md              # ⭐ NEW: Daily dashboard manual
├── WHATS_NEW_DAILY_DASHBOARD.md    # ⭐ NEW: Feature documentation
└── OptiSolve_Business_Plan.md      # Business strategy
```

---

## 🎯 Feature Comparison

### Before (Import & Optimize Only)
```
✅ Upload sales history
✅ Calculate EOQ, ROP, Safety Stock
✅ Industry-specific optimization
✅ ABC Analysis
✅ Seasonal forecasting
✅ Export results
❌ No tracking after optimization
❌ No daily operations
❌ No alerts
❌ No real-time inventory
```

### After (Complete System)
```
✅ Upload sales history
✅ Calculate EOQ, ROP, Safety Stock
✅ Industry-specific optimization
✅ ABC Analysis
✅ Seasonal forecasting
✅ Export results
✅ ⭐ Daily inventory tracking
✅ ⭐ Record sales/purchases
✅ ⭐ Real-time stock levels
✅ ⭐ Automatic alerts
✅ ⭐ Reorder recommendations
✅ ⭐ Transaction history
✅ ⭐ Dashboard with charts
✅ ⭐ Auto-refresh (30s)
```

---

## 📊 Database Tables

### items (Master Inventory)
| Column          | Type    | Description                    |
|-----------------|---------|--------------------------------|
| item_id         | INTEGER | Primary key                    |
| item_name       | TEXT    | Product name (UNIQUE)          |
| business_type   | TEXT    | medical/textile/restaurant     |
| unit_cost       | REAL    | Cost per unit                  |
| eoq             | REAL    | Economic Order Quantity        |
| reorder_point   | REAL    | When to reorder                |
| safety_stock    | REAL    | Minimum buffer                 |
| **current_stock** | REAL  | **LIVE inventory level**       |
| min_stock       | REAL    | = safety_stock                 |
| max_stock       | REAL    | = eoq * 2                      |
| shelf_life_days | INTEGER | Expiry tracking                |
| created_at      | TIMESTAMP | Creation time                |
| updated_at      | TIMESTAMP | Last modified                |

### sales (Transaction Log)
| Column       | Type    | Description           |
|--------------|---------|----------------------|
| sale_id      | INTEGER | Primary key          |
| item_id      | INTEGER | FK → items           |
| item_name    | TEXT    | Product name         |
| quantity     | REAL    | Units sold           |
| unit_price   | REAL    | Selling price        |
| total_amount | REAL    | quantity * price     |
| sale_date    | DATE    | Transaction date     |
| created_at   | TIMESTAMP | Log time           |

### purchases (Receipt Log)
| Column       | Type    | Description           |
|--------------|---------|----------------------|
| purchase_id  | INTEGER | Primary key          |
| item_id      | INTEGER | FK → items           |
| item_name    | TEXT    | Product name         |
| quantity     | REAL    | Units received       |
| unit_cost    | REAL    | Purchase cost        |
| total_amount | REAL    | quantity * cost      |
| supplier     | TEXT    | Vendor name          |
| purchase_date| DATE    | Receipt date         |
| expiry_date  | DATE    | Expiry (medical)     |
| created_at   | TIMESTAMP | Log time           |

### alerts (Notifications)
| Column       | Type    | Description                        |
|--------------|---------|------------------------------------|
| alert_id     | INTEGER | Primary key                        |
| item_id      | INTEGER | FK → items                         |
| item_name    | TEXT    | Product name                       |
| alert_type   | TEXT    | LOW_STOCK/REORDER/STOCKOUT         |
| severity     | TEXT    | CRITICAL/WARNING                   |
| message      | TEXT    | "Item is at critical level"        |
| current_stock| REAL    | Stock when alert created           |
| recommended_action | TEXT | "Order 80 units immediately"   |
| is_read      | INTEGER | 0=unread, 1=read                   |
| created_at   | TIMESTAMP | Alert time                        |

### stock_movements (Audit Trail)
| Column        | Type    | Description                      |
|---------------|---------|----------------------------------|
| movement_id   | INTEGER | Primary key                      |
| item_id       | INTEGER | FK → items                       |
| item_name     | TEXT    | Product name                     |
| movement_type | TEXT    | SALE/PURCHASE                    |
| quantity      | REAL    | +/- amount                       |
| previous_stock| REAL    | Stock before                     |
| new_stock     | REAL    | Stock after                      |
| reference_id  | INTEGER | sale_id or purchase_id           |
| notes         | TEXT    | "Sale transaction"               |
| created_at    | TIMESTAMP | Movement time                  |

---

## 🚀 How to Use

### First Time Setup (5 minutes)

1. **Start Server**:
   ```powershell
   cd "c:\Users\...\Inventory Shop\backend"
   python app.py
   ```
   Server runs at: http://localhost:5000

2. **Import & Optimize**:
   - Open http://localhost:5000
   - Select "Medical Store"
   - Upload `data/sample_medical_transactions.csv`
   - Click "Optimize"
   - Review results
   - Click "Load to Daily Dashboard" ✅

3. **Access Dashboard**:
   - Click "Daily Dashboard" in menu
   - OR go to http://localhost:5000/dashboard.html

### Daily Use (2-5 minutes/day)

**Morning**:
- Open dashboard
- Check alerts
- Review "Items to Reorder"
- Place orders if needed

**During Day**:
- Customer buys item → Click "Record Sale"
- Enter details → Submit
- Stock updates automatically

**When Stock Arrives**:
- Click "Record Purchase"
- Enter details → Submit
- Alert clears if it was low

**Auto-refresh**: Dashboard updates every 30 seconds automatically!

---

## 🎉 Key Benefits

### For Shop Owner:
1. **5 minutes/day** vs hours of manual tracking
2. **Never stockout** - automatic alerts
3. **Never over-order** - optimal quantities
4. **Complete visibility** - real-time inventory
5. **Professional** - modern dashboard
6. **Easy** - click-based, no training needed

### Technical:
1. **Persistent** - SQLite database stores everything
2. **Fast** - sub-second response times
3. **Reliable** - ACID transactions
4. **Scalable** - handles 1000s of items
5. **Self-contained** - no external DB needed
6. **Portable** - single .db file

---

## 📚 Documentation

1. **README.md** - Installation & overview
2. **QUICKSTART.md** - Basic usage
3. **DASHBOARD_GUIDE.md** ⭐ NEW - Daily operations manual
4. **WHATS_NEW_DAILY_DASHBOARD.md** ⭐ NEW - Feature documentation
5. **SEASONALITY_GUIDE.md** - Forecasting features
6. **OptiSolve_Business_Plan.md** - Business strategy

---

**🚀 OptiSolve: Complete Inventory Management for Small Businesses! 🚀**
