from database import InventoryDatabase
db = InventoryDatabase()
cur = db.conn.cursor()
cur.execute("SELECT item_id, item_name, expiry_date AS items_expiry, shelf_life_days FROM items WHERE user_id=21 LIMIT 5")
items = [dict(r) for r in cur.fetchall()]
for it in items:
    cur.execute("SELECT batch_number, expiry_date AS bl_expiry FROM batch_ledger WHERE item_id=? AND quantity_available>0 ORDER BY expiry_date ASC LIMIT 1", (it['item_id'],))
    bl = cur.fetchone()
    bl = dict(bl) if bl else {}
    print(f"{it['item_name'][:35]:35} items.expiry={str(it['items_expiry']):12} batch_expiry={str(bl.get('bl_expiry')):12} shelf_life={it['shelf_life_days']}")

# Also check get_all_items result
print()
rows = db.get_all_items(user_id=21)
for r in rows[:5]:
    print(f"{r['item_name'][:35]:35} expiry_date={str(r.get('expiry_date')):12} next_expiry_date={str(r.get('next_expiry_date')):12}")
