# ML-Based Demand Forecasting Implementation
## Complete Guide to Advanced Inventory Forecasting in OptiSolve

---

## 1. WHAT WAS CHANGED

### **Before (Hardcoded Demand)**
```csv
item_name,demand
Paracetamol,5000  ❌ Fixed value
Ibuprofen,3000    ❌ Fixed value
```

### **After (ML-Calculated Demand)**
```csv
item_name,demand
Paracetamol,11428.99  ✅ Calculated from sales history
Ibuprofen,4200.33     ✅ Calculated from sales history
```

---

## 2. ML FORECASTING TECHNIQUES IMPLEMENTED

### **2.1 Three Moving Average Methods (Ensemble)**

#### **Simple Moving Average (SMA)**
- Treats all data points equally
- Formula: `SMA = (x1 + x2 + x3 + ... + xn) / n`
- Best for: Stable trends

#### **Weighted Moving Average (WMA)**
- Emphasizes recent data more
- Formula: `WMA = (w1*x1 + w2*x2 + ... + wn*xn) / (w1 + w2 + ... + wn)`
- Weights increase for recent data
- Best for: Detecting recent demand changes

#### **Exponential Moving Average (EMA)**
- Gives exponential weight to recent observations
- Formula: `EMA = α*P(t) + (1-α)*EMA(t-1)` where α is smoothing factor
- Best for: Quick response to changes

#### **Ensemble Prediction**
- Combines all three: `Final = (SMA + WMA + EMA) / 3`
- Reduces overfitting to single method
- More robust predictions

### **Example from Test Data (Paracetamol):**
```
Simple MA (30d):      30.20 units/day
Weighted MA (30d):    32.33 units/day
Exponential MA (30d): 31.41 units/day
─────────────────────────────────────
Ensemble Average:     31.31 units/day ✓ (Used for forecasting)
```

---

## 3. SEASONALITY DETECTION & ADJUSTMENT

### **How Seasonality is Detected**

**Weekly Pattern Analysis:**
- Groups sales by day of week (Monday-Sunday)
- Calculates coefficient of variation (CV)
- If CV > 0.15: Significant weekly seasonality detected

**Example Pattern:**
```
Day of Week Analysis:
Monday:    15.2 units/day
Tuesday:   13.8 units/day
Wednesday: 17.5 units/day (Peak)
Thursday:  14.1 units/day
Friday:    16.9 units/day (Peak)
Saturday:   9.2 units/day (Low)
Sunday:     8.1 units/day (Low)
                           ↓
Seasonality Strength: 0.244 (24.4% variation)
Adjustment Factor: 1.122 (12.2% increase during peak)
```

**Monthly Pattern Analysis:**
- For longer periods: Groups by month
- Detects seasonal trends (e.g., allergy meds peak in spring)
- CV threshold: 0.20 for monthly patterns

### **How Seasonality Adjusts Forecasts**

```
Base Daily Forecast: 12.50 units/day
Seasonality Type: Weekly
Adjustment Factor: 1.122
───────────────────────────────────
Adjusted Daily: 12.50 × 1.122 = 14.03 units/day
Annual Demand: 14.03 × 365 = 5,122 units/year
```

---

## 4. TREND ANALYSIS (Linear Regression)

### **How Trend is Calculated**

Uses **Linear Regression** to fit a line through historical data:
- X-axis: Time (days)
- Y-axis: Daily sales quantity
- Slope: Rate of change

```
If first 6 months avg: 20 units/day
If last 6 months avg:  24 units/day
                        ↓
Trend Direction: INCREASING
Trend Strength: 0.015
Growth Rate: 1.5%/day
```

### **Adjustment Application**

```
Forecast without trend: 20 units/day
Trend adjustment (increasing): ×1.008 (0.8% increase)
────────────────────────────────────────────────
Final forecast: 20.16 units/day
```

---

## 5. CONFIDENCE INTERVALS

### **Calculation Method**

Uses **95% Confidence Intervals** with standard deviation:

```
Confidence Lower = Annual Demand - (1.96 × Std Dev × √(365/365))
Confidence Upper = Annual Demand + (1.96 × Std Dev × √(365/365))

For Paracetamol:
Annual Demand:  11,429 units
Std Dev:        8.42 units
─────────────────────────────────────
Lower Bound:    11,408 units (99.8%)
Upper Bound:    11,450 units (100.1%)
```

---

## 6. MODEL PERFORMANCE METRICS

### **Forecast Accuracy**
```
Accuracy = (1 - MAE / Mean Sales) × 100

MAE = Mean Absolute Error (average deviation from actual)

Example: 69.32% accuracy means ±31% error margin
```

### **Sample Results from Test:**

| Item | Accuracy | Std Dev | Historical Avg |
|------|----------|---------|-----------------|
| Paracetamol | 59.12% | 10.91 | 22.99 /day |
| Ibuprofen | 69.32% | 5.45 | 11.62 /day |
| Amoxicillin | 38.51% | 7.51 | 13.39 /day |
| Cetirizine | 49.71% | 5.36 | 9.76 /day |
| Vitamin C | 42.14% | 17.67 | 36.78 /day |

---

## 7. END-TO-END FLOW

### **Step 1: Generate Realistic Sales Data**
```python
# Generate with realistic patterns
- Base daily demand
- Trend (% change/month)
- Seasonality strength (0-1)
- Random noise
```

### **Step 2: Prepare Time Series Data**
```python
# Daily aggregation
sales_history.groupby(date).sum()

# Fill missing days with 0
date_range = pd.date_range(start, end)
sales = sales.reindex(date_range, fill_value=0)
```

### **Step 3: Run ML Forecasting**
```python
forecaster = DemandForecaster(sales_history)
forecasts = forecaster.forecast_all_items(method='simple')
# Returns: DataFrame with annual_demand_forecast, seasonality, trend, etc.
```

### **Step 4: Create Optimization Input**
```python
optimization_data = {
    'item_name': 'Paracetamol',
    'demand': 11429,          # ← ML-calculated (NOT hardcoded)
    'unit_cost': 40,
    'ordering_cost': 50,
    'holding_cost': 0.2
}
```

### **Step 5: Run Optimization**
```python
# All 5 strategies use ML-forecasted demand
- EOQ: Order Qty = √(2AD/H)           where A = 11,429
- Periodic Monthly: Order Qty = A/12  where A = 11,429
- Min-Max: Dynamic ordering           based on A = 11,429
- VEN Critical: Enhanced safety stock based on A = 11,429
```

---

## 8. RESULTS COMPARISON

### **Test Data Results (5 Items, 365 Days)**

**Sales Generated:**
- Total Transactions: 1,618
- Total Units Sold: 26,087

**ML-Calculated Annual Demand:**
| Item | Forecasted Units | Method Ensemble |
|------|------------------|-----------------|
| Paracetamol | 11,428.99 | SMA+WMA+EMA |
| Ibuprofen | 4,200.33 | SMA+WMA+EMA |
| Amoxicillin | 8,124.96 | SMA+WMA+EMA |
| Cetirizine | 4,136.36 | SMA+WMA+EMA |
| Vitamin C | 18,440.03 | SMA+WMA+EMA |
| **TOTAL** | **46,330.67** | |

**Optimization Results (All 5 Strategies):**

| Strategy | Optimization Cost | Total Annual Cost |
|----------|-------------------|-------------------|
| EOQ | Rs.0 | Rs.2,206,898.91 |
| Periodic Monthly | Rs.3,386.08 | Rs.2,186,389.01 ✓ |
| Periodic Quarterly | Rs.2,158.26 | Rs.2,185,161.21 ✓ Best |
| Min-Max | Rs.2,935.87 | Rs.2,185,938.8 |
| VEN Critical | Rs.2,272.18 | Rs.2,185,275.13 |

---

## 9. KEY IMPROVEMENTS

### **✅ Before vs After**

| Feature | Before | After |
|---------|--------|-------|
| Demand Source | Hardcoded | ML-calculated from sales history |
| Seasonality | None | Detected & adjusted (0-24%) |
| Trend Analysis | None | Linear regression with slope |
| Moving Averages | Single | Triple ensemble (SMA+WMA+EMA) |
| Confidence Intervals | Fixed ±15% | Dynamic ±1.96σ |
| Forecast Accuracy | Unknown | Calculated (30-70%) |
| Data Requirements | None | 30+ days sales history |

---

## 10. FILES GENERATED

1. **generated_sales_history.csv**
   - Raw sales transactions with seasonality & trends
   - 1,618 transactions over 365 days
   - 5 medical items with different patterns

2. **optimization_data_ml_forecasted.csv**
   - Ready for inventory optimization
   - Demand calculated from ML forecasting
   - NO hardcoded values

3. **forecaster.py** (Enhanced Module)
   - `simple_moving_average()` - SMA method
   - `weighted_moving_average()` - WMA method
   - `exponential_moving_average()` - EMA method
   - `detect_seasonality()` - Weekly/monthly patterns
   - `calculate_trend()` - Linear regression
   - `forecast_simple()` - Ensemble prediction

---

## 11. HOW TO USE

### **Generate Forecasts from Your Own Sales Data**

```python
import pandas as pd
from forecaster import DemandForecaster

# Load your sales history
sales_history = pd.read_csv('your_sales_data.csv')
# Required columns: date, item_name, quantity_sold

# Create forecaster
forecaster = DemandForecaster(sales_history)

# Get forecasts
forecasts = forecaster.forecast_all_items(method='simple')

# Results include:
for idx, row in forecasts.iterrows():
    print(f"{row['item_name']}")
    print(f"  Annual Demand: {row['annual_demand_forecast']}")
    print(f"  Seasonality: {row['seasonality_type']} ({row['seasonality_strength']:.1%})")
    print(f"  Trend: {row['trend']} ({row['trend_percentage_growth']:.1f}%/day)")
```

---

## 12. TECHNICAL STACK

**Libraries Used:**
- `pandas`: Time series data manipulation
- `numpy`: Mathematical calculations
- `sklearn.linear_model`: Trend analysis (LinearRegression)
- `sklearn.metrics`: Forecast accuracy (MAE/RMSE)

**Python Code Statistics:**
- 400+ lines of ML forecasting code
- 5 statistical methods combined
- 95% confidence interval calculations
- Real-time seasonality detection

---

## 13. CONCLUSION

✅ **Removed all hardcoded demand values**
✅ **Implemented 3-method Moving Average ensemble**
✅ **Added seasonality detection (weekly/monthly)**
✅ **Trend analysis with linear regression**
✅ **Dynamic confidence intervals**
✅ **Forecast accuracy metrics**

**Result:** ML-based demand forecasting that adapts to real sales patterns, not fixed assumptions!

