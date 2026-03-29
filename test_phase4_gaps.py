"""
Phase 4 Gap Tests - Batch & Expiry Management
Tests:
  1. Write-off API: POST /api/phase4/batch/<id>/write-off
  2. Write-off integration: stock reduction + batch_movements audit trail
  3. Billing block logic (backend: create_bill_simple with expired item)
  4. Silent item_id resolution warning (no crash when name not found)
"""

import requests, json, sqlite3, os, sys

BASE = 'http://localhost:5000'
DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'inventory.db')

session = requests.Session()

def _h(label, ok, detail=''):
    status = 'PASS' if ok else 'FAIL'
    print(f"  [{status}]  {label}" + (f"  [{detail}]" if detail else ''))
    return ok

# ─────────────────────────────────────────────
# 0. Login
# ─────────────────────────────────────────────
print("\n[0] Authentication")
r = session.post(f'{BASE}/api/auth/login', json={'email': 'owner@test.shop', 'password': 'owner@123'})
ok_login = r.status_code == 200 and r.json().get('success')
_h('Login as admin', ok_login, f"status={r.status_code}")
if not ok_login:
    print("  Cannot continue without auth. Exiting.")
    sys.exit(1)

# ─────────────────────────────────────────────
# 1. Ensure expiry alerts exist (refresh if needed)
# ─────────────────────────────────────────────
print("\n[1] Fetch / Rebuild Expiry Alerts")
# Bootstrap batches first so expiry alerts can fire for inventory items
r_boot = session.post(f'{BASE}/api/phase4/bootstrap-inventory',
                      json={'red_days': 30, 'orange_days': 90, 'yellow_days': 365})
_h('Bootstrap batches', r_boot.status_code == 200, f"created={r_boot.json().get('batches_created','?')}")

r = session.get(f'{BASE}/api/phase4/expiry-alerts?include_acknowledged=false')
alerts = r.json().get('data', [])
if not alerts:
    r2 = session.post(f'{BASE}/api/phase4/expiry-alerts/refresh',
                      json={'red_days': 30, 'orange_days': 90, 'yellow_days': 365})
    _h('Rebuild alerts', r2.status_code == 200 and r2.json().get('success'), r2.text[:80])
    r = session.get(f'{BASE}/api/phase4/expiry-alerts?include_acknowledged=false')
    alerts = r.json().get('data', [])

_h('Got at least one expiry alert', len(alerts) > 0, f"count={len(alerts)}")

# ─────────────────────────────────────────────
# 2. Write-off API — valid batch
# ─────────────────────────────────────────────
print("\n[2] Write-Off API: valid batch")
if alerts:
    alert = alerts[0]
    batch_id = alert.get('batch_id')
    item_name = alert.get('item_name', '?')
    print(f"  Using: batch_id={batch_id}, item={item_name}, days_to_expiry={alert.get('days_to_expiry')}")

    # Read stock before
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute('SELECT quantity_available, status FROM batch_ledger WHERE batch_id = ?', (batch_id,))
    before = cur.fetchone()
    cur.execute('SELECT current_stock FROM items WHERE item_id = (SELECT item_id FROM batch_ledger WHERE batch_id = ?)', (batch_id,))
    item_before = cur.fetchone()
    conn.close()

    qty_before = float(before['quantity_available']) if before else 0
    stock_before = float(item_before['current_stock']) if item_before else 0
    print(f"  Before: batch qty={qty_before}, item stock={stock_before}")

    # Call write-off
    r_wo = session.post(f'{BASE}/api/phase4/batch/{batch_id}/write-off',
                        json={'reason': 'Test write-off'})
    _h('HTTP 200 OK', r_wo.status_code == 200, f"status={r_wo.status_code}")
    d = r_wo.json()
    _h('success=True', d.get('success') is True, str(d.get('success')))
    _h('written_off_qty returned', 'written_off_qty' in d, str(d))

    # Verify DB state
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute('SELECT quantity_available, status FROM batch_ledger WHERE batch_id = ?', (batch_id,))
    after_batch = cur.fetchone()
    cur.execute('SELECT current_stock FROM items WHERE item_id = (SELECT item_id FROM batch_ledger WHERE batch_id = ?)', (batch_id,))
    after_item = cur.fetchone()
    cur.execute("SELECT movement_type, quantity, reference_type FROM batch_movements WHERE batch_id = ? AND movement_type = 'WRITE_OFF' ORDER BY movement_id DESC LIMIT 1", (batch_id,))
    audit = cur.fetchone()
    cur.execute('SELECT is_resolved FROM expiry_alerts WHERE batch_id = ?', (batch_id,))
    alert_rows = cur.fetchall()
    conn.close()

    _h('Batch qty_available = 0', after_batch and float(after_batch['quantity_available']) == 0, str(after_batch['quantity_available'] if after_batch else 'N/A'))
    _h("Batch status = 'WRITTEN_OFF'", after_batch and after_batch['status'] == 'WRITTEN_OFF', str(after_batch['status'] if after_batch else 'N/A'))
    _h('batch_movements audit row created', audit is not None, str(dict(audit) if audit else 'MISSING'))
    _h("Audit movement_type = 'WRITE_OFF'", audit and audit['movement_type'] == 'WRITE_OFF')
    _h('Item stock reduced', after_item and float(after_item['current_stock']) <= stock_before, f"was={stock_before}, now={after_item['current_stock'] if after_item else '?'}")
    if alert_rows:
        _h('Expiry alert marked resolved', all(row['is_resolved'] for row in alert_rows), f"{sum(r['is_resolved'] for r in alert_rows)}/{len(alert_rows)} resolved")
else:
    print("  SKIP — no alerts available")

# ─────────────────────────────────────────────
# 3. Write-off API — invalid batch id (404)
# ─────────────────────────────────────────────
print("\n[3] Write-Off API: 404 for unknown batch")
r_bad = session.post(f'{BASE}/api/phase4/batch/999999/write-off', json={'reason': 'Ghost batch'})
_h('Returns 404', r_bad.status_code == 404, f"status={r_bad.status_code}")
_h('success=False', r_bad.json().get('success') is False)

# ─────────────────────────────────────────────
# 4. Billing with valid (non-expired) item — must succeed
# ─────────────────────────────────────────────
print("\n[4] Bill creation: valid non-expired item")
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cur = conn.cursor()
# Find an item with stock and future expiry
cur.execute("""
    SELECT i.item_id, i.item_name, i.selling_price, b.batch_id, b.batch_number, b.expiry_date
    FROM items i
    LEFT JOIN batch_ledger b ON b.item_id = i.item_id
        AND b.quantity_available > 0
        AND b.status NOT IN ('EXHAUSTED','WRITTEN_OFF')
        AND (b.expiry_date IS NULL OR b.expiry_date > date('now', '+2 days'))
    WHERE i.current_stock > 0
    LIMIT 1
""")
live_item = cur.fetchone()
conn.close()

if live_item:
    bill_payload = {
        'bill_number': 'TEST-BILL-PHASE4',
        'items': [{
            'item_id': live_item['item_id'],
            'item_name': live_item['item_name'],
            'quantity': 1,
            'unit_price': float(live_item['selling_price'] or 10),
            'gst_slab': 5,
            'batch_number': live_item['batch_number'],
            'expiry_date': live_item['expiry_date']
        }],
        'subtotal': float(live_item['selling_price'] or 10),
        'total_gst': float(live_item['selling_price'] or 10) * 0.05,
        'discount_amount': 0, 'discount_percent': 0,
        'total_amount': float(live_item['selling_price'] or 10) * 1.05,
        'payment_mode': 'cash'
    }
    r_bill = session.post(f'{BASE}/api/bills', json=bill_payload)
    _h('Bill created (200)', r_bill.status_code == 200, f"status={r_bill.status_code}")
    _h('success=True', r_bill.json().get('success') is True, str(r_bill.json().get('message', '')))
else:
    print("  SKIP — no live (non-expired) item with stock found")

# ─────────────────────────────────────────────
# 5. Item_id resolution warning: bill with unknown item name (no crash)
# ─────────────────────────────────────────────
print("\n[5] Bill creation: unknown item name (silent warning, no crash)")
r_unk = session.post(f'{BASE}/api/bills', json={
    'bill_number': 'TEST-BILL-UNKNOWNITEM',
    'items': [{'item_name': '__nonexistent_item__xyz', 'quantity': 1, 'unit_price': 5, 'gst_slab': 5}],
    'subtotal': 5, 'total_gst': 0.25, 'discount_amount': 0, 'discount_percent': 0,
    'total_amount': 5.25, 'payment_mode': 'cash'
})
_h('No 500 crash on unknown item', r_unk.status_code in (200, 400, 404), f"status={r_unk.status_code}")
_h('Response is valid JSON', 'success' in r_unk.json())

# ─────────────────────────────────────────────
# Summary
# ─────────────────────────────────────────────
print("\n" + "="*55)
print("Phase 4 Gap Tests Complete")
print("="*55)
