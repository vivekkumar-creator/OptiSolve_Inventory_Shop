# OptiSolve - Quick Start Guide

## 🚀 Getting Started in 3 Steps

### Step 1: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Run the Application
```bash
python start.py
```
OR directly:
```bash
python backend/app.py
```

### Step 3: Open in Browser
Navigate to: **http://localhost:5000**

---

## 📊 Testing with Sample Data

We've included sample datasets for different industries:

1. **Textile Shop**: `data/sample_textile.csv`
2. **Medical Store**: `data/sample_medical.csv`
3. **Restaurant**: `data/sample_restaurant.csv`

Upload any of these to test the application!

---

## 🎯 Using Your Own Data

### Excel/CSV Format
Your file should have these columns (column names can vary):
- **item_name** (or product, name, item)
- **demand** (or sales, quantity, qty) - annual demand
- **unit_cost** (or price, cost) - cost per unit
- **current_stock** (optional) - current inventory

### Example:
| item_name | demand | unit_cost | current_stock |
|-----------|--------|-----------|---------------|
| Product A | 1200   | 25.50     | 150          |
| Product B | 980    | 18.75     | 120          |

### Tally XML Format
Export your inventory from Tally in XML format and upload directly.

---

## 🏢 Industry-Specific Features

### Textile Shop
- Seasonality adjustments
- Fashion obsolescence consideration
- Size/color variety management

### Medical Store
- Expiry date optimization
- High service level (99%)
- Wastage cost calculations

### Restaurant
- Freshness-based ordering
- Perishability management
- Frequent ordering for fresh items

### Retail Store
- Shelf space constraints
- Promotional adjustments
- ABC analysis

---

## 🔧 API Endpoints

If you want to integrate programmatically:

### Upload File
```
POST /api/upload
Content-Type: multipart/form-data
Body: file, business_type
```

### Run Optimization
```
POST /api/optimize
Content-Type: application/json
Body: {
  "upload_id": "xxx",
  "business_type": "textile",
  "budget": 50000 (optional)
}
```

### Get Industries
```
GET /api/industries
```

---

## 📈 Understanding Results

### EOQ (Economic Order Quantity)
The optimal quantity to order each time to minimize total costs.

### Reorder Point
The inventory level at which you should place a new order.

### Safety Stock
Buffer inventory to protect against demand uncertainty.

### Orders Per Year
How many times you should order this item annually.

### Total Annual Cost
Total inventory cost including ordering, holding, and purchase costs.

---

## 💡 Tips for Best Results

1. **Accurate Demand Data**: Use actual historical sales data
2. **Realistic Costs**: Enter accurate unit costs and ordering costs
3. **Lead Time**: Know your supplier delivery times
4. **Service Level**: Higher = less stockouts but more inventory

---

## 🐛 Troubleshooting

### Port Already in Use
If port 5000 is busy, edit `backend/app.py` and change:
```python
app.run(debug=True, host='0.0.0.0', port=5001)  # Change to 5001
```

### Module Not Found
Make sure you installed dependencies:
```bash
pip install -r requirements.txt
```

### File Upload Fails
- Check file format (Excel/CSV/XML only)
- Ensure file size < 16MB
- Verify column names match expected format

---

## 📞 Need Help?

Check the console output for error messages. Most issues are related to:
- Missing dependencies
- Incorrect file format
- Invalid data in uploaded file

---

## 🎓 Next Steps

1. Try the sample data files
2. Upload your own inventory data
3. Experiment with different business types
4. Adjust optimization parameters
5. Export and implement recommendations!

**Happy Optimizing! 🚀**
