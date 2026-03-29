import math, importlib
import medical_optimizer
importlib.reload(medical_optimizer)
from medical_optimizer import MedicalInventoryOptimizer

item = {
    'item_name': 'Paracetamol 500mg Tablets',
    'unit_cost': 15.5,
    'current_stock': 150,
    'demand': 1200,
    'demand_std': 240,   # annual std = 1200 * 0.2
    'ordering_cost': 100,
    'holding_cost': 0.25,
    'lead_time': 7
}
r = MedicalInventoryOptimizer.optimize_with_strategy(item, 'eoq')

print("=== Paracetamol 500mg (Annual demand=1200, daily~3.3 units) ===")
print(f"EOQ:          {r['order_quantity']}  (order batch size)")
print(f"Safety Stock: {r['safety_stock']}  (expect ~77)")
print(f"ROP:          {r['reorder_point']}  (expect ~100)")
print(f"Orders/yr:    {r['orders_per_year']}")
print(f"Opt Cost/yr:  {r['optimization_cost']}")
print()

# Manual verification
z = 2.33  # 99% service level (Vital item)
daily_std = 240 / math.sqrt(365)
ss = z * daily_std * math.sqrt(7)
daily_demand = 1200 / 365
rop = daily_demand * 7 + ss
eoq = math.sqrt(2 * 1200 * 100 / (15.5 * 0.25))
print(f"Manual: EOQ={eoq:.2f}, SS={ss:.2f}, ROP={rop:.2f}")
print()

# Test all items from DB to show range
import sqlite3
conn = sqlite3.connect('data/inventory.db')
c = conn.cursor()
rows = c.execute('SELECT item_name, unit_cost, current_stock FROM items WHERE user_id=11 LIMIT 5').fetchall()
conn.close()
print("Sample items with corrected calculations:")
print(f"{'Item':<35} {'Stock':>6} {'EOQ':>8} {'SS':>8} {'ROP':>8}")
print("-" * 75)
for row in rows:
    iname, ucost, stock = row
    demand = max(stock * 8, 10) if stock else 150
    std = demand * 0.2
    it = {'item_name': iname, 'unit_cost': ucost or 10, 'current_stock': stock or 0,
          'demand': demand, 'demand_std': std, 'ordering_cost': 100, 'holding_cost': 0.25, 'lead_time': 7}
    res = MedicalInventoryOptimizer.optimize_with_strategy(it, 'eoq')
    print(f"{iname:<35} {stock:>6.0f} {res['order_quantity']:>8.1f} {res['safety_stock']:>8.1f} {res['reorder_point']:>8.1f}")
