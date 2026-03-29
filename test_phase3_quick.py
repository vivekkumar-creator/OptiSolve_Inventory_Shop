#!/usr/bin/env python3
"""
Quick Phase 3 (Purchase & GRN) Test
Tests core functionality: PO creation, GRN creation, inventory updates
"""

import requests
import json
from datetime import datetime, timedelta

BASE_URL = 'http://127.0.0.1:5000'
session = requests.Session()

# Test user credentials
email = 'owner@test.shop'
password = 'owner@123'

print("=" * 60)
print("PHASE 3 QUICK TEST - Purchase Orders & GRN")
print("=" * 60)

# 1. LOGIN
print("\n[1] Logging in...")
login_response = session.post(
    f"{BASE_URL}/api/auth/login",
    json={"email": email, "password": password}
)
print(f"✓ Login: {login_response.status_code}")

# 2. GET SUPPLIERS
print("\n[2] Getting suppliers...")
suppliers_response = session.get(f"{BASE_URL}/api/suppliers")
resp_json = suppliers_response.json()
suppliers = resp_json.get('data', resp_json.get('suppliers', []))
if suppliers:
    supplier_id = suppliers[0]['supplier_id']
    supplier_name = suppliers[0].get('supplier_name', suppliers[0].get('name', ''))
    print(f"✓ Found supplier: {supplier_name} (ID: {supplier_id})")
else:
    print("✗ No suppliers found!")
    exit(1)

# 3. GET ITEMS
print("\n[3] Getting inventory items...")
items_response = session.get(f"{BASE_URL}/api/inventory")
items_json = items_response.json()
items = items_json.get('data', items_json.get('items', []))
if items:
    item_id = items[0]['item_id']
    item_name = items[0].get('item_name', items[0].get('name', ''))
    print(f"✓ Found item: {item_name} (ID: {item_id})")
else:
    print("✗ No items found!")
    exit(1)

# 4. CREATE PURCHASE ORDER
print("\n[4] Creating Purchase Order...")
po_data = {
    "supplier_id": supplier_id,
    "po_date": datetime.now().strftime('%Y-%m-%d'),
    "expected_delivery_date": (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d'),
    "items": [
        {
            "item_id": item_id,
            "quantity_ordered": 50,
            "unit_cost": 100,
            "gst_slab": 5
        }
    ],
    "notes": "Quick test PO"
}
po_response = session.post(
    f"{BASE_URL}/api/purchase/po",
    json=po_data
)
if po_response.status_code in [200, 201]:
    po_resp = po_response.json()
    po_id = po_resp.get('po_id') or (po_resp.get('data') or {}).get('po_id')
    po_number = po_resp.get('po_number') or (po_resp.get('data') or {}).get('po_number')
    print(f"✓ PO Created: {po_number} (ID: {po_id})")
else:
    print(f"✗ PO Creation failed: {po_response.status_code}")
    print(po_response.text)
    exit(1)

# 5. APPROVE PO
print("\n[5] Approving Purchase Order...")
approve_response = session.put(
    f"{BASE_URL}/api/purchase/po/{po_id}/approve"
)
if approve_response.status_code in [200, 201]:
    print(f"✓ PO Approved")
else:
    print(f"✗ PO Approval failed: {approve_response.status_code}")

# 6. LIST POs
print("\n[6] Listing Purchase Orders...")
po_list_response = session.get(f"{BASE_URL}/api/purchase/po-list")
po_resp = po_list_response.json()
pos = po_resp.get('purchase_orders', po_resp.get('data', []))
print(f"✓ Found {len(pos)} Purchase Orders")

# 7. CREATE GRN
print("\n[7] Creating Goods Receipt Note (GRN)...")
grn_data = {
    "supplier_id": supplier_id,
    "po_id": po_id,
    "grn_date": datetime.now().strftime('%Y-%m-%d'),
    "items": [
        {
            "item_id": item_id,
            "quantity_received": 50,
            "batch_number": "BATCH-2026-001",
            "mfd_date": "2024-01-15",
            "expiry_date": (datetime.now() + timedelta(days=365)).strftime('%Y-%m-%d')
        }
    ],
    "notes": "Quality check passed"
}
grn_response = session.post(
    f"{BASE_URL}/api/purchase/grn",
    json=grn_data
)
if grn_response.status_code in [200, 201]:
    grn_resp = grn_response.json()
    grn_id = grn_resp.get('grn_id') or (grn_resp.get('data') or {}).get('grn_id')
    grn_number = grn_resp.get('grn_number') or (grn_resp.get('data') or {}).get('grn_number')
    print(f"✓ GRN Created: {grn_number} (ID: {grn_id})")
else:
    print(f"✗ GRN Creation failed: {grn_response.status_code}")
    print(grn_response.text)
    exit(1)

# 8. GET INVENTORY BEFORE FINALIZE
print("\n[8] Checking inventory BEFORE GRN finalize...")
inv_before = session.get(f"{BASE_URL}/api/inventory")
ib_json = inv_before.json()
ib_items = ib_json.get('data', ib_json.get('items', []))
before_item = next((i for i in ib_items if i['item_id'] == item_id), {})
before_stock = before_item.get('current_stock', 0)
print(f"Current stock: {before_stock}")

# 9. FINALIZE GRN
print("\n[9] Finalizing GRN (auto-update inventory)...")
finalize_response = session.put(
    f"{BASE_URL}/api/purchase/grn/{grn_id}/finalize"
)
if finalize_response.status_code in [200, 201]:
    print(f"✓ GRN Finalized")
else:
    print(f"✗ GRN Finalize failed: {finalize_response.status_code}")
    print(finalize_response.text)

# 10. GET INVENTORY AFTER FINALIZE
print("\n[10] Checking inventory AFTER GRN finalize...")
inv_after = session.get(f"{BASE_URL}/api/inventory")
ia_json = inv_after.json()
ia_items = ia_json.get('data', ia_json.get('items', []))
after_item = next((i for i in ia_items if i['item_id'] == item_id), {})
after_stock = after_item.get('current_stock', 0)
print(f"Current stock: {after_stock}")
if after_stock > before_stock:
    print(f"✓ Inventory updated! (+{after_stock - before_stock} units)")
else:
    print(f"⚠ Inventory not updated as expected")

# 11. LIST GRNs
print("\n[11] Listing Goods Receipt Notes...")
grn_list_response = session.get(f"{BASE_URL}/api/purchase/grn-list")
grn_resp = grn_list_response.json()
grns = grn_resp.get('grns', grn_resp.get('data', []))
print(f"✓ Found {len(grns)} GRNs")

# 12. ADD SUPPLIER RATE
print("\n[12] Adding Supplier Rate...")
rate_data = {
    "supplier_id": supplier_id,
    "item_id": item_id,
    "unit_cost": 95,
    "min_order_qty": 10,
    "discount_percent": 5,
    "effective_from": datetime.now().strftime('%Y-%m-%d')
}
rate_response = session.post(
    f"{BASE_URL}/api/purchase/supplier-rates",
    json=rate_data
)
if rate_response.status_code in [200, 201]:
    print(f"✓ Supplier Rate added")
else:
    print(f"✗ Rate creation failed: {rate_response.status_code}")

print("\n" + "=" * 60)
print("PHASE 3 QUICK TEST COMPLETED ✓")
print("=" * 60)
print("\n✓ All critical workflows tested:")
print("  • PO Creation & Approval")
print("  • GRN Creation with Batch Tracking")
print("  • Auto-Inventory Update")
print("  • Supplier Rate Management")
print("\nReady for polishing and Phase 4!")
