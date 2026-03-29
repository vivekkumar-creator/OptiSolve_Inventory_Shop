"""
End-to-end test for Batch/Strip/FEFO feature.
Tests:
  1. Create two items in items table: Paracetamol (tablet, pack_size=10) & Cough Syrup (liquid)
  2. Create supplier
  3. Create GRN with 2 batches of Paracetamol (different expiry) and 1 Cough Syrup entry
  4. Finalize GRN -> verify batch_ledger quantities (strips -> tablets)
  5. Create a bill for 15 tablets (spans 2 batches) + 2 bottles
  6. Verify FEFO deduction: earlier batch exhausted first
  7. Verify items.current_stock decremented correctly
"""

import requests
import json
import sys
sys.path.insert(0, r'C:\Users\Vivek\Documents\Workspace\OptiSolve_Inventory_Shop')
from database import InventoryDatabase

BASE = 'http://localhost:5000'
EMAIL = 'fefo_tester@test.com'
PASSWORD = 'Test1234!'

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'

def check(cond, label, extra=''):
    status = PASS if cond else FAIL
    print(f'  [{status}] {label}' + (f' ({extra})' if extra else ''))
    return cond

def main():
    s = requests.Session()

    print('\n=== Step 0: Login ===')
    r = s.post(f'{BASE}/api/auth/login', json={'email': EMAIL, 'password': PASSWORD})
    ok = r.json().get('success')
    check(ok, 'Login successful')
    uid = r.json().get('user', {}).get('user_id')
    print(f'  user_id = {uid}')

    print('\n=== Step 1: Create items in DB ===')
    db = InventoryDatabase()
    c = db.conn.cursor()

    # Clean up old items first
    c.execute("DELETE FROM items WHERE user_id = ? AND item_name IN ('Paracetamol 500mg','Cough Syrup 100ml')", (uid,))
    db.conn.commit()

    c.execute(
        "INSERT INTO items (user_id, item_name, business_type, unit_cost, current_stock, reorder_point, unit_type, pack_size) "
        "VALUES (?, 'Paracetamol 500mg', 'pharmacy', 0, 0, 100, 'tablet', 10)", (uid,)
    )
    para_id = c.lastrowid
    c.execute(
        "INSERT INTO items (user_id, item_name, business_type, unit_cost, current_stock, reorder_point, unit_type, pack_size) "
        "VALUES (?, 'Cough Syrup 100ml', 'pharmacy', 0, 0, 20, 'liquid', 1)", (uid,)
    )
    cough_id = c.lastrowid
    db.conn.commit()
    check(para_id and cough_id, 'Items inserted', f'Paracetamol id={para_id}, CoughSyrup id={cough_id}')

    print('\n=== Step 2: Create supplier ===')
    r = s.post(f'{BASE}/api/suppliers', json={
        'name': 'MedSupply Co',
        'phone': '9988776655',
        'email': 'medsupply@test.com'
    })
    sup_ok = r.json().get('success')
    supplier_id = r.json().get('supplier_id')
    check(sup_ok, 'Supplier created', f'id={supplier_id}')

    print('\n=== Step 3: Create GRN with 3 items ===')
    # Paracetamol batch A: 5 strips, expiry 2026-06 (expires sooner)
    # Paracetamol batch B: 3 strips, expiry 2027-01 (expires later)
    # Cough Syrup: 4 bottles, single bottle pack
    grn_payload = {
        'supplier_id': supplier_id,
        'grn_date': '2026-03-20',
        'notes': 'FEFO E2E test',
        'items': [
            {
                'item_id': para_id,
                'quantity_received': 5,       # 5 strips
                'quantity_ordered': 5,
                'batch_number': 'PARA-BATCH-A',
                'mfd_date': '2025-06-01',
                'expiry_date': '2026-06-01',  # sooner expiry
                'unit_cost': 20.0,            # cost per strip
                'selling_price_per_unit': 2.5,  # selling price per tablet
                'pack_size': 10,
                'gst_slab': 12
            },
            {
                'item_id': para_id,
                'quantity_received': 3,       # 3 strips
                'quantity_ordered': 3,
                'batch_number': 'PARA-BATCH-B',
                'mfd_date': '2025-12-01',
                'expiry_date': '2027-01-01',  # later expiry
                'unit_cost': 22.0,
                'selling_price_per_unit': 2.8,  # different price per tablet
                'pack_size': 10,
                'gst_slab': 12
            },
            {
                'item_id': cough_id,
                'quantity_received': 4,       # 4 bottles
                'quantity_ordered': 4,
                'batch_number': 'COUGH-BATCH-A',
                'mfd_date': '2025-10-01',
                'expiry_date': '2027-10-01',
                'unit_cost': 55.0,
                'selling_price_per_unit': 80.0,  # selling price per bottle
                'pack_size': 1,
                'gst_slab': 5
            }
        ]
    }
    r = s.post(f'{BASE}/api/purchase/grn', json=grn_payload)
    grn_ok = r.json().get('success')
    grn_id = r.json().get('grn_id')
    check(grn_ok, 'GRN created (draft)', f'grn_id={grn_id}')

    print('\n=== Step 4: Finalize GRN ===')
    r = s.put(f'{BASE}/api/purchase/grn/{grn_id}/finalize', json={})
    fin_ok = r.json().get('success')
    check(fin_ok, 'GRN finalized', r.json().get('message', r.text[:100]))

    print('\n=== Step 5: Verify batch_ledger ===')
    c.execute(
        "SELECT batch_number, quantity_available, selling_price_per_unit, pack_size, expiry_date "
        "FROM batch_ledger WHERE user_id = ? AND item_id = ? ORDER BY expiry_date",
        (uid, para_id)
    )
    para_batches = [dict(row) for row in c.fetchall()]
    print(f'  Paracetamol batches: {json.dumps(para_batches, indent=4)}')
    # Batch A: 5 strips × 10 = 50 tablets
    batch_a = next((b for b in para_batches if b['batch_number'] == 'PARA-BATCH-A'), None)
    batch_b = next((b for b in para_batches if b['batch_number'] == 'PARA-BATCH-B'), None)
    check(batch_a and batch_a['quantity_available'] == 50, 'Batch A: 5 strips × 10 = 50 tablets',
          f"got {batch_a['quantity_available'] if batch_a else 'NOT FOUND'}")
    check(batch_a and batch_a['selling_price_per_unit'] == 2.5, 'Batch A: selling_price = 2.5/tab',
          f"got {batch_a['selling_price_per_unit'] if batch_a else 'NOT FOUND'}")
    check(batch_b and batch_b['quantity_available'] == 30, 'Batch B: 3 strips × 10 = 30 tablets',
          f"got {batch_b['quantity_available'] if batch_b else 'NOT FOUND'}")

    c.execute(
        "SELECT batch_number, quantity_available, selling_price_per_unit FROM batch_ledger "
        "WHERE user_id = ? AND item_id = ?",
        (uid, cough_id)
    )
    cough_batches = [dict(row) for row in c.fetchall()]
    print(f'  Cough Syrup batches: {json.dumps(cough_batches, indent=4)}')
    check(cough_batches and cough_batches[0]['quantity_available'] == 4.0,
          'Cough Syrup: 4 × 1 = 4 bottles', f"got {cough_batches[0]['quantity_available'] if cough_batches else 'NOT FOUND'}")

    print('\n=== Step 6: Verify items.current_stock after GRN ===')
    c.execute("SELECT current_stock FROM items WHERE item_id = ?", (para_id,))
    para_stock = c.fetchone()['current_stock']
    c.execute("SELECT current_stock FROM items WHERE item_id = ?", (cough_id,))
    cough_stock = c.fetchone()['current_stock']
    check(para_stock == 80, 'Para current_stock = 80 tablets (8 strips × 10)', f'got {para_stock}')
    check(cough_stock == 4, 'Cough current_stock = 4 bottles', f'got {cough_stock}')

    print('\n=== Step 7: Create bill (15 tablets Paracetamol + 2 bottles Cough Syrup) ===')
    # 15 tablets: should exhaust Batch A (50 available), deduct 15 from Batch A
    bill_payload = {
        'bill_number': 'BILL-E2E-001',
        'payment_mode': 'cash',
        'subtotal': 15 * 2.5 + 2 * 80.0,
        'total_gst': (15 * 2.5 * 12/100) + (2 * 80 * 5/100),
        'discount_amount': 0,
        'total_amount': 15 * 2.5 + 2 * 80.0 + (15 * 2.5 * 12/100) + (2 * 80 * 5/100),
        'items': [
            {
                'item_id': para_id,
                'item_name': 'Paracetamol 500mg',
                'quantity': 15,
                'unit_price': 2.5,
                'gst_slab': 12,
                'batch_number': 'PARA-BATCH-A',
                'expiry_date': '2026-06-01'
            },
            {
                'item_id': cough_id,
                'item_name': 'Cough Syrup 100ml',
                'quantity': 2,
                'unit_price': 80.0,
                'gst_slab': 5,
                'batch_number': 'COUGH-BATCH-A',
                'expiry_date': '2027-10-01'
            }
        ]
    }
    r = s.post(f'{BASE}/api/bills', json=bill_payload)
    bill_ok = r.json().get('success')
    bill_id = r.json().get('bill_id')
    check(bill_ok, 'Bill created', f'bill_id={bill_id}, msg={r.json().get("message",r.text[:100])}')

    print('\n=== Step 8: Verify FEFO deduction in batch_ledger ===')
    c.execute(
        "SELECT batch_number, quantity_available, status FROM batch_ledger "
        "WHERE user_id = ? AND item_id = ? ORDER BY expiry_date",
        (uid, para_id)
    )
    para_batches_after = [dict(row) for row in c.fetchall()]
    print(f'  Paracetamol batches after bill: {json.dumps(para_batches_after, indent=4)}')
    a_after = next((b for b in para_batches_after if b['batch_number'] == 'PARA-BATCH-A'), None)
    b_after = next((b for b in para_batches_after if b['batch_number'] == 'PARA-BATCH-B'), None)
    check(a_after and a_after['quantity_available'] == 35,
          'FEFO: Batch A deducted by 15 → 35 remaining', f"got {a_after['quantity_available'] if a_after else 'NOT FOUND'}")
    check(b_after and b_after['quantity_available'] == 30,
          'FEFO: Batch B untouched → still 30', f"got {b_after['quantity_available'] if b_after else 'NOT FOUND'}")

    c.execute(
        "SELECT batch_number, quantity_available FROM batch_ledger WHERE user_id = ? AND item_id = ?",
        (uid, cough_id)
    )
    cough_after = [dict(row) for row in c.fetchall()]
    print(f'  Cough Syrup batches after bill: {json.dumps(cough_after, indent=4)}')
    check(cough_after and cough_after[0]['quantity_available'] == 2.0,
          'Cough: 4 - 2 = 2 bottles remaining', f"got {cough_after[0]['quantity_available'] if cough_after else 'NOT FOUND'}")

    print('\n=== Step 9: Verify items.current_stock after billing ===')
    c.execute("SELECT current_stock FROM items WHERE item_id = ?", (para_id,))
    para_stock_after = c.fetchone()['current_stock']
    c.execute("SELECT current_stock FROM items WHERE item_id = ?", (cough_id,))
    cough_stock_after = c.fetchone()['current_stock']
    print(f'  Paracetamol stock: {para_stock_after}, Cough Syrup stock: {cough_stock_after}')
    check(para_stock_after == 65, 'Para: 80 - 15 = 65 tabs', f'got {para_stock_after}')
    check(cough_stock_after == 2, 'Cough: 4 - 2 = 2 btl', f'got {cough_stock_after}')

    print('\n=== Step 10: Bill for 60 tablets (spans 2 batches) ===')
    # Paracetamol: 60 tablets needed, Batch A has 35, Batch B has 30
    # FEFO: take all 35 from A, then 25 from B
    bill2 = {
        'bill_number': 'BILL-E2E-002',
        'payment_mode': 'cash',
        'subtotal': 60 * 2.5,
        'total_gst': 60 * 2.5 * 12/100,
        'discount_amount': 0,
        'total_amount': 60 * 2.5 * 1.12,
        'items': [
            {
                'item_id': para_id,
                'item_name': 'Paracetamol 500mg',
                'quantity': 60,
                'unit_price': 2.5,
                'gst_slab': 12,
                'batch_number': '',
                'expiry_date': ''
            }
        ]
    }
    r2 = s.post(f'{BASE}/api/bills', json=bill2)
    bill2_ok = r2.json().get('success')
    check(bill2_ok, 'Bill 2 created (60 tablets across batches)', r2.json().get('message', r2.text[:100]))

    c.execute(
        "SELECT batch_number, quantity_available, status FROM batch_ledger "
        "WHERE user_id = ? AND item_id = ? ORDER BY expiry_date",
        (uid, para_id)
    )
    para_final = [dict(row) for row in c.fetchall()]
    print(f'  Paracetamol batches after bill 2: {json.dumps(para_final, indent=4)}')
    a_final = next((b for b in para_final if b['batch_number'] == 'PARA-BATCH-A'), None)
    b_final = next((b for b in para_final if b['batch_number'] == 'PARA-BATCH-B'), None)
    check(a_final and a_final['quantity_available'] == 0,
          'Batch A EXHAUSTED (35 - 35 = 0)', f"got {a_final['quantity_available'] if a_final else 'NOT FOUND'}")
    check(a_final and a_final['status'] == 'EXHAUSTED',
          'Batch A status = EXHAUSTED', f"got {a_final['status'] if a_final else 'NOT FOUND'}")
    check(b_final and b_final['quantity_available'] == 5,
          'Batch B: 30 - 25 = 5 remaining', f"got {b_final['quantity_available'] if b_final else 'NOT FOUND'}")

    c.execute("SELECT current_stock FROM items WHERE item_id = ?", (para_id,))
    para_final_stock = c.fetchone()['current_stock']
    check(para_final_stock == 5, 'Para final stock = 5 tabs', f'got {para_final_stock}')

    print('\n=== DONE ===\n')


if __name__ == '__main__':
    main()
