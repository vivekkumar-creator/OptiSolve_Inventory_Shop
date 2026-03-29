"""
Database models for persistent inventory tracking
SQLite database for storing inventory, transactions, and alerts
"""

import sqlite3
import json
from datetime import datetime, timedelta
import os


class InventoryDatabase:
    """Manage inventory database operations"""
    
    def __init__(self, db_path='data/inventory.db'):
        """Initialize database connection"""
        self.db_path = db_path
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.create_tables()
    
    def create_tables(self):
        """Create database tables if they don't exist"""
        cursor = self.conn.cursor()

        # Users table - authentication and account details
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                business_name TEXT,
                is_active INTEGER DEFAULT 1,
                last_login TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Items table - master inventory list
        # Items table - per-user inventory (user_id scopes each shop's data)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS items (
                item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                item_name TEXT NOT NULL,
                business_type TEXT,
                unit_cost REAL,
                eoq REAL,
                reorder_point REAL,
                safety_stock REAL,
                current_stock REAL DEFAULT 0,
                min_stock REAL,
                max_stock REAL,
                shelf_life_days INTEGER,
                expiry_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(item_name, user_id)
            )
        ''')

        # Backward-compatible migration for existing databases
        cursor.execute("PRAGMA table_info(items)")
        item_columns = [row[1] for row in cursor.fetchall()]
        if 'expiry_date' not in item_columns:
            cursor.execute('ALTER TABLE items ADD COLUMN expiry_date DATE')
        # Extended inventory columns
        _new_item_cols = {
            'ordering_cost': 'ALTER TABLE items ADD COLUMN ordering_cost REAL',
            'holding_cost':  'ALTER TABLE items ADD COLUMN holding_cost REAL',
            'category':      'ALTER TABLE items ADD COLUMN category TEXT',
            'supplier':      'ALTER TABLE items ADD COLUMN supplier TEXT',
            'demand':        'ALTER TABLE items ADD COLUMN demand REAL',
            'demand_source': 'ALTER TABLE items ADD COLUMN demand_source TEXT',
            'strategy_used': 'ALTER TABLE items ADD COLUMN strategy_used TEXT',
            'orders_per_year':    'ALTER TABLE items ADD COLUMN orders_per_year REAL',
            'total_annual_cost':  'ALTER TABLE items ADD COLUMN total_annual_cost REAL',
            'unit_type':     "ALTER TABLE items ADD COLUMN unit_type TEXT DEFAULT 'unit'",
            'pack_size':     'ALTER TABLE items ADD COLUMN pack_size INTEGER DEFAULT 1',
        }
        for _col, _sql in _new_item_cols.items():
            if _col not in item_columns:
                cursor.execute(_sql)
        
        # Sales transactions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sales (
                sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                item_id INTEGER,
                item_name TEXT,
                quantity REAL,
                unit_price REAL,
                total_amount REAL,
                sale_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES items(item_id)
            )
        ''')
        
        # Purchase/Receipt transactions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS purchases (
                purchase_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                item_id INTEGER,
                item_name TEXT,
                quantity REAL,
                unit_cost REAL,
                total_amount REAL,
                supplier TEXT,
                purchase_date DATE,
                expiry_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES items(item_id)
            )
        ''')
        
        # Alerts table - stockout warnings, reorder reminders
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                item_id INTEGER,
                item_name TEXT,
                alert_type TEXT,
                severity TEXT,
                message TEXT,
                current_stock REAL,
                recommended_action TEXT,
                is_read INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES items(item_id)
            )
        ''')
        
        # Stock movements table - audit trail
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_movements (
                movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                item_id INTEGER,
                item_name TEXT,
                movement_type TEXT,
                quantity REAL,
                previous_stock REAL,
                new_stock REAL,
                reference_id INTEGER,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES items(item_id)
            )
        ''')

        # Application purchases table - subscription revenue after free trial
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS app_purchases (
                app_purchase_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                user_email TEXT,
                plan_name TEXT NOT NULL,
                billing_cycle TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'INR',
                status TEXT DEFAULT 'paid',
                purchase_date DATE,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')

        # Subscription plans table - admin-managed plans/pricing
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS subscription_plans (
                plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_code TEXT NOT NULL UNIQUE,
                plan_name TEXT NOT NULL,
                description TEXT,
                monthly_amount REAL NOT NULL DEFAULT 0,
                yearly_amount REAL NOT NULL DEFAULT 0,
                currency TEXT NOT NULL DEFAULT 'INR',
                is_active INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Phase 0: central system settings (business profile, billing and tax rules)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS system_settings (
                setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                setting_key TEXT NOT NULL,
                setting_value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(category, setting_key)
            )
        ''')

        # Phase 0: role-permission matrix for operational control
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS role_permissions (
                permission_id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                permission_key TEXT NOT NULL,
                is_allowed INTEGER NOT NULL DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(role, permission_key)
            )
        ''')

        # Phase 1: Master Data Tables ─────────────────────────────────────────
        # Units master (TAB, ML, GM, KG, BOX, STRIP, VIAL, INJ, BOTTLE, etc.)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS units_master (
                unit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                unit_code TEXT NOT NULL,
                unit_name TEXT NOT NULL,
                short_name TEXT,
                decimal_places INTEGER DEFAULT 2,
                is_active INTEGER DEFAULT 1,
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, unit_code)
            )
        ''')

        # Packing types (STRIP, BOX, BLISTER, VIAL, BOTTLE, OINTMENT TUBE, etc.)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS packing_types_master (
                packing_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 0,
                packing_name TEXT NOT NULL,
                packing_short_code TEXT,
                is_active INTEGER DEFAULT 1,
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, packing_name)
            )
        ''')

        # Item master (extended from existing items table)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS item_master_extended (
                item_master_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                item_code TEXT,
                item_name TEXT NOT NULL,
                hsn_code TEXT,
                sac_code TEXT,
                gst_slab_percent REAL DEFAULT 0,
                company_name TEXT,
                manufacturer_name TEXT,
                unit_id INTEGER,
                packing_id INTEGER,
                packing_qty REAL DEFAULT 1,
                mrp REAL,
                purchase_rate REAL,
                selling_rate REAL,
                shelf_life_days INTEGER,
                rack_location TEXT,
                minimum_stock REAL DEFAULT 0,
                maximum_stock REAL DEFAULT 0,
                reorder_quantity REAL,
                is_schedule_h INTEGER DEFAULT 0,
                is_schedule_h1 INTEGER DEFAULT 0,
                is_schedule_x INTEGER DEFAULT 0,
                is_narcotic INTEGER DEFAULT 0,
                requires_prescription INTEGER DEFAULT 0,
                allow_free_sale INTEGER DEFAULT 1,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, item_code),
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (unit_id) REFERENCES units_master(unit_id),
                FOREIGN KEY (packing_id) REFERENCES packing_types_master(packing_id)
            )
        ''')

        # Customer master
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS customer_master (
                customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                customer_code TEXT,
                customer_name TEXT NOT NULL,
                customer_type TEXT,
                phone TEXT,
                email TEXT,
                gstin TEXT,
                address TEXT,
                city TEXT,
                state TEXT,
                postal_code TEXT,
                credit_limit REAL DEFAULT 0,
                credit_days INTEGER DEFAULT 0,
                outstanding_amount REAL DEFAULT 0,
                customer_since DATE,
                default_payment_mode TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, customer_code),
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')

        # Supplier master
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS supplier_master (
                supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                supplier_code TEXT,
                supplier_name TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                gstin TEXT,
                drug_license_no TEXT,
                address TEXT,
                city TEXT,
                state TEXT,
                postal_code TEXT,
                credit_limit REAL DEFAULT 0,
                credit_days INTEGER DEFAULT 0,
                outstanding_amount REAL DEFAULT 0,
                supplier_since DATE,
                default_payment_mode TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, supplier_code),
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')

        # Payment modes master
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS payment_modes_master (
                payment_mode_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                mode_code TEXT NOT NULL,
                mode_name TEXT NOT NULL,
                mode_type TEXT,
                is_active INTEGER DEFAULT 1,
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, mode_code),
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        # ═══ Bills Master (Phase 2: Billing Engine) ═══
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bills (
                bill_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                customer_id INTEGER,
                bill_number TEXT UNIQUE,
                bill_date DATE NOT NULL,
                bill_time TIME,
                subtotal REAL DEFAULT 0,
                total_gst REAL DEFAULT 0,
                discount_amount REAL DEFAULT 0,
                discount_percent REAL DEFAULT 0,
                total_amount REAL DEFAULT 0,
                payment_mode_id INTEGER,
                payment_status TEXT DEFAULT 'pending',
                customer_outstanding REAL DEFAULT 0,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (customer_id) REFERENCES customer_master(customer_id),
                FOREIGN KEY (payment_mode_id) REFERENCES payment_modes_master(payment_mode_id)
            )
        ''')
        
        # ═══ Bill Items (Phase 2: Billing Engine) ═══
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bill_items (
                bill_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                quantity REAL NOT NULL,
                unit_price REAL NOT NULL,
                gst_slab REAL DEFAULT 18,
                gst_amount REAL DEFAULT 0,
                item_total REAL DEFAULT 0,
                line_discount REAL DEFAULT 0,
                batch_number TEXT,
                expiry_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bill_id) REFERENCES bills(bill_id) ON DELETE CASCADE,
                FOREIGN KEY (item_id) REFERENCES item_master_extended(item_id)
            )
        ''')

        # Phase 0: Companies table (business profiles)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS companies (
                company_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                business_name TEXT NOT NULL,
                owner_name TEXT,
                email TEXT,
                phone TEXT,
                business_type TEXT,
                gst_number TEXT,
                pan_number TEXT,
                address TEXT,
                city TEXT,
                state TEXT,
                pincode TEXT,
                drug_license_number TEXT,
                license_validity_date DATE,
                is_active INTEGER DEFAULT 1,
                bank_name TEXT,
                account_number TEXT,
                ifsc_code TEXT,
                account_holder TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')

        # Phase 0: Shops table (multi-location management)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS shops (
                shop_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                shop_name TEXT NOT NULL,
                location TEXT,
                manager_id INTEGER,
                manager_name TEXT,
                phone TEXT,
                address TEXT,
                city TEXT,
                state TEXT,
                pincode TEXT,
                drug_license_number TEXT,
                license_validity_date DATE,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (manager_id) REFERENCES system_users(user_id)
            )
        ''')

        # Phase 0: System Users table (staff management)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS system_users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT,
                password_hash TEXT NOT NULL,
                role TEXT DEFAULT 'pharmacist',
                shop_id INTEGER,
                last_login TIMESTAMP,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (company_id) REFERENCES companies(company_id),
                FOREIGN KEY (shop_id) REFERENCES shops(shop_id)
            )
        ''')

        # Phase 0: GST Slabs table (tax configuration)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS gst_slabs (
                slab_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                gst_percent REAL NOT NULL,
                category TEXT,
                description TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')

        # Phase 3: Purchase & GRN Tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS purchase_orders (
                po_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                supplier_id INTEGER NOT NULL,
                po_number TEXT UNIQUE NOT NULL,
                po_date DATE NOT NULL,
                expected_delivery_date DATE,
                subtotal REAL DEFAULT 0,
                cgst_amount REAL DEFAULT 0,
                sgst_amount REAL DEFAULT 0,
                igst_amount REAL DEFAULT 0,
                total_gst REAL DEFAULT 0,
                discount_amount REAL DEFAULT 0,
                total_amount REAL DEFAULT 0,
                status TEXT DEFAULT 'draft',
                notes TEXT,
                created_by INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (supplier_id) REFERENCES supplier_master(supplier_id),
                FOREIGN KEY (created_by) REFERENCES system_users(user_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS po_items (
                po_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                po_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                quantity_ordered REAL NOT NULL,
                unit_cost REAL NOT NULL,
                gst_slab REAL DEFAULT 0,
                gst_amount REAL DEFAULT 0,
                item_total REAL DEFAULT 0,
                quantity_received REAL DEFAULT 0,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (po_id) REFERENCES purchase_orders(po_id),
                FOREIGN KEY (item_id) REFERENCES item_master_extended(item_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS grn (
                grn_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                supplier_id INTEGER NOT NULL,
                po_id INTEGER,
                grn_number TEXT UNIQUE NOT NULL,
                grn_date DATE NOT NULL,
                received_by INTEGER,
                subtotal REAL DEFAULT 0,
                total_gst REAL DEFAULT 0,
                discount_amount REAL DEFAULT 0,
                total_amount REAL DEFAULT 0,
                status TEXT DEFAULT 'draft',
                notes TEXT,
                finalized_at TIMESTAMP,
                finalized_by INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (supplier_id) REFERENCES supplier_master(supplier_id),
                FOREIGN KEY (po_id) REFERENCES purchase_orders(po_id),
                FOREIGN KEY (received_by) REFERENCES system_users(user_id),
                FOREIGN KEY (finalized_by) REFERENCES system_users(user_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS grn_items (
                grn_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                grn_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                po_item_id INTEGER,
                quantity_ordered REAL,
                quantity_received REAL NOT NULL,
                batch_number TEXT NOT NULL,
                mfd_date DATE,
                expiry_date DATE NOT NULL,
                unit_cost REAL NOT NULL,
                gst_slab REAL DEFAULT 0,
                gst_amount REAL DEFAULT 0,
                item_total REAL DEFAULT 0,
                variance_flag INTEGER DEFAULT 0,
                variance_reason TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (grn_id) REFERENCES grn(grn_id),
                FOREIGN KEY (item_id) REFERENCES item_master_extended(item_id),
                FOREIGN KEY (po_item_id) REFERENCES po_items(po_item_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS supplier_rates (
                rate_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                unit_cost REAL NOT NULL,
                min_order_qty REAL DEFAULT 0,
                discount_pct REAL DEFAULT 0,
                effective_from DATE,
                effective_to DATE,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (supplier_id) REFERENCES supplier_master(supplier_id),
                FOREIGN KEY (item_id) REFERENCES item_master_extended(item_id),
                UNIQUE(supplier_id, item_id, effective_from)
            )
        ''')

        # Phase 4: Batch & Expiry Management Tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS batch_ledger (
                batch_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                batch_number TEXT NOT NULL,
                mfd_date DATE,
                expiry_date DATE NOT NULL,
                quantity_received REAL NOT NULL DEFAULT 0,
                quantity_available REAL NOT NULL DEFAULT 0,
                location_id TEXT,
                status TEXT DEFAULT 'ACTIVE',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, item_id, batch_number, expiry_date),
                FOREIGN KEY (item_id) REFERENCES item_master_extended(item_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS batch_movements (
                movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                batch_id INTEGER NOT NULL,
                movement_type TEXT NOT NULL,
                quantity REAL NOT NULL,
                reference_type TEXT,
                reference_id INTEGER,
                movement_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (batch_id) REFERENCES batch_ledger(batch_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS expiry_alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                batch_id INTEGER NOT NULL,
                days_to_expiry INTEGER NOT NULL,
                alert_status TEXT NOT NULL,
                acknowledged INTEGER DEFAULT 0,
                acknowledged_at TIMESTAMP,
                is_resolved INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (batch_id) REFERENCES batch_ledger(batch_id)
            )
        ''')
        
        # ═══════════════ Phase 5: Returns & Adjustments ═══════════════
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sales_returns (
                return_id    INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,
                bill_id      INTEGER,
                customer_id  INTEGER,
                return_date  DATE NOT NULL,
                return_number TEXT UNIQUE,
                reason       TEXT,
                return_status TEXT DEFAULT 'pending',
                refund_amount REAL DEFAULT 0,
                refund_mode   TEXT DEFAULT 'cash',
                approved_by   INTEGER,
                notes         TEXT,
                created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bill_id) REFERENCES bills(bill_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS return_items (
                return_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                return_id  INTEGER NOT NULL,
                item_id    INTEGER,
                item_name  TEXT,
                quantity   REAL NOT NULL,
                unit_price REAL NOT NULL,
                gst_slab   REAL DEFAULT 0,
                batch_number TEXT,
                expiry_date  DATE,
                reason       TEXT,
                restock      INTEGER DEFAULT 1,
                created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (return_id) REFERENCES sales_returns(return_id) ON DELETE CASCADE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS adjustments (
                adjustment_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER NOT NULL,
                item_id         INTEGER,
                item_name       TEXT,
                adjustment_type TEXT NOT NULL,
                quantity_change REAL NOT NULL,
                reason          TEXT,
                batch_number    TEXT,
                approved_by     INTEGER,
                notes           TEXT,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # ═══════════════ Phase 6: Accounts & Receivables ═══════════════
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS customer_ledger (
                ledger_id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id           INTEGER NOT NULL,
                customer_id       INTEGER NOT NULL,
                transaction_type  TEXT NOT NULL,
                reference_id      INTEGER,
                reference_number  TEXT,
                amount            REAL NOT NULL DEFAULT 0,
                balance           REAL NOT NULL DEFAULT 0,
                notes             TEXT,
                transaction_date  DATE NOT NULL,
                created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customer_master(customer_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS payments (
                payment_id        INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id           INTEGER NOT NULL,
                customer_id       INTEGER NOT NULL,
                payment_date      DATE NOT NULL,
                amount            REAL NOT NULL,
                payment_mode      TEXT DEFAULT 'cash',
                reference_number  TEXT,
                notes             TEXT,
                created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customer_master(customer_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS invoices (
                invoice_id        INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id           INTEGER NOT NULL,
                bill_id           INTEGER,
                customer_id       INTEGER,
                invoice_number    TEXT UNIQUE,
                invoice_date      DATE NOT NULL,
                subtotal          REAL DEFAULT 0,
                tax_amount        REAL DEFAULT 0,
                total_amount      REAL DEFAULT 0,
                status            TEXT DEFAULT 'draft',
                notes             TEXT,
                created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bill_id) REFERENCES bills(bill_id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS supplier_ledger (
                ledger_id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id           INTEGER NOT NULL,
                supplier_id       INTEGER NOT NULL,
                transaction_type  TEXT NOT NULL,
                reference_id      INTEGER,
                reference_number  TEXT,
                amount            REAL NOT NULL DEFAULT 0,
                balance           REAL NOT NULL DEFAULT 0,
                notes             TEXT,
                transaction_date  DATE NOT NULL,
                created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (supplier_id) REFERENCES supplier_master(supplier_id)
            )
        ''')

        # ── Phase 8: Tax & Compliance tables ──────────────────────────
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS gst_ledger (
                gst_ledger_id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id            INTEGER NOT NULL,
                transaction_type   TEXT    NOT NULL,  -- BILL / PURCHASE / RETURN
                reference_id       INTEGER,
                reference_number   TEXT,
                cgst_amount        REAL    NOT NULL DEFAULT 0,
                sgst_amount        REAL    NOT NULL DEFAULT 0,
                igst_amount        REAL    NOT NULL DEFAULT 0,
                total_gst          REAL    NOT NULL DEFAULT 0,
                taxable_amount     REAL    NOT NULL DEFAULT 0,
                hsn_code           TEXT,
                gst_slab           REAL    DEFAULT 0,
                transaction_date   DATE    NOT NULL,
                created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hsn_mapping (
                hsn_id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                item_id     INTEGER NOT NULL,
                hsn_code    TEXT    NOT NULL,
                gst_slab    REAL    NOT NULL DEFAULT 0,
                description TEXT,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, item_id)
            )
        ''')

        # ── Phase 9: Multi-Location Management ──────────────────────────────
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_transfers (
                transfer_id     INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER NOT NULL,
                from_shop_id    INTEGER NOT NULL,
                to_shop_id      INTEGER NOT NULL,
                transfer_date   DATE    NOT NULL,
                status          TEXT    NOT NULL DEFAULT 'PENDING',
                notes           TEXT,
                approved_by     TEXT,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (from_shop_id) REFERENCES shops(shop_id),
                FOREIGN KEY (to_shop_id)   REFERENCES shops(shop_id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transfer_items (
                transfer_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transfer_id      INTEGER NOT NULL,
                item_id          INTEGER DEFAULT 0,
                item_name        TEXT    NOT NULL DEFAULT '',
                batch_number     TEXT,
                quantity_sent    REAL    NOT NULL DEFAULT 0,
                quantity_received REAL   DEFAULT 0,
                FOREIGN KEY (transfer_id) REFERENCES stock_transfers(transfer_id)
            )
        ''')

        self.conn.commit()

        # Backward-compatible migrations for batch_ledger (Phase 4 columns)
        for _sql in [
            "ALTER TABLE batch_ledger ADD COLUMN selling_price_per_unit REAL",
            "ALTER TABLE batch_ledger ADD COLUMN purchase_price_per_pack REAL",
            "ALTER TABLE batch_ledger ADD COLUMN quantity_in_packs REAL",
            "ALTER TABLE batch_ledger ADD COLUMN pack_size INTEGER DEFAULT 1",
        ]:
            try:
                self.conn.execute(_sql)
                self.conn.commit()
            except Exception:
                pass  # Column already exists

        # Backward-compatible migrations for grn_items (selling price & pack size)
        for _sql in [
            "ALTER TABLE grn_items ADD COLUMN selling_price_per_unit REAL",
            "ALTER TABLE grn_items ADD COLUMN pack_size INTEGER DEFAULT 1",
        ]:
            try:
                self.conn.execute(_sql)
                self.conn.commit()
            except Exception:
                pass  # Column already exists

        # Seed default subscription plans only when empty
        try:
            c_plans = self.conn.cursor()
            c_plans.execute('SELECT COUNT(*) AS count FROM subscription_plans')
            count = int((c_plans.fetchone() or [0])[0])
            if count == 0:
                defaults = [
                    ('starter', 'Starter', 'Suitable for small shops', 499, 4990, 'INR', 1, 1),
                    ('growth', 'Growth', 'Best for growing businesses', 999, 9990, 'INR', 1, 2),
                    ('pro', 'Pro', 'Advanced analytics and controls', 1999, 19990, 'INR', 1, 3),
                ]
                c_plans.executemany('''
                    INSERT INTO subscription_plans
                        (plan_code, plan_name, description, monthly_amount, yearly_amount, currency, is_active, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', defaults)
                self.conn.commit()
        except Exception:
            self.conn.rollback()


        # Backward-compatible migration: add role column to users if missing
        try:
            self.conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'owner'")
            self.conn.commit()
        except Exception:
            pass  # Column already exists

        # Backward-compatible migrations for profile/security/preferences
        for _sql in [
            "ALTER TABLE users ADD COLUMN password_changed_at TIMESTAMP",
            "ALTER TABLE users ADD COLUMN notify_email INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE users ADD COLUMN notify_whatsapp INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN whatsapp_number TEXT"
        ]:
            try:
                self.conn.execute(_sql)
                self.conn.commit()
            except Exception:
                pass

        # Initialize password_changed_at for existing rows if missing
        try:
            self.conn.execute('''
                UPDATE users
                SET password_changed_at = COALESCE(password_changed_at, created_at, CURRENT_TIMESTAMP)
                WHERE password_changed_at IS NULL
            ''')
            self.conn.commit()
        except Exception:
            pass

        # ── Migration: Per-user data isolation ───────────────────────────────
        # Recreate items table with user_id + compound unique constraint
        try:
            _c = self.conn.cursor()
            _c.execute("PRAGMA table_info(items)")
            if 'user_id' not in [r[1] for r in _c.fetchall()]:
                _c.execute('''
                    CREATE TABLE items_new (
                        item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL DEFAULT 0,
                        item_name TEXT NOT NULL,
                        business_type TEXT,
                        unit_cost REAL,
                        eoq REAL,
                        reorder_point REAL,
                        safety_stock REAL,
                        current_stock REAL DEFAULT 0,
                        min_stock REAL,
                        max_stock REAL,
                        shelf_life_days INTEGER,
                        expiry_date DATE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(item_name, user_id)
                    )
                ''')
                _c.execute('''
                    INSERT INTO items_new
                        (item_id, user_id, item_name, business_type, unit_cost, eoq,
                         reorder_point, safety_stock, current_stock, min_stock, max_stock,
                         shelf_life_days, expiry_date, created_at, updated_at)
                    SELECT item_id, 0, item_name, business_type, unit_cost, eoq,
                           reorder_point, safety_stock, current_stock, min_stock, max_stock,
                           shelf_life_days, expiry_date, created_at, updated_at
                    FROM items
                ''')
                _c.execute('DROP TABLE items')
                _c.execute('ALTER TABLE items_new RENAME TO items')
                self.conn.commit()
                print('[migrate] items table upgraded with user_id isolation')
        except Exception as _e:
            print(f'[migrate] items user_id: {_e}')

        for _tbl, _sql in [
            ('sales',           'ALTER TABLE sales ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0'),
            ('purchases',       'ALTER TABLE purchases ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0'),
            ('alerts',          'ALTER TABLE alerts ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0'),
            ('stock_movements', 'ALTER TABLE stock_movements ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0'),
        ]:
            try:
                _c2 = self.conn.cursor()
                _c2.execute(f'PRAGMA table_info({_tbl})')
                if 'user_id' not in [r[1] for r in _c2.fetchall()]:
                    self.conn.execute(_sql)
                    self.conn.commit()
                    print(f'[migrate] {_tbl} upgraded with user_id')
            except Exception as _e:
                print(f'[migrate] {_tbl} user_id: {_e}')

        # Phase 9 migration: add gst_number column to shops if missing
        try:
            self.conn.execute("ALTER TABLE shops ADD COLUMN gst_number TEXT DEFAULT ''")
            self.conn.commit()
        except Exception:
            pass  # Column already exists

        # Seed default Phase 0 settings and permissions when empty
        try:
            c_settings = self.conn.cursor()
            c_settings.execute('SELECT COUNT(*) AS count FROM system_settings')
            settings_count = int((c_settings.fetchone() or [0])[0])

            if settings_count == 0:
                default_settings = {
                    'business': {
                        'legal_name': '',
                        'display_name': 'OptiSolve Shop',
                        'gstin': '',
                        'drug_license_no': '',
                        'fssai_no': '',
                        'state_code': '',
                        'phone': '',
                        'email': '',
                        'address': ''
                    },
                    'billing': {
                        'invoice_prefix': 'INV',
                        'invoice_start_number': 1,
                        'invoice_number_padding': 6,
                        'invoice_reset': 'financial_year',
                        'allow_credit_sales': True,
                        'default_payment_mode': 'cash'
                    },
                    'gst': {
                        'default_mode': 'intra_state',
                        'prices_include_tax': False,
                        'rounding_mode': 'nearest_rupee',
                        'tax_slabs': [0, 5, 12, 18]
                    },
                    'compliance': {
                        'track_schedule_h': True,
                        'track_schedule_h1': True,
                        'track_schedule_x': True,
                        'enable_narcotics_register': False,
                        'allow_expired_sale': False
                    }
                }

                for category, values in default_settings.items():
                    for key, value in values.items():
                        c_settings.execute('''
                            INSERT INTO system_settings (category, setting_key, setting_value, updated_at)
                            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                        ''', (category, key, json.dumps(value)))

                self.conn.commit()
        except Exception:
            self.conn.rollback()

        try:
            c_permissions = self.conn.cursor()
            c_permissions.execute('SELECT COUNT(*) AS count FROM role_permissions')
            permissions_count = int((c_permissions.fetchone() or [0])[0])

            if permissions_count == 0:
                default_permissions = [
                    ('admin', 'masters.manage', 1),
                    ('admin', 'billing.create', 1),
                    ('admin', 'billing.edit', 1),
                    ('admin', 'returns.process', 1),
                    ('admin', 'reports.view', 1),
                    ('admin', 'settings.manage', 1),
                    ('admin', 'users.manage', 1),
                    ('owner', 'masters.manage', 1),
                    ('owner', 'billing.create', 1),
                    ('owner', 'billing.edit', 1),
                    ('owner', 'returns.process', 1),
                    ('owner', 'reports.view', 1),
                    ('owner', 'settings.manage', 0),
                    ('owner', 'users.manage', 0),
                    ('staff', 'masters.manage', 0),
                    ('staff', 'billing.create', 1),
                    ('staff', 'billing.edit', 0),
                    ('staff', 'returns.process', 0),
                    ('staff', 'reports.view', 1),
                    ('staff', 'settings.manage', 0),
                    ('staff', 'users.manage', 0)
                ]
                c_permissions.executemany('''
                    INSERT INTO role_permissions (role, permission_key, is_allowed, updated_at)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ''', default_permissions)
                self.conn.commit()
        except Exception:
            self.conn.rollback()

    def get_phase0_blueprint(self):
        """Get Phase 0 foundation config: settings + role permissions."""
        cursor = self.conn.cursor()

        cursor.execute('''
            SELECT category, setting_key, setting_value, updated_at
            FROM system_settings
            ORDER BY category, setting_key
        ''')
        rows = cursor.fetchall()

        settings = {}
        for row in rows:
            category = row['category']
            settings.setdefault(category, {})
            raw_value = row['setting_value']
            try:
                settings[category][row['setting_key']] = json.loads(raw_value) if raw_value is not None else None
            except Exception:
                settings[category][row['setting_key']] = raw_value

        cursor.execute('''
            SELECT role, permission_key, is_allowed, updated_at
            FROM role_permissions
            ORDER BY role, permission_key
        ''')
        permission_rows = cursor.fetchall()

        permissions = {}
        for row in permission_rows:
            role = row['role']
            permissions.setdefault(role, {})
            permissions[role][row['permission_key']] = bool(int(row['is_allowed'] or 0))

        return {
            'settings': settings,
            'permissions': permissions,
            'roles': ['admin', 'owner', 'staff'],
            'updated_at': datetime.now().isoformat()
        }

    def save_phase0_blueprint(self, settings=None, permissions=None):
        """Persist Phase 0 foundation config atomically."""
        cursor = self.conn.cursor()
        try:
            self.conn.execute('BEGIN')

            if isinstance(settings, dict):
                for category, values in settings.items():
                    if not isinstance(values, dict):
                        continue
                    for key, value in values.items():
                        cursor.execute('''
                            INSERT INTO system_settings (category, setting_key, setting_value, updated_at)
                            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                            ON CONFLICT(category, setting_key) DO UPDATE SET
                                setting_value = excluded.setting_value,
                                updated_at = CURRENT_TIMESTAMP
                        ''', (
                            str(category).strip().lower(),
                            str(key).strip(),
                            json.dumps(value)
                        ))

            if isinstance(permissions, dict):
                allowed_roles = {'admin', 'owner', 'staff'}
                cursor.execute('DELETE FROM role_permissions')
                for role, role_permissions in permissions.items():
                    role_key = str(role or '').strip().lower()
                    if role_key not in allowed_roles or not isinstance(role_permissions, dict):
                        continue
                    for permission_key, is_allowed in role_permissions.items():
                        perm_key = str(permission_key or '').strip().lower()
                        if not perm_key:
                            continue
                        cursor.execute('''
                            INSERT INTO role_permissions (role, permission_key, is_allowed, updated_at)
                            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                        ''', (role_key, perm_key, 1 if bool(is_allowed) else 0))

            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def seed_admin_user(self, email, password_hash, full_name='Admin'):
        """Create or promote an account to admin role at startup"""
        normalized_email = (email or '').strip().lower()
        existing = self.get_user_by_email(normalized_email)
        if existing:
            self.conn.execute(
                "UPDATE users SET role='admin', is_active=1, password_changed_at=COALESCE(password_changed_at, CURRENT_TIMESTAMP) WHERE email=?",
                (normalized_email,)
            )
            self.conn.commit()
            return
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO users (full_name, email, password_hash, role, password_changed_at, notify_email, notify_whatsapp) VALUES (?, ?, ?, 'admin', CURRENT_TIMESTAMP, 1, 0)",
            (full_name, normalized_email, password_hash)
        )
        self.conn.commit()

    def get_all_users(self):
        """Return all users (no password hashes)"""
        cursor = self.conn.execute('''
            SELECT user_id, full_name, email, business_name, role, is_active, last_login, created_at
            FROM users ORDER BY created_at DESC
        ''')
        return [dict(row) for row in cursor.fetchall()]

    def set_user_active(self, user_id, is_active):
        """Enable or disable a user account"""
        self.conn.execute("UPDATE users SET is_active=? WHERE user_id=?", (1 if is_active else 0, user_id))
        self.conn.commit()

    def set_user_role(self, user_id, role):
        """Change a user's role"""
        allowed = ('admin', 'owner', 'staff')
        if role not in allowed:
            raise ValueError(f"Role must be one of: {', '.join(allowed)}")
        self.conn.execute("UPDATE users SET role=? WHERE user_id=?", (role, user_id))
        self.conn.commit()

    def record_app_purchase(self, user_id, user_email, plan_name, billing_cycle, amount,
                            currency='INR', status='paid', purchase_date=None, notes=None):
        """Record application subscription purchase (post-trial)"""
        if billing_cycle not in ('monthly', 'yearly'):
            raise ValueError("billing_cycle must be 'monthly' or 'yearly'")
        if amount <= 0:
            raise ValueError('amount must be greater than 0')

        cursor = self.conn.cursor()
        if purchase_date is None:
            purchase_date = datetime.now().date().isoformat()

        cursor.execute('''
            INSERT INTO app_purchases (
                user_id, user_email, plan_name, billing_cycle,
                amount, currency, status, purchase_date, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_id,
            user_email,
            (plan_name or 'Standard Plan').strip(),
            billing_cycle,
            float(amount),
            (currency or 'INR').upper(),
            (status or 'paid').lower(),
            purchase_date,
            (notes or None)
        ))
        self.conn.commit()
        return cursor.lastrowid

    def get_app_purchase_finance(self, days=30):
        """Get app purchase revenue summary and recent records"""
        cursor = self.conn.cursor()

        cursor.execute('''
            SELECT
                COUNT(*) AS purchase_count,
                ROUND(COALESCE(SUM(amount), 0), 2) AS total_revenue
            FROM app_purchases
            WHERE status = 'paid'
              AND purchase_date >= DATE('now', '-' || ? || ' days')
        ''', (days,))
        totals = cursor.fetchone()

        cursor.execute('''
            SELECT
                billing_cycle,
                ROUND(COALESCE(SUM(amount), 0), 2) AS revenue
            FROM app_purchases
            WHERE status = 'paid'
              AND purchase_date >= DATE('now', '-' || ? || ' days')
            GROUP BY billing_cycle
        ''', (days,))
        breakdown_rows = cursor.fetchall()
        breakdown = {'monthly': 0.0, 'yearly': 0.0}
        for row in breakdown_rows:
            cycle = row['billing_cycle']
            if cycle in breakdown:
                breakdown[cycle] = float(row['revenue'] or 0)

        cursor.execute('''
            SELECT
                app_purchase_id,
                user_id,
                user_email,
                plan_name,
                billing_cycle,
                amount,
                currency,
                status,
                purchase_date,
                created_at
            FROM app_purchases
            ORDER BY purchase_date DESC, created_at DESC
            LIMIT 25
        ''')
        recent_purchases = [dict(row) for row in cursor.fetchall()]

        return {
            'window_days': days,
            'purchase_count': int(totals['purchase_count'] or 0),
            'total_revenue': float(totals['total_revenue'] or 0),
            'breakdown': breakdown,
            'recent_purchases': recent_purchases
        }

    def get_subscription_plans(self, active_only=False):
        """Get subscription plans ordered for display."""
        cursor = self.conn.cursor()
        sql = '''
            SELECT plan_id, plan_code, plan_name, description,
                   monthly_amount, yearly_amount, currency,
                   is_active, sort_order, created_at, updated_at
            FROM subscription_plans
        '''
        params = []
        if active_only:
            sql += ' WHERE is_active = 1'
        sql += ' ORDER BY sort_order ASC, plan_id ASC'
        cursor.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]

    def get_subscription_plan_by_code(self, plan_code):
        """Get a single plan by stable code."""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT plan_id, plan_code, plan_name, description,
                   monthly_amount, yearly_amount, currency,
                   is_active, sort_order
            FROM subscription_plans
            WHERE lower(plan_code) = lower(?)
            LIMIT 1
        ''', ((plan_code or '').strip(),))
        row = cursor.fetchone()
        return dict(row) if row else None

    def upsert_subscription_plan(self, plan_code, plan_name, description, monthly_amount,
                                 yearly_amount, currency='INR', is_active=True, sort_order=0):
        """Create or update a subscription plan."""
        code = (plan_code or '').strip().lower()
        name = (plan_name or '').strip()
        if not code:
            raise ValueError('plan_code is required')
        if not name:
            raise ValueError('plan_name is required')

        monthly = float(monthly_amount or 0)
        yearly = float(yearly_amount or 0)
        if monthly < 0 or yearly < 0:
            raise ValueError('Plan amounts must be non-negative')

        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO subscription_plans
                (plan_code, plan_name, description, monthly_amount, yearly_amount, currency, is_active, sort_order, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(plan_code) DO UPDATE SET
                plan_name = excluded.plan_name,
                description = excluded.description,
                monthly_amount = excluded.monthly_amount,
                yearly_amount = excluded.yearly_amount,
                currency = excluded.currency,
                is_active = excluded.is_active,
                sort_order = excluded.sort_order,
                updated_at = CURRENT_TIMESTAMP
        ''', (
            code,
            name,
            (description or '').strip() or None,
            monthly,
            yearly,
            (currency or 'INR').strip().upper(),
            1 if is_active else 0,
            int(sort_order or 0),
        ))
        self.conn.commit()

    def get_admin_insights(self, days=30):
        """Get admin analytics: medicine trends, purchases, and finance summary"""
        cursor = self.conn.cursor()

        # Finance totals
        cursor.execute('''
            SELECT COALESCE(SUM(total_amount), 0) AS total_sales
            FROM sales
            WHERE sale_date >= DATE('now', '-' || ? || ' days')
        ''', (days,))
        total_sales = float(cursor.fetchone()['total_sales'] or 0)

        cursor.execute('''
            SELECT COALESCE(SUM(total_amount), 0) AS total_purchases
            FROM purchases
            WHERE purchase_date >= DATE('now', '-' || ? || ' days')
        ''', (days,))
        total_purchases = float(cursor.fetchone()['total_purchases'] or 0)

        gross_margin = total_sales - total_purchases

        # Top medicines sold (by quantity)
        cursor.execute('''
            SELECT item_name,
                   ROUND(COALESCE(SUM(quantity), 0), 2) AS quantity_sold,
                   ROUND(COALESCE(SUM(total_amount), 0), 2) AS sales_amount
            FROM sales
            WHERE sale_date >= DATE('now', '-' || ? || ' days')
            GROUP BY item_name
            ORDER BY sales_amount DESC
            LIMIT 8
        ''', (days,))
        top_selling = [dict(row) for row in cursor.fetchall()]

        # Top medicines purchased (by spend)
        cursor.execute('''
            SELECT item_name,
                   ROUND(COALESCE(SUM(quantity), 0), 2) AS quantity_purchased,
                   ROUND(COALESCE(SUM(total_amount), 0), 2) AS purchase_amount
            FROM purchases
            WHERE purchase_date >= DATE('now', '-' || ? || ' days')
            GROUP BY item_name
            ORDER BY purchase_amount DESC
            LIMIT 8
        ''', (days,))
        top_purchased = [dict(row) for row in cursor.fetchall()]

        # Daily finance trend (last 14 days)
        cursor.execute('''
            SELECT d.day AS day,
                   COALESCE(s.sales_total, 0) AS sales_total,
                   COALESCE(p.purchase_total, 0) AS purchase_total
            FROM (
                SELECT DATE('now', '-' || value || ' days') AS day
                FROM (
                    SELECT 0 AS value UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL
                    SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9 UNION ALL
                    SELECT 10 UNION ALL SELECT 11 UNION ALL SELECT 12 UNION ALL SELECT 13
                )
            ) d
            LEFT JOIN (
                SELECT sale_date AS day, SUM(total_amount) AS sales_total
                FROM sales
                WHERE sale_date >= DATE('now', '-13 days')
                GROUP BY sale_date
            ) s ON s.day = d.day
            LEFT JOIN (
                SELECT purchase_date AS day, SUM(total_amount) AS purchase_total
                FROM purchases
                WHERE purchase_date >= DATE('now', '-13 days')
                GROUP BY purchase_date
            ) p ON p.day = d.day
            ORDER BY d.day ASC
        ''')
        daily_finance = []
        for row in cursor.fetchall():
            sales_total = float(row['sales_total'] or 0)
            purchase_total = float(row['purchase_total'] or 0)
            daily_finance.append({
                'day': row['day'],
                'sales_total': round(sales_total, 2),
                'purchase_total': round(purchase_total, 2),
                'net': round(sales_total - purchase_total, 2)
            })

        app_finance = self.get_app_purchase_finance(days=days)

        return {
            'window_days': days,
            'total_sales': round(total_sales, 2),
            'total_purchases': round(total_purchases, 2),
            'gross_margin': round(gross_margin, 2),
            'top_selling': top_selling,
            'top_purchased': top_purchased,
            'daily_finance': daily_finance,
            'app_purchase_finance': app_finance
        }

    def create_user(self, full_name, email, password_hash, business_name=None, role='owner'):
        """Create a new user account"""
        cursor = self.conn.cursor()
        normalized_email = (email or '').strip().lower()
        try:
            cursor.execute('''
                INSERT INTO users (
                    full_name, email, password_hash, business_name, role,
                    password_changed_at, notify_email, notify_whatsapp
                )
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, 1, 0)
            ''', (full_name.strip(), normalized_email, password_hash, (business_name or None), role))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            self.conn.rollback()
            raise ValueError('An account with this email already exists')

    def get_user_by_email(self, email):
        """Fetch user by email"""
        cursor = self.conn.cursor()
        normalized_email = (email or '').strip().lower()
        cursor.execute('SELECT * FROM users WHERE email = ?', (normalized_email,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def get_user_by_id(self, user_id):
        """Fetch user by ID"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def update_user_last_login(self, user_id):
        """Update last login timestamp"""
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE users SET last_login = CURRENT_TIMESTAMP
            WHERE user_id = ?
        ''', (user_id,))
        self.conn.commit()

    def update_user_profile(self, user_id, full_name, email, business_name=None):
        """Update editable profile fields for a user"""
        cursor = self.conn.cursor()
        normalized_email = (email or '').strip().lower()

        try:
            cursor.execute('''
                UPDATE users
                SET full_name = ?,
                    email = ?,
                    business_name = ?
                WHERE user_id = ?
            ''', (
                (full_name or '').strip(),
                normalized_email,
                (business_name or None),
                user_id
            ))
            self.conn.commit()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            self.conn.rollback()
            raise ValueError('An account with this email already exists')

    def update_user_password(self, user_id, password_hash):
        """Update user password hash and password_changed_at timestamp"""
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE users
            SET password_hash = ?,
                password_changed_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        ''', (password_hash, user_id))
        self.conn.commit()
        return cursor.rowcount > 0

    def update_user_notification_preferences(self, user_id, notify_email=True, notify_whatsapp=False, whatsapp_number=None):
        """Update notification preferences for a user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE users
            SET notify_email = ?,
                notify_whatsapp = ?,
                whatsapp_number = ?
            WHERE user_id = ?
        ''', (
            1 if notify_email else 0,
            1 if notify_whatsapp else 0,
            (whatsapp_number or None),
            user_id
        ))
        self.conn.commit()
        return cursor.rowcount > 0

    def get_user_subscription_summary(self, user_id, user_email=None):
        """Get current plan summary and next billing date from latest paid app purchase"""
        cursor = self.conn.cursor()
        normalized_email = (user_email or '').strip().lower()

        cursor.execute('''
            SELECT app_purchase_id, plan_name, billing_cycle, amount, currency, status, purchase_date, created_at
            FROM app_purchases
            WHERE status = 'paid'
              AND (user_id = ? OR lower(COALESCE(user_email, '')) = ?)
            ORDER BY purchase_date DESC, created_at DESC
            LIMIT 1
        ''', (user_id, normalized_email))
        latest = cursor.fetchone()

        if not latest:
            return {
                'has_subscription': False,
                'current_plan': 'Free Trial',
                'billing_cycle': None,
                'next_billing_date': None,
                'amount': 0,
                'currency': 'INR'
            }

        row = dict(latest)
        next_billing_date = None
        purchase_date = row.get('purchase_date')
        if purchase_date:
            try:
                dt = datetime.strptime(purchase_date, '%Y-%m-%d')
                if row.get('billing_cycle') == 'yearly':
                    next_dt = datetime(dt.year + 1, dt.month, dt.day)
                else:
                    month = dt.month + 1
                    year = dt.year
                    if month > 12:
                        month = 1
                        year += 1
                    day = min(dt.day, 28)
                    next_dt = datetime(year, month, day)
                next_billing_date = next_dt.strftime('%Y-%m-%d')
            except Exception:
                next_billing_date = None

        return {
            'has_subscription': True,
            'current_plan': row.get('plan_name') or 'Standard Plan',
            'billing_cycle': row.get('billing_cycle'),
            'next_billing_date': next_billing_date,
            'amount': float(row.get('amount') or 0),
            'currency': row.get('currency') or 'INR',
            'last_purchase_date': row.get('purchase_date')
        }

    def get_user_invoices(self, user_id, user_email=None, limit=20):
        """Get recent user app purchase invoices"""
        cursor = self.conn.cursor()
        normalized_email = (user_email or '').strip().lower()

        cursor.execute('''
            SELECT app_purchase_id, plan_name, billing_cycle, amount, currency, status, purchase_date, created_at
            FROM app_purchases
            WHERE user_id = ? OR lower(COALESCE(user_email, '')) = ?
            ORDER BY purchase_date DESC, created_at DESC
            LIMIT ?
        ''', (user_id, normalized_email, int(limit)))

        return [dict(row) for row in cursor.fetchall()]

    def export_user_data(self, user_id):
        """Export all user-scoped data as dict"""
        cursor = self.conn.cursor()

        export = {}
        cursor.execute('SELECT user_id, full_name, email, business_name, role, is_active, created_at, last_login, password_changed_at, notify_email, notify_whatsapp, whatsapp_number FROM users WHERE user_id = ?', (user_id,))
        user_row = cursor.fetchone()
        export['profile'] = dict(user_row) if user_row else None

        for table in ['items', 'sales', 'purchases', 'alerts', 'stock_movements', 'app_purchases']:
            cursor.execute(f'SELECT * FROM {table} WHERE user_id = ? ORDER BY created_at DESC', (user_id,))
            export[table] = [dict(row) for row in cursor.fetchall()]

        return export

    def delete_user_account(self, user_id):
        """Delete user account and all user-scoped data"""
        cursor = self.conn.cursor()
        try:
            for table in ['items', 'sales', 'purchases', 'alerts', 'stock_movements', 'app_purchases']:
                cursor.execute(f'DELETE FROM {table} WHERE user_id = ?', (user_id,))
            cursor.execute('DELETE FROM users WHERE user_id = ?', (user_id,))
            self.conn.commit()
            return cursor.rowcount > 0
        except Exception:
            self.conn.rollback()
            raise
    
    def add_item(self, item_data, user_id=0):
        """Add or update item in inventory (scoped to user)"""
        cursor = self.conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO items (
                    user_id, item_name, business_type, unit_cost, eoq, reorder_point,
                    safety_stock, current_stock, min_stock, max_stock, shelf_life_days, expiry_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_name, user_id) DO UPDATE SET
                    unit_cost = excluded.unit_cost,
                    eoq = excluded.eoq,
                    reorder_point = excluded.reorder_point,
                    safety_stock = excluded.safety_stock,
                    expiry_date = excluded.expiry_date,
                    updated_at = CURRENT_TIMESTAMP
            ''', (
                user_id,
                item_data.get('item_name'),
                item_data.get('business_type', 'general'),
                item_data.get('unit_cost', 0),
                item_data.get('eoq', 0),
                item_data.get('reorder_point', 0),
                item_data.get('safety_stock', 0),
                item_data.get('current_stock', 0),
                item_data.get('safety_stock', 0),  # min_stock = safety_stock
                item_data.get('eoq', 0) * 2,  # max_stock = 2x EOQ
                item_data.get('shelf_life_days'),
                item_data.get('expiry_date')
            ))
            
            self.conn.commit()
            return cursor.lastrowid
        except Exception as e:
            self.conn.rollback()
            raise e
    
    def record_sale(self, item_name, quantity, unit_price, sale_date=None, user_id=0):
        """Record a sale transaction and update stock (user-scoped)"""
        cursor = self.conn.cursor()
        
        if sale_date is None:
            sale_date = datetime.now().date()
        
        # Get item details (scoped to this user)
        item = self.get_item_by_name(item_name, user_id)
        if not item:
            raise ValueError(f"Item '{item_name}' not found in inventory")
        
        item_id = item['item_id']
        current_stock = item['current_stock']
        
        # Check if sufficient stock
        if current_stock < quantity:
            raise ValueError(f"Insufficient stock. Available: {current_stock}, Requested: {quantity}")
        
        # Record sale
        total_amount = quantity * unit_price
        cursor.execute('''
            INSERT INTO sales (user_id, item_id, item_name, quantity, unit_price, total_amount, sale_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, item_id, item_name, quantity, unit_price, total_amount, sale_date))
        
        sale_id = cursor.lastrowid
        
        # Update stock
        new_stock = current_stock - quantity
        cursor.execute('''
            UPDATE items SET current_stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE item_id = ? AND user_id = ?
        ''', (new_stock, item_id, user_id))
        
        # Record stock movement
        cursor.execute('''
            INSERT INTO stock_movements (
                user_id, item_id, item_name, movement_type, quantity,
                previous_stock, new_stock, reference_id, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, item_id, item_name, 'SALE', -quantity, current_stock, new_stock, sale_id, 'Sale transaction'))
        
        self.conn.commit()
        
        # Check if we need to create alert
        self.check_and_create_alerts(item_id, user_id)
        
        return sale_id
    
    def record_purchase(self, item_name, quantity, unit_cost, supplier=None, purchase_date=None, expiry_date=None, user_id=0):
        """Record a purchase/receipt and update stock (user-scoped)"""
        cursor = self.conn.cursor()
        
        if purchase_date is None:
            purchase_date = datetime.now().date()
        
        # Get item details (scoped to this user)
        item = self.get_item_by_name(item_name, user_id)
        if not item:
            raise ValueError(f"Item '{item_name}' not found in inventory")
        
        item_id = item['item_id']
        current_stock = item['current_stock']
        
        # Record purchase
        total_amount = quantity * unit_cost
        cursor.execute('''
            INSERT INTO purchases (
                user_id, item_id, item_name, quantity, unit_cost, total_amount,
                supplier, purchase_date, expiry_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, item_id, item_name, quantity, unit_cost, total_amount, supplier, purchase_date, expiry_date))
        
        purchase_id = cursor.lastrowid
        
        # Update stock
        new_stock = current_stock + quantity
        cursor.execute('''
            UPDATE items SET current_stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE item_id = ? AND user_id = ?
        ''', (new_stock, item_id, user_id))
        
        # Record stock movement
        cursor.execute('''
            INSERT INTO stock_movements (
                user_id, item_id, item_name, movement_type, quantity,
                previous_stock, new_stock, reference_id, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, item_id, item_name, 'PURCHASE', quantity, current_stock, new_stock, purchase_id, f'Purchase from {supplier or "supplier"}'))
        
        self.conn.commit()
        
        # Clear any low stock alerts
        self.clear_alerts_for_item(item_id, 'LOW_STOCK', user_id)
        
        return purchase_id
    
    def get_item_by_name(self, item_name, user_id=0):
        """Get item details by name (user-scoped)"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM items WHERE item_name = ? AND user_id = ?', (item_name, user_id))
        row = cursor.fetchone()
        return dict(row) if row else None
    
    def get_all_items(self, user_id=0):
        """Get all inventory items for a specific user, with FEFO batch info joined in."""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT
                i.*,
                -- FEFO batch details (earliest non-exhausted batch)
                bl_fefo.batch_number          AS batch_number,
                bl_fefo.mfd_date              AS mfd_date,
                bl_fefo.selling_price_per_unit AS selling_price_per_unit,
                COALESCE(
                    bl_fefo.expiry_date,
                    p.next_expiry_date,
                    i.expiry_date,
                    CASE
                        WHEN i.shelf_life_days IS NOT NULL THEN date(i.created_at, '+' || i.shelf_life_days || ' days')
                        ELSE NULL
                    END
                ) AS next_expiry_date,
                CASE
                    WHEN COALESCE(
                        bl_fefo.expiry_date,
                        p.next_expiry_date,
                        i.expiry_date,
                        CASE
                            WHEN i.shelf_life_days IS NOT NULL THEN date(i.created_at, '+' || i.shelf_life_days || ' days')
                            ELSE NULL
                        END
                    ) IS NOT NULL
                    THEN CAST(julianday(COALESCE(
                        bl_fefo.expiry_date,
                        p.next_expiry_date,
                        i.expiry_date,
                        CASE
                            WHEN i.shelf_life_days IS NOT NULL THEN date(i.created_at, '+' || i.shelf_life_days || ' days')
                            ELSE NULL
                        END
                    )) - julianday('now') AS INTEGER)
                    ELSE NULL
                END AS days_to_expiry
            FROM items i
            -- Join earliest active batch (FEFO)
            LEFT JOIN (
                SELECT item_id,
                       batch_number, mfd_date, expiry_date, selling_price_per_unit,
                       ROW_NUMBER() OVER (PARTITION BY item_id ORDER BY
                           CASE WHEN expiry_date IS NULL THEN 1 ELSE 0 END,
                           expiry_date ASC) AS rn
                FROM batch_ledger
                WHERE user_id = ? AND quantity_available > 0 AND status != 'EXHAUSTED'
            ) bl_fefo ON bl_fefo.item_id = i.item_id AND bl_fefo.rn = 1
            LEFT JOIN (
                SELECT item_name, MIN(expiry_date) AS next_expiry_date
                FROM purchases
                WHERE expiry_date IS NOT NULL
                  AND TRIM(expiry_date) != ''
                  AND user_id = ?
                GROUP BY item_name
            ) p ON p.item_name = i.item_name
            WHERE i.user_id = ?
            ORDER BY i.item_name
        ''', (user_id, user_id, user_id))
        return [dict(row) for row in cursor.fetchall()]

    def get_dashboard_data(self, user_id=0):
        """Get dashboard summary data for a specific user"""
        cursor = self.conn.cursor()
        
        # Total items
        cursor.execute('SELECT COUNT(*) as total FROM items WHERE user_id = ?', (user_id,))
        total_items = cursor.fetchone()['total']
        
        # Items needing reorder
        cursor.execute('''
            SELECT COUNT(*) as count FROM items 
            WHERE current_stock <= reorder_point AND user_id = ?
        ''', (user_id,))
        items_to_reorder = cursor.fetchone()['count']
        
        # Out of stock items
        cursor.execute('SELECT COUNT(*) as count FROM items WHERE current_stock = 0 AND user_id = ?', (user_id,))
        out_of_stock = cursor.fetchone()['count']
        
        # Total inventory value
        cursor.execute('SELECT SUM(current_stock * unit_cost) as value FROM items WHERE user_id = ?', (user_id,))
        inventory_value = cursor.fetchone()['value'] or 0
        
        # Today's sales
        cursor.execute('''
            SELECT COUNT(*) as count, SUM(total_amount) as total
            FROM sales WHERE sale_date = DATE('now') AND user_id = ?
        ''', (user_id,))
        today_sales = cursor.fetchone()
        
        # Active alerts
        cursor.execute('SELECT COUNT(*) as count FROM alerts WHERE is_read = 0 AND user_id = ?', (user_id,))
        active_alerts = cursor.fetchone()['count']
        
        return {
            'total_items': total_items,
            'items_to_reorder': items_to_reorder,
            'out_of_stock': out_of_stock,
            'inventory_value': round(inventory_value, 2),
            'today_sales_count': today_sales['count'],
            'today_sales_amount': round(today_sales['total'] or 0, 2),
            'active_alerts': active_alerts
        }
    
    def get_items_below_reorder_point(self, user_id=0):
        """Get items that need reordering for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT *, (reorder_point + eoq - current_stock) as suggested_order_qty
            FROM items 
            WHERE current_stock <= reorder_point AND user_id = ?
            ORDER BY current_stock ASC
        ''', (user_id,))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_recent_sales(self, days=7, user_id=0):
        """Get recent sales transactions for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM sales 
            WHERE sale_date >= DATE('now', '-' || ? || ' days')
              AND user_id = ?
            ORDER BY sale_date DESC, created_at DESC
            LIMIT 100
        ''', (days, user_id))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_recent_purchases(self, days=7, user_id=0):
        """Get recent purchase transactions for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM purchases 
            WHERE purchase_date >= DATE('now', '-' || ? || ' days')
              AND user_id = ?
            ORDER BY purchase_date DESC, created_at DESC
            LIMIT 100
        ''', (days, user_id))
        return [dict(row) for row in cursor.fetchall()]
    
    def check_and_create_alerts(self, item_id, user_id=0):
        """Check item and create alerts if needed for a specific user"""
        cursor = self.conn.cursor()
        
        # Get item details
        cursor.execute('SELECT * FROM items WHERE item_id = ? AND user_id = ?', (item_id, user_id))
        item = dict(cursor.fetchone())
        
        current_stock = item['current_stock']
        reorder_point = item['reorder_point']
        safety_stock = item['safety_stock']
        item_name = item['item_name']
        
        # Check for low stock
        if current_stock <= safety_stock and current_stock > 0:
            self.create_alert(
                item_id, item_name, 'LOW_STOCK', 'CRITICAL',
                f'{item_name} is at critical level ({current_stock} units)',
                current_stock,
                f'Order {item["eoq"]} units immediately',
                user_id
            )
        elif current_stock <= reorder_point:
            self.create_alert(
                item_id, item_name, 'REORDER', 'WARNING',
                f'{item_name} has reached reorder point ({current_stock} units)',
                current_stock,
                f'Order {item["eoq"]} units soon',
                user_id
            )
        
        # Check for stockout
        if current_stock == 0:
            self.create_alert(
                item_id, item_name, 'STOCKOUT', 'CRITICAL',
                f'{item_name} is OUT OF STOCK!',
                0,
                f'URGENT: Order {item["eoq"]} units immediately',
                user_id
            )
    
    def create_alert(self, item_id, item_name, alert_type, severity, message, current_stock, recommended_action, user_id=0):
        """Create an alert with enhanced ordering recommendations for a specific user"""
        cursor = self.conn.cursor()
        
        # Check if similar alert already exists and is unread
        cursor.execute('''
            SELECT alert_id FROM alerts 
            WHERE item_id = ? AND alert_type = ? AND is_read = 0 AND user_id = ?
        ''', (item_id, alert_type, user_id))
        
        if cursor.fetchone():
            return  # Alert already exists
        
        # Get item details for enhanced recommendation
        cursor.execute('SELECT * FROM items WHERE item_id = ?', (item_id,))
        item = dict(cursor.fetchone())
        
        # Calculate recommended order quantity
        eoq = item.get('eoq', 0)
        reorder_point = item.get('reorder_point', 0)
        safety_stock = item.get('safety_stock', 0)
        unit_cost = item.get('unit_cost', 0)
        
        # Enhanced recommendation based on alert type
        if alert_type == 'STOCKOUT':
            recommended_qty = eoq if eoq > 0 else 100  # Emergency order
            enhanced_action = f"URGENT: Order {recommended_qty} units immediately (EOQ: {eoq}). Estimated cost: ₹{recommended_qty * unit_cost:.2f}"
        elif alert_type == 'LOW_STOCK':
            shortage = (eoq + safety_stock) - current_stock
            recommended_qty = max(eoq, shortage)
            enhanced_action = f"Order {recommended_qty} units soon. Current stock: {current_stock}, Target: {eoq + safety_stock}"
        elif alert_type == 'REORDER':
            recommended_qty = eoq
            enhanced_action = f"Time to reorder. Suggested quantity: {recommended_qty} units at ₹{unit_cost:.2f} each"
        else:
            enhanced_action = recommended_action
        
        cursor.execute('''
            INSERT INTO alerts (
                item_id, item_name, alert_type, severity, message,
                current_stock, recommended_action, user_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (item_id, item_name, alert_type, severity, message, current_stock, enhanced_action, user_id))
        
        self.conn.commit()
    
    def get_active_alerts(self, user_id=0):
        """Get all unread alerts for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM alerts 
            WHERE is_read = 0 AND user_id = ?
            ORDER BY severity DESC, created_at DESC
        ''', (user_id,))
        return [dict(row) for row in cursor.fetchall()]
    
    def mark_alert_read(self, alert_id, user_id=0):
        """Mark alert as read for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('UPDATE alerts SET is_read = 1 WHERE alert_id = ? AND user_id = ?', (alert_id, user_id))
        self.conn.commit()
    
    def clear_alerts_for_item(self, item_id, alert_type=None, user_id=0):
        """Clear alerts for an item for a specific user"""
        cursor = self.conn.cursor()
        if alert_type:
            cursor.execute('''
                UPDATE alerts SET is_read = 1 
                WHERE item_id = ? AND alert_type = ? AND is_read = 0 AND user_id = ?
            ''', (item_id, alert_type, user_id))
        else:
            cursor.execute('''
                UPDATE alerts SET is_read = 1 
                WHERE item_id = ? AND is_read = 0 AND user_id = ?
            ''', (item_id, user_id))
        self.conn.commit()

    # ─── Phase 4: Batch & Expiry Methods ───────────────────────────────────

    def upsert_batch_from_grn(self, user_id, item_id, batch_number, mfd_date, expiry_date, quantity_received, grn_id=None,
                               selling_price_per_unit=None, pack_size=1, purchase_price_per_pack=None):
        """Create/update batch ledger entry and register IN movement from GRN."""
        cursor = self.conn.cursor()
        qty = float(quantity_received or 0)
        if qty <= 0:
            return None

        today = datetime.now().strftime('%Y-%m-%d')
        status = 'EXPIRED' if expiry_date and expiry_date < today else 'ACTIVE'
        pack_size = int(pack_size or 1)
        qty_in_packs = qty  # quantity_received is already in packs (strips/bottles)

        cursor.execute('''
            SELECT batch_id, quantity_received, quantity_available
            FROM batch_ledger
            WHERE user_id = ? AND item_id = ? AND batch_number = ? AND expiry_date = ?
        ''', (user_id, item_id, batch_number, expiry_date))
        existing = cursor.fetchone()

        if existing:
            batch_id = existing['batch_id']
            new_received = float(existing['quantity_received'] or 0) + qty
            # For tablets: quantity_available is stored in individual units
            new_available = float(existing['quantity_available'] or 0) + (qty * pack_size)
            cursor.execute('''
                UPDATE batch_ledger
                SET quantity_received = ?, quantity_available = ?,
                    mfd_date = COALESCE(?, mfd_date), status = ?,
                    selling_price_per_unit = COALESCE(?, selling_price_per_unit),
                    purchase_price_per_pack = COALESCE(?, purchase_price_per_pack),
                    quantity_in_packs = COALESCE(quantity_in_packs, 0) + ?,
                    pack_size = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE batch_id = ?
            ''', (new_received, new_available, mfd_date, status,
                  selling_price_per_unit, purchase_price_per_pack, qty_in_packs,
                  pack_size, batch_id))
        else:
            # For tablets: quantity_available = packs * tabs_per_pack
            qty_available = qty * pack_size
            cursor.execute('''
                INSERT INTO batch_ledger
                    (user_id, item_id, batch_number, mfd_date, expiry_date,
                     quantity_received, quantity_available, status,
                     selling_price_per_unit, purchase_price_per_pack,
                     quantity_in_packs, pack_size)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, item_id, batch_number, mfd_date, expiry_date,
                  qty, qty_available, status,
                  selling_price_per_unit, purchase_price_per_pack,
                  qty_in_packs, pack_size))
            batch_id = cursor.lastrowid

        cursor.execute('''
            INSERT INTO batch_movements
                (user_id, batch_id, movement_type, quantity, reference_type, reference_id, notes)
            VALUES (?, ?, 'IN', ?, 'GRN', ?, ?)
        ''', (user_id, batch_id, qty, grn_id, f'GRN receipt for batch {batch_number}'))

        self.conn.commit()
        return batch_id

    def bootstrap_batches_from_inventory(self, user_id):
        """Auto-create batch_ledger rows for items that have no batch yet.

        For each item in the `items` table that has current_stock > 0 and no
        corresponding batch_ledger entry, we create one batch with a generated
        batch number (INV-<item_id>-001) so expiry alerts can fire immediately.
        Items with no expiry_date get a batch entry too (expiry stays NULL, no alert).
        Returns count of new batch records created.
        """
        cursor = self.conn.cursor()

        cursor.execute('''
            SELECT item_id, item_name, current_stock, expiry_date
            FROM items
            WHERE user_id = ?
              AND current_stock > 0
              AND expiry_date IS NOT NULL
        ''', (user_id,))
        all_items = cursor.fetchall()

        created = 0
        today = datetime.now().strftime('%Y-%m-%d')

        for row in all_items:
            item_id = row['item_id']
            batch_number = f'INV-{item_id:04d}-001'

            # Skip if a batch already exists for this item
            cursor.execute('''
                SELECT batch_id FROM batch_ledger
                WHERE user_id = ? AND item_id = ? AND batch_number = ?
            ''', (user_id, item_id, batch_number))
            if cursor.fetchone():
                continue

            expiry_date = row['expiry_date']
            status = 'EXPIRED' if expiry_date and expiry_date < today else 'ACTIVE'
            qty = float(row['current_stock'] or 0)

            cursor.execute('''
                INSERT INTO batch_ledger
                    (user_id, item_id, batch_number, mfd_date, expiry_date,
                     quantity_received, quantity_available, status)
                VALUES (?, ?, ?, NULL, ?, ?, ?, ?)
            ''', (user_id, item_id, batch_number, expiry_date, qty, qty, status))
            batch_id = cursor.lastrowid

            cursor.execute('''
                INSERT INTO batch_movements
                    (user_id, batch_id, movement_type, quantity, reference_type, reference_id, notes)
                VALUES (?, ?, 'IN', ?, 'BOOTSTRAP', NULL, 'Auto-created from existing inventory')
            ''', (user_id, batch_id, qty))
            created += 1

        self.conn.commit()
        return created

    def get_fifo_batches(self, user_id, item_id):
        """Return active batches for an item ordered oldest-expiry-first (FEFO)."""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT
                bl.batch_id, bl.batch_number, bl.expiry_date, bl.quantity_available,
                bl.selling_price_per_unit, bl.pack_size,
                CAST(julianday(bl.expiry_date) - julianday('now') AS INTEGER) AS days_to_expiry
            FROM batch_ledger bl
            WHERE bl.user_id = ?
              AND bl.item_id = ?
              AND bl.quantity_available > 0
              AND bl.status != 'EXPIRED'
            ORDER BY
                CASE WHEN bl.expiry_date IS NULL THEN 1 ELSE 0 END,
                bl.expiry_date ASC
        ''', (user_id, item_id))
        return [dict(r) for r in cursor.fetchall()]

    def get_batch_ledger(self, user_id, item_id=None, include_empty=False):
        """Get batch ledger with item and expiry metadata."""
        cursor = self.conn.cursor()
        sql = '''
            SELECT
                bl.batch_id, bl.item_id, i.item_name, bl.batch_number, bl.mfd_date, bl.expiry_date,
                bl.quantity_received, bl.quantity_available, bl.location_id, bl.status,
                CAST(julianday(bl.expiry_date) - julianday('now') AS INTEGER) AS days_to_expiry,
                bl.created_at, bl.updated_at
            FROM batch_ledger bl
            LEFT JOIN items i ON bl.item_id = i.item_id AND i.user_id = bl.user_id
            WHERE bl.user_id = ?
        '''
        params = [user_id]
        if item_id is not None:
            sql += ' AND bl.item_id = ?'
            params.append(item_id)
        if not include_empty:
            sql += ' AND bl.quantity_available > 0'
        sql += ' ORDER BY bl.expiry_date ASC, bl.batch_number ASC'

        cursor.execute(sql, tuple(params))
        return [dict(row) for row in cursor.fetchall()]

    def refresh_expiry_alerts(self, user_id, red_days=30, orange_days=60, yellow_days=90):
        """Rebuild expiry alerts from active batch ledger records.

        Thresholds (days to expiry):
          red_days    — closest to expiry, most urgent  (default ≤ 30 days)
          orange_days — medium urgency                   (default ≤ 60 days)
          yellow_days — early warning, least urgent      (default ≤ 90 days)
        """
        cursor = self.conn.cursor()

        cursor.execute('DELETE FROM expiry_alerts WHERE user_id = ?', (user_id,))

        cursor.execute('''
            SELECT batch_id, item_id,
                   CAST(julianday(expiry_date) - julianday('now') AS INTEGER) AS days_to_expiry
            FROM batch_ledger
            WHERE user_id = ?
              AND quantity_available > 0
              AND expiry_date IS NOT NULL
        ''', (user_id,))
        rows = cursor.fetchall()

        created_count = 0
        for row in rows:
            days_to_expiry = int(row['days_to_expiry']) if row['days_to_expiry'] is not None else 99999
            if days_to_expiry <= 0:
                alert_status = 'RED'
            elif days_to_expiry <= int(red_days):
                alert_status = 'RED'
            elif days_to_expiry <= int(orange_days):
                alert_status = 'ORANGE'
            elif days_to_expiry <= int(yellow_days):
                alert_status = 'YELLOW'
            else:
                continue

            cursor.execute('''
                INSERT INTO expiry_alerts
                    (user_id, item_id, batch_id, days_to_expiry, alert_status, acknowledged, is_resolved)
                VALUES (?, ?, ?, ?, ?, 0, 0)
            ''', (user_id, row['item_id'], row['batch_id'], days_to_expiry, alert_status))
            created_count += 1

        self.conn.commit()
        return created_count

    def get_expiry_alerts(self, user_id, include_acknowledged=False):
        """Return expiry alerts joined with item and batch info."""
        cursor = self.conn.cursor()
        sql = '''
            SELECT
                ea.alert_id, ea.item_id, i.item_name, ea.batch_id, bl.batch_number, bl.expiry_date,
                ea.days_to_expiry, ea.alert_status, ea.acknowledged, ea.acknowledged_at,
                ea.created_at, ea.updated_at
            FROM expiry_alerts ea
            LEFT JOIN batch_ledger bl ON ea.batch_id = bl.batch_id
            LEFT JOIN items i ON ea.item_id = i.item_id AND i.user_id = ea.user_id
            WHERE ea.user_id = ?
        '''
        params = [user_id]
        if not include_acknowledged:
            sql += ' AND ea.acknowledged = 0'
        sql += ' ORDER BY ea.days_to_expiry ASC, ea.created_at DESC'

        cursor.execute(sql, tuple(params))
        return [dict(row) for row in cursor.fetchall()]

    def acknowledge_expiry_alert(self, user_id, alert_id):
        """Mark one expiry alert as acknowledged."""
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE expiry_alerts
            SET acknowledged = 1, acknowledged_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ? AND alert_id = ?
        ''', (user_id, alert_id))
        self.conn.commit()
        return cursor.rowcount > 0
    
    def get_sales_trend(self, item_name, days=30, user_id=0):
        """Get sales trend for an item for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT DATE(sale_date) as date, SUM(quantity) as total_quantity
            FROM sales
            WHERE item_name = ? AND sale_date >= DATE('now', '-' || ? || ' days') AND user_id = ?
            GROUP BY DATE(sale_date)
            ORDER BY date
        ''', (item_name, days, user_id))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_stock_movement_history(self, item_name, limit=50, user_id=0):
        """Get stock movement history for an item for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM stock_movements
            WHERE item_name = ? AND user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        ''', (item_name, user_id, limit))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_stock_movement_history(self, item_name, limit=50, user_id=0):
        """Get stock movement history for an item for a specific user"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM stock_movements
            WHERE item_name = ? AND user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        ''', (item_name, user_id, limit))
        return [dict(row) for row in cursor.fetchall()]

    # ─── Phase 1: Master Data CRUD Methods ──────────────────────────────────

    # Units Master
    def add_unit(self, user_id, unit_code, unit_name, short_name=None, decimal_places=2):
        """Add a new unit to units master"""
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO units_master (user_id, unit_code, unit_name, short_name, decimal_places)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, (unit_code or '').strip().upper(), unit_name.strip(), short_name, decimal_places))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Unit code '{unit_code}' already exists for this user")

    def get_units(self, user_id, active_only=True):
        """Get all units for a user"""
        cursor = self.conn.cursor()
        sql = 'SELECT * FROM units_master WHERE user_id = ?'
        if active_only:
            sql += ' AND is_active = 1'
        sql += ' ORDER BY sort_order, unit_name'
        cursor.execute(sql, (user_id,))
        return [dict(row) for row in cursor.fetchall()]

    # Packing Types Master
    def add_packing_type(self, user_id, packing_name, packing_short_code=None):
        """Add a new packing type"""
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO packing_types_master (user_id, packing_name, packing_short_code)
                VALUES (?, ?, ?)
            ''', (user_id, packing_name.strip(), packing_short_code))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Packing type '{packing_name}' already exists for this user")

    def get_packing_types(self, user_id, active_only=True):
        """Get all packing types for a user"""
        cursor = self.conn.cursor()
        sql = 'SELECT * FROM packing_types_master WHERE user_id = ?'
        if active_only:
            sql += ' AND is_active = 1'
        sql += ' ORDER BY sort_order, packing_name'
        cursor.execute(sql, (user_id,))
        return [dict(row) for row in cursor.fetchall()]

    # Item Master
    def add_item_master(self, user_id, item_name, **kwargs):
        """Add an item to item master with extended attributes"""
        cursor = self.conn.cursor()
        item_code = (kwargs.get('item_code') or '').strip() or item_name.replace(' ', '_').upper()[:20]
        
        try:
            cursor.execute('''
                INSERT INTO item_master_extended (
                    user_id, item_code, item_name, hsn_code, sac_code, gst_slab_percent,
                    company_name, manufacturer_name, unit_id, packing_id, packing_qty,
                    mrp, purchase_rate, selling_rate, shelf_life_days, rack_location,
                    minimum_stock, maximum_stock, reorder_quantity,
                    is_schedule_h, is_schedule_h1, is_schedule_x, is_narcotic,
                    requires_prescription, allow_free_sale
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id, item_code, item_name.strip(),
                kwargs.get('hsn_code'), kwargs.get('sac_code'), kwargs.get('gst_slab_percent', 0),
                kwargs.get('company_name'), kwargs.get('manufacturer_name'),
                kwargs.get('unit_id'), kwargs.get('packing_id'), kwargs.get('packing_qty', 1),
                kwargs.get('mrp'), kwargs.get('purchase_rate'), kwargs.get('selling_rate'),
                kwargs.get('shelf_life_days'), kwargs.get('rack_location'),
                kwargs.get('minimum_stock', 0), kwargs.get('maximum_stock', 0), kwargs.get('reorder_quantity'),
                1 if kwargs.get('is_schedule_h') else 0,
                1 if kwargs.get('is_schedule_h1') else 0,
                1 if kwargs.get('is_schedule_x') else 0,
                1 if kwargs.get('is_narcotic') else 0,
                1 if kwargs.get('requires_prescription') else 0,
                1 if kwargs.get('allow_free_sale', True) else 0
            ))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Item code '{item_code}' already exists for this user")

    def get_item_masters(self, user_id, active_only=True):
        """Get all items from item master"""
        cursor = self.conn.cursor()
        sql = '''
            SELECT im.*, u.unit_name, u.short_name, p.packing_name
            FROM item_master_extended im
            LEFT JOIN units_master u ON im.unit_id = u.unit_id
            LEFT JOIN packing_types_master p ON im.packing_id = p.packing_id
            WHERE im.user_id = ?
        '''
        if active_only:
            sql += ' AND im.is_active = 1'
        sql += ' ORDER BY im.item_name'
        cursor.execute(sql, (user_id,))
        return [dict(row) for row in cursor.fetchall()]

    # Customer Master
    def add_customer(self, user_id, customer_name, **kwargs):
        """Add a customer to customer master"""
        cursor = self.conn.cursor()
        customer_code = (kwargs.get('customer_code') or '').strip() or f"CUST-{int(datetime.now().timestamp())}"
        
        try:
            cursor.execute('''
                INSERT INTO customer_master (
                    user_id, customer_code, customer_name, customer_type, phone, email,
                    gstin, address, city, state, postal_code, credit_limit, credit_days,
                    customer_since, default_payment_mode
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id, customer_code, customer_name.strip(), kwargs.get('customer_type'),
                kwargs.get('phone'), kwargs.get('email'), kwargs.get('gstin'),
                kwargs.get('address'), kwargs.get('city'), kwargs.get('state'),
                kwargs.get('postal_code'), kwargs.get('credit_limit', 0), kwargs.get('credit_days', 0),
                kwargs.get('customer_since') or datetime.now().date(),
                kwargs.get('default_payment_mode', 'cash')
            ))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Customer code '{customer_code}' already exists for this user")

    def get_customers(self, user_id, active_only=True):
        """Get all customers for a user"""
        cursor = self.conn.cursor()
        sql = 'SELECT * FROM customer_master WHERE user_id = ?'
        if active_only:
            sql += ' AND is_active = 1'
        sql += ' ORDER BY customer_name'
        cursor.execute(sql, (user_id,))
        return [dict(row) for row in cursor.fetchall()]

    def update_customer_outstanding(self, customer_id, user_id, amount_change):
        """Update customer outstanding amount"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT outstanding_amount FROM customer_master
            WHERE customer_id = ? AND user_id = ?
        ''', (customer_id, user_id))
        row = cursor.fetchone()
        if not row:
            raise ValueError('Customer not found')
        
        new_outstanding = float(row['outstanding_amount'] or 0) + float(amount_change)
        cursor.execute('''
            UPDATE customer_master
            SET outstanding_amount = ?
            WHERE customer_id = ? AND user_id = ?
        ''', (new_outstanding, customer_id, user_id))
        self.conn.commit()

    # Supplier Master
    def add_supplier(self, user_id, supplier_name, **kwargs):
        """Add a supplier to supplier master"""
        cursor = self.conn.cursor()
        supplier_code = (kwargs.get('supplier_code') or '').strip() or f"SUPP-{int(datetime.now().timestamp())}"
        
        try:
            cursor.execute('''
                INSERT INTO supplier_master (
                    user_id, supplier_code, supplier_name, phone, email,
                    gstin, drug_license_no, address, city, state, postal_code,
                    credit_limit, credit_days, supplier_since, default_payment_mode
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id, supplier_code, supplier_name.strip(), kwargs.get('phone'),
                kwargs.get('email'), kwargs.get('gstin'), kwargs.get('drug_license_no'),
                kwargs.get('address'), kwargs.get('city'), kwargs.get('state'),
                kwargs.get('postal_code'), kwargs.get('credit_limit', 0), kwargs.get('credit_days', 0),
                kwargs.get('supplier_since') or datetime.now().date(),
                kwargs.get('default_payment_mode', 'cash')
            ))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Supplier code '{supplier_code}' already exists for this user")

    def get_suppliers(self, user_id, active_only=True):
        """Get all suppliers for a user"""
        cursor = self.conn.cursor()
        sql = 'SELECT * FROM supplier_master WHERE user_id = ?'
        if active_only:
            sql += ' AND is_active = 1'
        sql += ' ORDER BY supplier_name'
        cursor.execute(sql, (user_id,))
        return [dict(row) for row in cursor.fetchall()]

    def update_supplier_outstanding(self, supplier_id, user_id, amount_change):
        """Update supplier outstanding amount"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT outstanding_amount FROM supplier_master
            WHERE supplier_id = ? AND user_id = ?
        ''', (supplier_id, user_id))
        row = cursor.fetchone()
        if not row:
            raise ValueError('Supplier not found')
        
        new_outstanding = float(row['outstanding_amount'] or 0) + float(amount_change)
        cursor.execute('''
            UPDATE supplier_master
            SET outstanding_amount = ?
            WHERE supplier_id = ? AND user_id = ?
        ''', (new_outstanding, supplier_id, user_id))
        self.conn.commit()

    # Payment Modes Master
    def add_payment_mode(self, user_id, mode_code, mode_name, mode_type=None):
        """Add a payment mode"""
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO payment_modes_master (user_id, mode_code, mode_name, mode_type)
                VALUES (?, ?, ?, ?)
            ''', (user_id, (mode_code or '').strip().upper(), mode_name.strip(), mode_type))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Payment mode '{mode_code}' already exists for this user")

    def get_payment_modes(self, user_id, active_only=True):
        """Get all payment modes for a user"""
        cursor = self.conn.cursor()
        sql = 'SELECT * FROM payment_modes_master WHERE user_id = ?'
        if active_only:
            sql += ' AND is_active = 1'
        sql += ' ORDER BY sort_order, mode_name'
        cursor.execute(sql, (user_id,))
        return [dict(row) for row in cursor.fetchall()]

    # ═══════════════════════════════════════════════════════════════════════════
    # BILLING CRUD METHODS (Phase 2: Billing Engine)
    # ═══════════════════════════════════════════════════════════════════════════
    
    def create_bill(self, user_id, customer_id, bill_number, bill_date, payment_mode_id, notes=None):
        """Create a new bill header"""
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO bills (user_id, customer_id, bill_number, bill_date, payment_mode_id, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, customer_id, bill_number, bill_date, payment_mode_id, notes))
            self.conn.commit()
            return cursor.lastrowid
        except Exception as e:
            self.conn.rollback()
            raise ValueError(f'Error creating bill: {str(e)}')
    
    def add_bill_item(self, bill_id, item_id, quantity, unit_price, gst_slab, batch_number=None, expiry_date=None):
        """Add item to a bill with automatic GST calculation"""
        cursor = self.conn.cursor()
        try:
            gst_amount = (unit_price * quantity * gst_slab) / 100
            item_total = (unit_price * quantity) + gst_amount
            
            cursor.execute('''
                INSERT INTO bill_items (bill_id, item_id, quantity, unit_price, gst_slab, gst_amount, item_total, batch_number, expiry_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (bill_id, item_id, quantity, unit_price, gst_slab, gst_amount, item_total, batch_number, expiry_date))
            self.conn.commit()
            return cursor.lastrowid
        except Exception as e:
            self.conn.rollback()
            raise ValueError(f'Error adding bill item: {str(e)}')
    
    def remove_bill_item(self, bill_item_id):
        """Remove an item from a bill"""
        cursor = self.conn.cursor()
        try:
            cursor.execute('DELETE FROM bill_items WHERE bill_item_id = ?', (bill_item_id,))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise ValueError(f'Error removing bill item: {str(e)}')
    
    def get_bill_items(self, bill_id):
        """Get all items in a bill with item details"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT 
                bi.bill_item_id,
                bi.bill_id,
                bi.item_id,
                COALESCE(i.item_name, bi.item_id) as item_name,
                bi.quantity,
                bi.unit_price,
                bi.gst_slab,
                bi.gst_amount,
                bi.item_total,
                bi.batch_number,
                bi.expiry_date
            FROM bill_items bi
            LEFT JOIN items i ON bi.item_id = i.item_id
            WHERE bi.bill_id = ?
            ORDER BY bi.created_at
        ''', (bill_id,))
        return [dict(row) for row in cursor.fetchall()]
    
    def finalize_bill(self, bill_id, discount_amount=0, discount_percent=0):
        """Finalize a bill by calculating totals and checking customer credit"""
        cursor = self.conn.cursor()
        try:
            # Get all bill items
            cursor.execute('SELECT COALESCE(SUM(item_total), 0) as total FROM bill_items WHERE bill_id = ?', (bill_id,))
            subtotal = cursor.fetchone()[0]
            
            # Calculate totals
            total_gst = subtotal - (subtotal / 1.18)  # Approximate GST extraction
            bill_subtotal = subtotal - total_gst
            
            if discount_amount == 0 and discount_percent > 0:
                discount_amount = (bill_subtotal * discount_percent) / 100
            
            final_total = subtotal - discount_amount
            
            # Update bill with totals
            cursor.execute('''
                UPDATE bills
                SET subtotal = ?, total_gst = ?, discount_amount = ?, discount_percent = ?, total_amount = ?, payment_status = 'completed'
                WHERE bill_id = ?
            ''', (bill_subtotal, total_gst, discount_amount, discount_percent, final_total, bill_id))
            
            self.conn.commit()
            return {
                'bill_id': bill_id,
                'subtotal': bill_subtotal,
                'total_gst': total_gst,
                'discount_amount': discount_amount,
                'total_amount': final_total
            }
        except Exception as e:
            self.conn.rollback()
            raise ValueError(f'Error finalizing bill: {str(e)}')
    
    def get_bill(self, bill_id):
        """Get complete bill details including customer and items"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT 
                b.bill_id,
                b.user_id,
                b.bill_number,
                b.bill_date,
                b.bill_time,
                b.customer_id,
                c.customer_name,
                c.customer_code,
                c.customer_type,
                c.phone,
                c.email,
                c.city,
                c.credit_limit,
                c.outstanding_amount,
                b.subtotal,
                b.total_gst,
                b.discount_amount,
                b.discount_percent,
                b.total_amount,
                b.payment_mode_id,
                pm.mode_name,
                b.payment_status,
                b.notes
            FROM bills b
            LEFT JOIN customer_master c ON b.customer_id = c.customer_id
            LEFT JOIN payment_modes_master pm ON b.payment_mode_id = pm.payment_mode_id
            WHERE b.bill_id = ?
        ''', (bill_id,))
        row = cursor.fetchone()
        if row:
            bill_dict = dict(row)
            bill_dict['items'] = self.get_bill_items(bill_id)
            return bill_dict
        return None
    
    def get_user_bills(self, user_id, limit=100, offset=0, customer_id=None):
        """Get all bills for a user with pagination"""
        cursor = self.conn.cursor()
        sql = '''
            SELECT 
                b.bill_id,
                b.bill_number,
                b.bill_date,
                c.customer_name,
                c.customer_code,
                b.total_amount,
                b.payment_status,
                COUNT(bi.bill_item_id) as item_count
            FROM bills b
            LEFT JOIN customer_master c ON b.customer_id = c.customer_id
            LEFT JOIN bill_items bi ON b.bill_id = bi.bill_id
            WHERE b.user_id = ?
        '''
        params = [user_id]
        
        if customer_id:
            sql += ' AND b.customer_id = ?'
            params.append(customer_id)
        
        sql += ' GROUP BY b.bill_id ORDER BY b.bill_date DESC, b.bill_id DESC LIMIT ? OFFSET ?'
        params.extend([limit, offset])
        
        cursor.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]
    
    def check_customer_credit(self, customer_id, proposed_amount):
        """Check if customer can make a purchase given credit limit and outstanding"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT credit_limit, outstanding
            FROM customer_master
            WHERE customer_id = ?
        ''', (customer_id,))
        row = cursor.fetchone()
        if not row:
            return {'can_proceed': False, 'reason': 'Customer not found'}
        
        credit_limit = row[0] or 0
        outstanding = row[1] or 0
        available_credit = credit_limit - outstanding
        
        if available_credit < proposed_amount:
            return {
                'can_proceed': False,
                'available_credit': available_credit,
                'required_amount': proposed_amount,
                'shortfall': proposed_amount - available_credit,
                'reason': f'Insufficient credit. Available: ₹{available_credit}, Required: ₹{proposed_amount}'
            }
        
        return {'can_proceed': True, 'available_credit': available_credit}

    def seed_default_units_and_modes(self, user_id):
        """Seed default units and payment modes when user first sets up masters"""
        try:
            # Check if already seeded
            cursor = self.conn.cursor()
            cursor.execute('SELECT COUNT(*) AS count FROM units_master WHERE user_id = ?', (user_id,))
            count = int((cursor.fetchone() or [0])[0])
            
            if count > 0:
                return  # Already seeded
            
            default_units = [
                ('TAB', 'Tablet', 'TAB'),
                ('CAP', 'Capsule', 'CAP'),
                ('ML', 'Milliliter', 'ML'),
                ('GM', 'Gram', 'GM'),
                ('KG', 'Kilogram', 'KG'),
                ('INJ', 'Injection', 'INJ'),
                ('VIAL', 'Vial', 'VIAL'),
                ('STRIP', 'Strip', 'STR'),
                ('BOX', 'Box', 'BOX'),
                ('BTL', 'Bottle', 'BTL'),
            ]
            for code, name, short in default_units:
                try:
                    self.add_unit(user_id, code, name, short)
                except:
                    pass  # Ignore duplicates
            
            default_modes = [
                ('CASH', 'Cash', 'instant'),
                ('CHEQUE', 'Cheque', 'delayed'),
                ('UPI', 'UPI', 'instant'),
                ('CARD', 'Credit/Debit Card', 'instant'),
                ('CREDIT', 'Credit/Due', 'delayed'),
                ('BANK', 'Bank Transfer', 'delayed'),
            ]
            for code, name, mtype in default_modes:
                try:
                    self.add_payment_mode(user_id, code, name, mtype)
                except:
                    pass
        except Exception:
            pass  # Silently ignore seeding errors
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()


# Global database instance
db = None

def get_db():
    """Get database instance"""
    global db
    if db is None:
        db = InventoryDatabase()
    return db
