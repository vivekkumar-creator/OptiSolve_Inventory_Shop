"""
Enhances test_inventory_500.csv with pharmacy-specific columns:
  - unit_type        : tablet | liquid | unit
  - pack_size        : tablets per strip (10/15) for tablets; 1 for others
  - batch_number     : BN{YYMM}-{item_id}
  - mfd_date         : expiry_date - shelf_life_days
  - selling_price_per_unit : per-tablet / per-bottle selling price (30% margin over cost)

Also refreshes expired dates so the file gives a realistic mix for expiry alerts:
  - ~8 items already expired (for expired-stock alerts)
  - ~12 items expiring within 90 days (near-expiry warnings)
  - rest have future dates spread over 1-3 years
"""

import csv
import re
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta  # fallback manual if not available

TODAY = datetime(2026, 3, 20)

# ---------------------------------------------------------------------------
# Classification rules
# ---------------------------------------------------------------------------
def classify_item(item_name: str):
    """Returns (unit_type, pack_size) for an item."""
    n = item_name.lower()

    # --- Liquid / suspension / solution ---
    if any(k in n for k in ['oral suspension', 'nebulizer solution', 'syrup']):
        return 'liquid', 1
    if 'nasal spray' in n:
        return 'liquid', 1

    # --- Injectable / injection ---
    if 'injection' in n:
        return 'unit', 1

    # --- Inhalers ---
    if 'inhaler' in n:
        return 'unit', 1

    # --- Topicals, creams, patches, sprays without nasal ---
    if any(k in n for k in ['cream', ' gel', 'ointment', 'lotion']):
        return 'unit', 1
    if 'patch' in n:
        return 'unit', 5   # patches usually come in a pack of 5

    # --- Bulk sports / powder / food-like ---
    if any(k in n for k in ['300g', '500g', '25g', 'pre-workout', 'creatine', 'whey protein',
                             'protein bar', 'energy gel', 'electrolyte', 'recovery']):
        return 'unit', 1

    # --- Fish/plant oils that come as capsules ---
    if 'fish oil' in n or 'evening primrose' in n:
        return 'tablet', 10

    # --- Generic oils (liquid bottles) ---
    if 'oil' in n:
        return 'liquid', 1

    # --- Tablets / capsules (most common) ---
    if any(k in n for k in ['tablet', 'tablets', 'capsule', 'capsules']):
        # Specific pack sizes used in India
        if '500mg' in n and 'antibiotic' not in n:
            return 'tablet', 10
        return 'tablet', 10

    # Default
    return 'unit', 1


# ---------------------------------------------------------------------------
# Batch number & MFD date helpers
# ---------------------------------------------------------------------------
def make_batch(item_id: str, expiry: str) -> str:
    try:
        dt = datetime.strptime(expiry, '%Y-%m-%d')
        return f"BN{dt.strftime('%y%m')}-{item_id}"
    except Exception:
        return f"BN0000-{item_id}"


def calc_mfd(expiry: str, shelf_days: str) -> str:
    try:
        dt = datetime.strptime(expiry, '%Y-%m-%d')
        days = int(float(shelf_days)) if shelf_days else 365
        mfd = dt - timedelta(days=days)
        return mfd.strftime('%Y-%m-%d')
    except Exception:
        return '2024-01-01'


def selling_price(unit_cost: str, unit_type: str, pack_size: int) -> float:
    try:
        cost = float(unit_cost)
    except Exception:
        cost = 0.0
    if unit_type == 'tablet':
        # unit_cost in CSV is per STRIP; selling price is per TABLET
        return round((cost * 1.3) / pack_size, 2)
    else:
        # per unit / bottle
        return round(cost * 1.3, 2)


# ---------------------------------------------------------------------------
# Expiry refresh: give a realistic near/future distribution
# ---------------------------------------------------------------------------
def refresh_expiry(idx: int, original_expiry: str, shelf_days_str: str, total: int) -> str:
    """
    Returns a new expiry date.
    Distribution (based on index bucket):
      - Indices 0-7   → already expired  : 1-4 months ago
      - Indices 8-19  → near-expiry      : 15-85 days from today
      - Indices 20-60 → medium-term      : 3-12 months from today
      - Indices 61+   → long-term        : 12-36 months from today
    If the original date is already in the future (>= today), keep it.
    """
    try:
        orig = datetime.strptime(original_expiry, '%Y-%m-%d')
    except Exception:
        orig = TODAY - timedelta(days=30)

    # Keep future dates as-is
    if orig >= TODAY:
        return original_expiry

    # Refresh expired dates based on bucket
    if idx < 8:
        # Already expired: 30-150 days ago
        delta = timedelta(days=30 + idx * 17)
        return (TODAY - delta).strftime('%Y-%m-%d')
    elif idx < 20:
        # Near expiry: 15-85 days ahead
        delta = timedelta(days=15 + (idx - 8) * 6)
        return (TODAY + delta).strftime('%Y-%m-%d')
    elif idx < 60:
        # 3-12 months
        months = 3 + ((idx - 20) % 9)
        try:
            from dateutil.relativedelta import relativedelta as rdelta
            return (TODAY + rdelta(months=months)).strftime('%Y-%m-%d')
        except ImportError:
            return (TODAY + timedelta(days=months * 30)).strftime('%Y-%m-%d')
    else:
        # 12-36 months
        months = 12 + ((idx - 60) % 24)
        try:
            from dateutil.relativedelta import relativedelta as rdelta
            return (TODAY + rdelta(months=months)).strftime('%Y-%m-%d')
        except ImportError:
            return (TODAY + timedelta(days=months * 30)).strftime('%Y-%m-%d')


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    input_file = 'test_inventory_500.csv'
    output_file = 'test_inventory_500.csv'  # overwrite in place

    with open(input_file, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        orig_fieldnames = reader.fieldnames or []

    new_fields = ['unit_type', 'pack_size', 'batch_number', 'mfd_date', 'selling_price_per_unit']
    # Only add fields that don't already exist
    existing_extras = [f for f in new_fields if f in orig_fieldnames]
    extra_fields = [f for f in new_fields if f not in orig_fieldnames]
    all_fields = orig_fieldnames + extra_fields

    seen_ids = {}  # deduplicate: MED053 appears twice
    enhanced = []
    expired_idx = 0  # counter only for expired items (for bucket assignment)

    for row in rows:
        item_id = row.get('item_id', '').strip()
        item_name = row.get('item_name', '').strip()

        # Deduplicate: append suffix to second occurrence
        if item_id in seen_ids:
            seen_ids[item_id] += 1
            row['item_id'] = f"{item_id}B"
            item_id = row['item_id']
        else:
            seen_ids[item_id] = 1

        # Classify
        unit_type, pack_size = classify_item(item_name)

        # Refresh expiry for expired items
        orig_expiry = row.get('expiry_date', '').strip()
        shelf_days = row.get('shelf_life_days', '365').strip()
        try:
            exp_dt = datetime.strptime(orig_expiry, '%Y-%m-%d')
            if exp_dt < TODAY:
                new_expiry = refresh_expiry(expired_idx, orig_expiry, shelf_days, len(rows))
                expired_idx += 1
            else:
                new_expiry = orig_expiry
        except Exception:
            new_expiry = orig_expiry

        row['expiry_date'] = new_expiry

        batch = make_batch(item_id, new_expiry)
        mfd = calc_mfd(new_expiry, shelf_days)
        sell_price = selling_price(row.get('unit_cost', '0'), unit_type, pack_size)

        row['unit_type'] = unit_type
        row['pack_size'] = pack_size
        row['batch_number'] = batch
        row['mfd_date'] = mfd
        row['selling_price_per_unit'] = sell_price

        enhanced.append(row)

    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=all_fields)
        writer.writeheader()
        writer.writerows(enhanced)

    # Summary
    types = {}
    for r in enhanced:
        t = r['unit_type']
        types[t] = types.get(t, 0) + 1

    expired_count = sum(
        1 for r in enhanced
        if r.get('expiry_date') and datetime.strptime(r['expiry_date'], '%Y-%m-%d') < TODAY
    )
    near_expiry = sum(
        1 for r in enhanced
        if r.get('expiry_date') and TODAY <= datetime.strptime(r['expiry_date'], '%Y-%m-%d') <= TODAY + timedelta(days=90)
    )

    print(f"\n✅ Enhanced {len(enhanced)} items -> {output_file}")
    print(f"   Unit types   : {types}")
    print(f"   Expired now  : {expired_count} items")
    print(f"   Near-expiry (<90 days): {near_expiry} items")
    print(f"   Future (safe): {len(enhanced) - expired_count - near_expiry} items")
    print(f"\n   Sample rows:")
    for r in enhanced[:3]:
        print(f"   {r['item_id']:8s} | {r['item_name'][:35]:35s} | {r['unit_type']:7s} | "
              f"pack={r['pack_size']:2} | sell=₹{r['selling_price_per_unit']:5} | "
              f"expiry={r['expiry_date']} | batch={r['batch_number']}")


if __name__ == '__main__':
    main()
