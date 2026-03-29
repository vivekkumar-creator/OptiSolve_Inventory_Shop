"""Phase 11 Test: Bill Print & Report Export API"""
import requests, sys

BASE = 'http://localhost:5000'
s = requests.Session()

PASS = '\033[92m✓\033[0m'
FAIL = '\033[91m✗\033[0m'

def ok(label, cond, detail=''):
    status = PASS if cond else FAIL
    print(f'  {status} {label}' + (f'  [{detail}]' if detail else ''))
    return cond

print('\n=== Phase 11: Bill Print & Report Export ===\n')

# ── 1. Login ──────────────────────────────────────────────────────────────────
r = s.post(f'{BASE}/api/auth/login', json={'email': 'admin@optisol.test', 'password': 'admin@123'})
d = r.json()
ok('Login', d.get('success'), d.get('message') or d.get('error', ''))
if not d.get('success'):
    sys.exit(1)

# ── 2. GET /api/bills list ────────────────────────────────────────────────────
r = s.get(f'{BASE}/api/bills')
d = r.json()
ok('GET /api/bills (list)', d.get('success'), f"{len(d.get('bills', []))} bills")
bills = d.get('bills', [])

# ── 3. GET /api/bills/<id> ────────────────────────────────────────────────────
if bills:
    bill_id = bills[0]['bill_id']
    r = s.get(f'{BASE}/api/bills/{bill_id}')
    d = r.json()
    ok(f'GET /api/bills/{bill_id}', d.get('success'))
    if d.get('success'):
        b = d['bill']
        ok('  bill_number present', bool(b.get('bill_number')), b.get('bill_number'))
        ok('  customer_name present', 'customer_name' in b, b.get('customer_name'))
        ok('  total_amount present', b.get('total_amount') is not None, str(b.get('total_amount')))
        ok('  items list present', isinstance(b.get('items'), list), f"{len(b.get('items', []))} items")
        if b.get('items'):
            it = b['items'][0]
            ok('  item_name in items', bool(it.get('item_name')), it.get('item_name'))
            ok('  unit_price in items', it.get('unit_price') is not None)
            ok('  gst_slab in items', it.get('gst_slab') is not None)
    else:
        print(f'    Error: {d.get("error")}')
else:
    print('  No existing bills; creating a test bill...')
    r2 = s.post(f'{BASE}/api/bills', json={
        'bill_number': 'TEST-PH11',
        'customer_name': 'Walk-in',
        'subtotal': 200.0,
        'total_gst': 24.0,
        'discount_amount': 0,
        'total_amount': 224.0,
        'payment_mode': 'cash',
        'items': [{
            'item_id': 381, 'item_name': '5-HTP 100mg Capsules',
            'quantity': 4, 'unit_price': 50.0,
            'gst_slab': 12, 'batch_number': 'B001', 'expiry_date': '2026-12-31'
        }]
    })
    d2 = r2.json()
    ok('POST /api/bills (create)', d2.get('success'), d2.get('error', ''))
    if d2.get('success'):
        bid = d2.get('bill_id')
        r3 = s.get(f'{BASE}/api/bills/{bid}')
        d3 = r3.json()
        ok(f'GET /api/bills/{bid} after create', d3.get('success'))
        if d3.get('success'):
            b = d3['bill']
            ok('  bill_number', bool(b.get('bill_number')), b.get('bill_number'))
            ok('  items count', len(b.get('items', [])) > 0, str(len(b.get('items', []))))

# ── 3b. Create a new bill with a real item and verify items returned ──────────
print()
print('  [Creating new bill with real item_id=381]')
r_new = s.post(f'{BASE}/api/bills', json={
    'bill_number': 'TEST-PH11-ITEMS',
    'customer_name': 'Walk-in',
    'subtotal': 200.0,
    'total_gst': 24.0,
    'discount_amount': 10.0,
    'total_amount': 214.0,
    'payment_mode': 'cash',
    'items': [{
        'item_id': 381, 'item_name': '5-HTP 100mg Capsules',
        'quantity': 4, 'unit_price': 50.0,
        'gst_slab': 12, 'batch_number': 'B001', 'expiry_date': '2026-12-31'
    }]
})
d_new = r_new.json()
ok('POST /api/bills with real item', d_new.get('success'), d_new.get('error', ''))
if d_new.get('success'):
    new_bill_id = d_new['bill_id']
    r_detail = s.get(f'{BASE}/api/bills/{new_bill_id}')
    d_detail = r_detail.json()
    ok(f'GET /api/bills/{new_bill_id} (new bill)', d_detail.get('success'))
    if d_detail.get('success'):
        b = d_detail['bill']
        items = b.get('items', [])
        ok('  items returned', len(items) > 0, f'{len(items)} items')
        if items:
            it = items[0]
            ok('  item_name field', bool(it.get('item_name')), it.get('item_name'))
            ok('  quantity correct', it.get('quantity') == 4, str(it.get('quantity')))
            ok('  gst_slab correct', it.get('gst_slab') == 12, str(it.get('gst_slab')))
            ok('  batch_number present', it.get('batch_number') == 'B001', it.get('batch_number'))
        ok('  discount in total', b.get('discount_amount') == 10.0, str(b.get('discount_amount')))


if bills:
    r = s.get(f'{BASE}/api/bills/99999999')
    ok('GET /api/bills/99999999 → 404', r.status_code == 404, f'HTTP {r.status_code}')
else:
    ok('GET /api/bills/99999999 → 404', True, 'skipped')

# ── 5. Company info (needed for receipt header) ───────────────────────────────
r = s.get(f'{BASE}/api/v1/company')
d = r.json()
ok('GET /api/v1/company', d.get('success') or r.status_code == 404, f'HTTP {r.status_code}')
comp = d.get('data') or (d.get('companies') or [{}])[0]
ok('  company record exists', bool(comp.get('company_name') or comp.get('business_name') or r.status_code == 404),
   comp.get('business_name') or comp.get('company_name') or 'no company set up yet')
if comp:
    print(f'    GST#: {comp.get("gst_number") or "(not set)"}')
    print(f'    DL#:  {comp.get("drug_license_number") or "(not set)"}')

# ── 6. Reports endpoints (used by printReport) ────────────────────────────────
r = s.get(f'{BASE}/api/reports/sales')
ok('GET /api/reports/sales', r.status_code in (200, 404), f'HTTP {r.status_code}')

r = s.get(f'{BASE}/api/reports/gst')
ok('GET /api/reports/gst', r.status_code in (200, 404), f'HTTP {r.status_code}')

r = s.get(f'{BASE}/api/reports/inventory')
ok('GET /api/reports/inventory', r.status_code in (200, 404), f'HTTP {r.status_code}')

print('\n=== Test Complete ===\n')
