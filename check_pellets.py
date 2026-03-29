import sqlite3, math

c = sqlite3.connect('data/inventory.db')
c.row_factory = sqlite3.Row

# Find user a@mail.com
user = c.execute("SELECT user_id FROM users WHERE email=?", ('a@mail.com',)).fetchone()
uid = user['user_id'] if user else 2
print(f"User ID: {uid}")

# Check pellet items
rows = c.execute('''
    SELECT item_name, current_stock, eoq, reorder_point, safety_stock, demand,
           demand_source, ordering_cost, holding_cost, unit_cost
    FROM items WHERE user_id=? AND item_name LIKE "%Pellet%"
    ORDER BY reorder_point DESC LIMIT 15
''', (uid,)).fetchall()

print(f"\n{'Item':<40} {'Stock':>6} {'ROP':>6} {'SS':>5} {'Demand':>8} {'Source':<10}")
print("-"*80)
for r in rows:
    print(f"{r['item_name'][:40]:<40} {r['current_stock']:>6} {r['reorder_point']:>6} {r['safety_stock']:>5} {str(r['demand']):>8} {str(r['demand_source'] or ''):10}")

# Now manually recalculate for first pellet to verify
if rows:
    r = rows[0]
    D = r['demand'] or 0
    K = r['ordering_cost'] or 50
    h_rate = r['holding_cost'] or 0.2
    C = r['unit_cost'] or 0
    L = 5  # default lead time
    sigma_annual = max(D * 0.2, 1)
    sigma_daily = sigma_annual / math.sqrt(365)
    z = 1.645  # 95% service level
    ss = math.ceil(z * sigma_daily * math.sqrt(L))
    ss = max(ss, 1)
    daily_demand = D / 365
    rop = daily_demand * L + ss
    eoq = math.sqrt(2 * D * K / (C * h_rate)) if C * h_rate > 0 else 0

    print(f"\n--- Manual recalculation for: {r['item_name']} ---")
    print(f"  D (annual demand)   = {D}")
    print(f"  K (ordering cost)   = {K}")
    print(f"  C (unit cost)       = {C}")
    print(f"  h_rate              = {h_rate}")
    print(f"  Lead time (L)       = {L} days")
    print(f"  σ_annual (D×0.2)    = {sigma_annual:.2f}")
    print(f"  σ_daily             = {sigma_daily:.4f}")
    print(f"  Z                   = {z}")
    print(f"  SS = ceil({z} × {sigma_daily:.4f} × √{L}) = ceil({z * sigma_daily * math.sqrt(L):.4f}) = {ss}")
    print(f"  Daily demand        = {daily_demand:.4f}")
    print(f"  ROP = {daily_demand:.4f} × {L} + {ss} = {rop:.2f}")
    print(f"  EOQ = √(2×{D}×{K} / ({C}×{h_rate})) = {eoq:.2f}")
    print(f"\n  DB stored ROP = {r['reorder_point']}, SS = {r['safety_stock']}")

c.close()
