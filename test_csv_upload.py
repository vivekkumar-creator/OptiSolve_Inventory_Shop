"""
Test uploading the enhanced test_inventory_500.csv and verify
unit_type, pack_size, batch_ledger entries are saved correctly.
"""
import requests
from database import InventoryDatabase
from datetime import datetime

BASE = 'http://localhost:5000'
CSV_FILE = 'test_inventory_500.csv'
TODAY = datetime(2026, 3, 20)
PASS = '[PASS]'
FAIL = '[FAIL]'


def check(cond, label, extra=''):
    print(f'  {PASS if cond else FAIL} {label}' + (f'  ({extra})' if extra else ''))
    return cond


def main():
    s = requests.Session()

    # Login as fefo_tester
    r = s.post(f'{BASE}/api/auth/login', json={'email': 'fefo_tester@test.com', 'password': 'Test1234!'})
    uid = r.json().get('user', {}).get('user_id')
    check(r.json().get('success'), 'Login', f'uid={uid}')

    print('\n=== Upload enhanced CSV ===')
    with open(CSV_FILE, 'rb') as f:
        r = s.post(
            f'{BASE}/api/upload',
            files={'file': ('test_inventory_500.csv', f, 'text/csv')},
            data={'business_type': 'pharmacy'}
        )
    js = r.json()
    check(js.get('success'), 'Upload HTTP 200', r.status_code)
    check(js.get('data', {}).get('total_items', 0) > 400, 'Total items > 400',
          js.get('data', {}).get('total_items'))

    print('\n=== Verify DB entries ===')
    db = InventoryDatabase()
    c = db.conn.cursor()

    # Check unit_type / pack_size persisted
    c.execute("SELECT item_name, unit_type, pack_size FROM items WHERE user_id=? AND item_name='Paracetamol 500mg Tablets'", (uid,))
    row = c.fetchone()
    check(row and row['unit_type'] == 'tablet', 'Paracetamol unit_type=tablet',
          row['unit_type'] if row else 'NOT FOUND')
    check(row and row['pack_size'] == 10, 'Paracetamol pack_size=10',
          row['pack_size'] if row else 'NOT FOUND')

    c.execute("SELECT item_name, unit_type, pack_size FROM items WHERE user_id=? AND item_name='Nystatin Oral Suspension'", (uid,))
    row2 = c.fetchone()
    check(row2 and row2['unit_type'] == 'liquid', 'Nystatin unit_type=liquid',
          row2['unit_type'] if row2 else 'NOT FOUND')
    check(row2 and row2['pack_size'] == 1, 'Nystatin pack_size=1',
          row2['pack_size'] if row2 else 'NOT FOUND')

    c.execute("SELECT item_name, unit_type, pack_size FROM items WHERE user_id=? AND item_name='Salbutamol Inhaler 100mcg'", (uid,))
    row3 = c.fetchone()
    check(row3 and row3['unit_type'] == 'unit', 'Salbutamol unit_type=unit',
          row3['unit_type'] if row3 else 'NOT FOUND')

    # Check batch_ledger seeded
    c.execute("SELECT COUNT(*) as cnt FROM batch_ledger WHERE user_id=?", (uid,))
    total_batches = c.fetchone()['cnt']
    check(total_batches > 400, f'Batch ledger seeded ({total_batches} batches)', total_batches)

    # Check specific batch for Paracetamol
    c.execute("SELECT item_id FROM items WHERE user_id=? AND item_name='Paracetamol 500mg Tablets'", (uid,))
    para_row = c.fetchone()
    if para_row:
        c.execute("SELECT batch_number, quantity_available, selling_price_per_unit FROM batch_ledger WHERE user_id=? AND item_id=?",
                  (uid, para_row['item_id']))
        batch_row = c.fetchone()
        check(batch_row is not None, 'Paracetamol has batch_ledger entry')
        if batch_row:
            check('BN' in (batch_row['batch_number'] or ''), 'Batch number looks like BN****',
                  batch_row['batch_number'])
            check(batch_row['selling_price_per_unit'] and batch_row['selling_price_per_unit'] > 0,
                  'Paracetamol selling_price_per_unit stored',
                  batch_row['selling_price_per_unit'])

    # Check expiry alerts generated
    c.execute("SELECT COUNT(*) as cnt FROM expiry_alerts WHERE user_id=?", (uid,))
    alerts = c.fetchone()['cnt']
    check(alerts > 0, f'Expiry alerts generated ({alerts} alerts)', alerts)

    print('\n=== Expiry alert summary ===')
    c.execute("SELECT alert_status, COUNT(*) as n FROM expiry_alerts WHERE user_id=? GROUP BY alert_status", (uid,))
    for row in c.fetchall():
        print(f'  {row["alert_status"]:20s}: {row["n"]} alerts')

    print()


if __name__ == '__main__':
    main()
