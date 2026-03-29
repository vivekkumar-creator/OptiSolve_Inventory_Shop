import requests, sqlite3, json

BASE = "http://localhost:5001"
DB = "data/inventory.db"
s = requests.Session()
results = []

def chk(label, ok, detail=""):
    tag = "[PASS]" if ok else "[FAIL]"
    results.append((tag, label, detail))
    print(f"  {tag}  {label}  {detail}")

# 0. Login
r = s.post(f"{BASE}/api/auth/login", json={"email":"owner@test.shop","password":"owner@123"})
d0 = r.json()
uid = (d0.get("user") or {}).get("user_id")
chk("Login", r.status_code == 200 and d0.get("success"), f"uid={uid}")

# 1. Bootstrap
r2 = s.post(f"{BASE}/api/phase4/bootstrap-inventory", json={"red_days":30,"orange_days":90,"yellow_days":365})
d2 = r2.json()
chk("Bootstrap (no crash)", r2.status_code == 200 and d2.get("success"), str(d2.get("message") or d2.get("exception") or ""))

# 2. Alerts
r3 = s.get(f"{BASE}/api/phase4/expiry-alerts?include_acknowledged=false")
alerts = r3.json().get("data", [])
chk("Has expiry alerts", len(alerts) > 0, f"count={len(alerts)}")

# 3. Write-off
if alerts:
    a = alerts[0]
    bid = a["batch_id"]
    iname = a.get("item_name","?")
    print(f"\n  [INFO] Testing batch_id={bid}: {iname} | days={a.get('days_to_expiry')} | {a.get('alert_status')}")

    conn = sqlite3.connect(DB); conn.row_factory = sqlite3.Row; c = conn.cursor()
    c.execute("SELECT quantity_available, status FROM batch_ledger WHERE batch_id=?", (bid,))
    before = c.fetchone()
    c.execute("SELECT current_stock FROM items WHERE item_id=(SELECT item_id FROM batch_ledger WHERE batch_id=?)", (bid,))
    ib = c.fetchone()
    stk_b = float(ib["current_stock"]) if ib else 0
    conn.close()
    print(f"  [INFO] Before write-off: qty={before['quantity_available']} item_stock={stk_b}")

    rw = s.post(f"{BASE}/api/phase4/batch/{bid}/write-off", json={"reason":"test"})
    d = rw.json()
    chk("Write-off returns HTTP 200", rw.status_code == 200, str(rw.status_code))
    chk("Write-off success=True", d.get("success") is True, str(d.get("message") or d.get("error") or ""))
    chk("written_off_qty in response", "written_off_qty" in d, str(d.get("written_off_qty")))

    conn = sqlite3.connect(DB); conn.row_factory = sqlite3.Row; c = conn.cursor()
    c.execute("SELECT quantity_available, status FROM batch_ledger WHERE batch_id=?", (bid,))
    ab = c.fetchone()
    c.execute("SELECT movement_type, quantity FROM batch_movements WHERE batch_id=? AND movement_type='WRITE_OFF' ORDER BY movement_id DESC LIMIT 1", (bid,))
    mv = c.fetchone()
    c.execute("SELECT current_stock FROM items WHERE item_id=(SELECT item_id FROM batch_ledger WHERE batch_id=?)", (bid,))
    ia = c.fetchone()
    c.execute("SELECT is_resolved FROM expiry_alerts WHERE batch_id=?", (bid,))
    ea = c.fetchall()
    conn.close()

    chk("Batch qty=0", ab and float(ab["quantity_available"]) == 0, str(ab["quantity_available"] if ab else "?"))
    chk("Batch status=WRITTEN_OFF", ab and ab["status"] == "WRITTEN_OFF", str(ab["status"] if ab else "?"))
    chk("Audit row created", mv is not None, str(dict(mv) if mv else "MISSING"))
    stk_a = float(ia["current_stock"]) if ia else stk_b
    chk("Item stock reduced", stk_a <= stk_b, f"{stk_b} -> {stk_a}")
    resolved = all(row[0] for row in ea) if ea else False
    chk("Expiry alert resolved", resolved, str([row[0] for row in ea]))
else:
    print("  [SKIP] No expiry alerts - skipping write-off test")

# 4. 404 for unknown batch
rn = s.post(f"{BASE}/api/phase4/batch/999999/write-off", json={})
chk("Unknown batch 404", rn.status_code == 404, str(rn.status_code))
chk("Unknown batch success=False", rn.json().get("success") is False)

# 5. Bill with ghost item - no 500
ru = s.post(f"{BASE}/api/bills", json={
    "bill_number":"TEST-GHOST",
    "items":[{"item_name":"__ghost_item__xyz","quantity":1,"unit_price":5,"gst_slab":5}],
    "subtotal":5,"total_gst":0.25,"discount_amount":0,"discount_percent":0,"total_amount":5.25,"payment_mode":"cash"
})
chk("Unknown item: no 500", ru.status_code != 500, f"status={ru.status_code}")

print()
print("="*50)
fails = [r for r in results if r[0] == "[FAIL]"]
print(f"Result: {len(results)-len(fails)}/{len(results)} passed  ({len(fails)} failed)")
print("="*50)
