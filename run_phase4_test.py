import requests, sqlite3, time

BASE = "http://localhost:5001"
DB = "data/inventory.db"
s = requests.Session()
results = []

def chk(label, ok, detail=""):
    tag = "[PASS]" if ok else "[FAIL]"
    results.append((tag, label, detail))
    print(f"  {tag}  {label}  {detail}")

# 0. Login
r = s.post(BASE + "/api/auth/login", json={"email": "fefo_tester@test.com", "password": "Test1234!"})
d0 = r.json()
user_info = d0.get("user") or {}
uid = user_info.get("user_id")
chk("Login", r.status_code == 200 and d0.get("success"), "uid=" + str(uid))

# 1. Bootstrap
r2 = s.post(BASE + "/api/phase4/bootstrap-inventory",
            json={"red_days": 30, "orange_days": 90, "yellow_days": 365})
d2 = r2.json()
chk("Bootstrap (no crash)", r2.status_code == 200 and d2.get("success"),
    str(d2.get("message") or d2.get("exception") or ""))

# 2. Expiry alerts
r3 = s.get(BASE + "/api/phase4/expiry-alerts?include_acknowledged=false")
alerts = r3.json().get("data", [])
chk("Has expiry alerts", len(alerts) > 0, "count=" + str(len(alerts)))

# 3. Write-off: functional test
if alerts:
    a = alerts[0]
    bid = a["batch_id"]
    iname = a.get("item_name", "?")
    print("\n  [INFO] batch_id=%d  item=%s  days=%s  status=%s" % (
        bid, iname, a.get("days_to_expiry"), a.get("alert_status")))

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT quantity_available, status FROM batch_ledger WHERE batch_id=?", (bid,))
    before = c.fetchone()
    c.execute("SELECT item_id FROM batch_ledger WHERE batch_id=?", (bid,))
    item_row = c.fetchone()
    iid = item_row["item_id"] if item_row else None
    c.execute("SELECT current_stock FROM items WHERE item_id=?", (iid,))
    ib = c.fetchone()
    stk_b = float(ib["current_stock"]) if ib else 0.0
    conn.close()
    print("  [INFO] Before: qty=%s  item_stock=%s" % (before["quantity_available"] if before else "?", stk_b))

    rw = s.post(BASE + "/api/phase4/batch/" + str(bid) + "/write-off",
                json={"reason": "test"})
    d = rw.json()
    chk("Write-off HTTP 200", rw.status_code == 200, str(rw.status_code))
    chk("Write-off success=True", d.get("success") is True,
        str(d.get("message") or d.get("error") or ""))
    chk("written_off_qty in response", "written_off_qty" in d, str(d.get("written_off_qty")))

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT quantity_available, status FROM batch_ledger WHERE batch_id=?", (bid,))
    ab = c.fetchone()
    c.execute(
        "SELECT movement_type, quantity FROM batch_movements"
        " WHERE batch_id=? AND movement_type='WRITE_OFF'"
        " ORDER BY movement_id DESC LIMIT 1", (bid,))
    mv = c.fetchone()
    c.execute("SELECT current_stock FROM items WHERE item_id=?", (iid,))
    ia = c.fetchone()
    stk_a = float(ia["current_stock"]) if ia else stk_b
    c.execute("SELECT is_resolved FROM expiry_alerts WHERE batch_id=?", (bid,))
    ea = c.fetchall()
    conn.close()

    chk("Batch qty=0", ab and float(ab["quantity_available"]) == 0,
        str(ab["quantity_available"] if ab else "?"))
    chk("Batch status=WRITTEN_OFF", ab and ab["status"] == "WRITTEN_OFF",
        str(ab["status"] if ab else "?"))
    chk("Audit row in batch_movements", mv is not None,
        str(dict(mv) if mv else "MISSING"))
    chk("Item stock reduced", stk_a <= stk_b,
        "%s -> %s" % (stk_b, stk_a))
    resolved = all(row[0] for row in ea) if ea else False
    chk("Expiry alerts resolved", resolved, str([row[0] for row in ea]))
else:
    print("  [SKIP] No expiry alerts available")

# 4. 404 for unknown batch
rn = s.post(BASE + "/api/phase4/batch/999999/write-off", json={})
chk("Unknown batch -> 404", rn.status_code == 404, str(rn.status_code))
chk("Unknown batch success=False", rn.json().get("success") is False)

# 5. Bill with unresolvable item name — must not crash with 500
ru = s.post(BASE + "/api/bills", json={
    "bill_number": "TEST-GHOST-" + str(int(time.time())),
    "items": [{"item_name": "__ghost_item__xyz", "quantity": 1,
               "unit_price": 5, "gst_slab": 5}],
    "subtotal": 5, "total_gst": 0.25,
    "discount_amount": 0, "discount_percent": 0,
    "total_amount": 5.25, "payment_mode": "cash"
})
chk("Ghost item bill: no 500", ru.status_code != 500, "status=" + str(ru.status_code))

print("")
print("=" * 50)
fails = [r for r in results if r[0] == "[FAIL]"]
print("Result: %d/%d passed  (%d failed)" % (len(results) - len(fails), len(results), len(fails)))
print("=" * 50)
