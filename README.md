# OptiSolve - Smart Inventory Optimization for Small Businesses

## Overview
OptiSolve is a web-based inventory optimization platform designed for small businesses (textile shops, medical stores, restaurants, retail shops, etc.). It uses Operations Research techniques to provide actionable inventory recommendations.

## Features
- 📊 **Multi-format Data Import**: Excel, CSV, Tally XML
- 🎯 **Industry-Specific Optimization**: Custom models for different business types
- 📈 **Visual Analytics**: Charts and insights for inventory trends
- 💰 **Cost Optimization**: Minimize holding costs, ordering costs, and stockouts
- 🚀 **Easy to Use**: No OR expertise required

## Tech Stack
- **Backend**: Python Flask
- **Optimization**: PuLP (Linear Programming), SciPy
- **Data Processing**: Pandas, NumPy
- **Frontend**: HTML, CSS, JavaScript, Chart.js
- **File Handling**: openpyxl, xmltodict

## Installation

1. Clone or download this repository
2. Create a virtual environment:
   ```bash
   python -m venv venv
   ```
3. Activate the virtual environment:
   - Windows: `venv\Scripts\activate`
   - Mac/Linux: `source venv/bin/activate`
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Application

```bash
python backend/app.py
```

Then open your browser to: `http://localhost:5000`

## Usage
1. Select your business type (Textile, Medical, Restaurant, etc.)
2. Upload your inventory data (Excel/CSV/Tally XML)
3. Set optimization parameters
4. Get optimal inventory recommendations!

## Optimization Models
- **EOQ (Economic Order Quantity)**: Optimal order quantity
- **Reorder Point**: When to reorder
- **Safety Stock**: Buffer inventory for demand uncertainty
- **Multi-period Optimization**: Planning across time horizons

## License
MIT License
