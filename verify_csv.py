import csv
from datetime import datetime

TODAY = datetime(2026, 3, 20)

with open('test_inventory_500.csv', newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))

print('Total rows:', len(rows))
print('Columns:', list(rows[0].keys()))
print()

# Type distribution
types = {}
for r in rows:
    t = r.get('unit_type', '?')
    types[t] = types.get(t, 0) + 1
print('unit_type dist:', types)

# Expiry distribution
expired = [r for r in rows if datetime.strptime(r['expiry_date'], '%Y-%m-%d') < TODAY]
near = [r for r in rows if TODAY <= datetime.strptime(r['expiry_date'], '%Y-%m-%d') <= datetime(2026, 6, 20)]
future = [r for r in rows if datetime.strptime(r['expiry_date'], '%Y-%m-%d') > datetime(2026, 6, 20)]
print(f'Expired: {len(expired)}  Near(<90d): {len(near)}  Future: {len(future)}')
print()

# Sample one of each type
for label, filt in [('TABLET', 'tablet'), ('LIQUID', 'liquid'), ('UNIT', 'unit')]:
    sample = next((r for r in rows if r['unit_type'] == filt), None)
    if sample:
        print(f'{label}: {sample["item_name"][:35]:35s} pack={sample["pack_size"]:3s}  '
              f'sell={sample["selling_price_per_unit"]:6s}  expiry={sample["expiry_date"]}  '
              f'batch={sample["batch_number"]}')
print()

# Check duplicates
ids = [r['item_id'] for r in rows]
dups = [x for x in set(ids) if ids.count(x) > 1]
print('Duplicate IDs:', dups if dups else 'None')

# Check selling price for sample tablets with pack 10
print()
print('Selling price sanity check (should be ~unit_cost*1.3/10 for tablets):')
for r in rows[:5]:
    if r['unit_type'] == 'tablet':
        expect = round(float(r['unit_cost']) * 1.3 / int(r['pack_size']), 2)
        actual = float(r['selling_price_per_unit'])
        match = 'OK' if abs(expect - actual) < 0.01 else 'MISMATCH'
        print(f"  {r['item_name'][:30]:30s} cost={r['unit_cost']:6s} -> sell/tab={actual:5.2f} expected={expect:.2f} [{match}]")
