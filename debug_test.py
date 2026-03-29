import requests, sqlite3, json

s = requests.Session()
out = []

r = s.post("http://localhost:5000/api/auth/login", json={"email":"owner@test.shop","password":"owner@123"})
uid = r.json().get("user", {}).get("user_id")
out.append(f"Login: {r.status_code} success={r.json().get('success')} user_id={uid}")

r2 = s.post("http://localhost:5000/api/phase4/bootstrap-inventory", json={"red_days":30,"orange_days":90,"yellow_days":365})
out.append(f"Bootstrap: {r2.status_code} {json.dumps(r2.json())[:200]}")

r3 = s.get("http://localhost:5000/api/phase4/expiry-alerts?include_acknowledged=false")
alerts = r3.json().get("data", [])
out.append(f"Alerts: count={len(alerts)}")
if alerts:
    a = alerts[0]
    out.append(f"Alert0 batch_id={a.get('batch_id')} item={a.get('item_name')} days={a.get('days_to_expiry')} status={a.get('alert_status')}")

    rw = s.post(f"http://localhost:5000/api/phase4/batch/{a['batch_id']}/write-off", json={"reason":"test"})
    out.append(f"WriteOff: {rw.status_code} {rw.json()}")

    conn = sqlite3.connect("data/inventory.db")
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT quantity_available, status FROM batch_ledger WHERE batch_id=?", (a["batch_id"],))
    b = c.fetchone()
    out.append(f"BatchAfter: qty={b['quantity_available']} status={b['status']}")
    c.execute("SELECT movement_type, quantity FROM batch_movements WHERE batch_id=? AND movement_type='WRITE_OFF' ORDER BY movement_id DESC LIMIT 1", (a["batch_id"],))
    m = c.fetchone()
    out.append(f"AuditRow: {dict(m) if m else 'MISSING'}")
    conn.close()

rn = s.post("http://localhost:5000/api/phase4/batch/999999/write-off", json={})
out.append(f"Unknown batch: {rn.status_code} success={rn.json().get('success')}")

ru = s.post("http://localhost:5000/api/bills", json={"bill_number":"TEST-UNK","items":[{"item_name":"__ghost__","quantity":1,"unit_price":5,"gst_slab":5}],"subtotal":5,"total_gst":0.25,"discount_amount":0,"discount_percent":0,"total_amount":5.25,"payment_mode":"cash"})
out.append(f"UnknownItem bill: {ru.status_code} success={ru.json().get('success')}")

with open("debug_out.txt","w") as f:
    f.write("\n".join(out))
print("DONE")
