"""
Phase 7 – Reports & Analytics
Patches shop-dashboard.html:
  1. Replaces the basic reports-tab HTML with a full 5-sub-tab UI
  2. Replaces loadReports() / calculateReportStats() with new functions
  3. Updates the switchTab trigger to call loadReportsTab()
"""

import re, sys

FILEPATH = r'C:\Users\Vivek\Documents\Workspace\OptiSolve_Inventory_Shop\shop-dashboard.html'

with open(FILEPATH, 'r', encoding='utf-8') as f:
    content = f.read()

# ============================================================
# 1.  NEW HTML  (replaces everything from <!-- REPORTS TAB -->
#     up to, but not including, <!-- OPTIMIZATION TAB )
# ============================================================
NEW_HTML = """\
                <!-- REPORTS TAB -->
                <div id="reports-tab" class="tab-content">
                    <!-- Header + date filter -->
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:20px;">
                        <h2 style="color:#1a202c;margin:0;">&#128202; Reports &amp; Analytics</h2>
                        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                            <label style="font-size:13px;color:#718096;font-weight:600;">From:</label>
                            <input type="date" id="repDateFrom" style="border:1px solid #e2e8f0;border-radius:6px;padding:6px 10px;font-size:13px;">
                            <label style="font-size:13px;color:#718096;font-weight:600;">To:</label>
                            <input type="date" id="repDateTo" style="border:1px solid #e2e8f0;border-radius:6px;padding:6px 10px;font-size:13px;">
                            <button onclick="loadReportsTab()" style="background:linear-gradient(135deg,#2FAE60,#25A858);color:white;border:none;padding:7px 16px;border-radius:6px;font-size:13px;font-weight:600;cursor:pointer;">Apply</button>
                        </div>
                    </div>
                    <!-- Sub-tab nav -->
                    <div style="display:flex;gap:0;border-bottom:2px solid #e2e8f0;margin-bottom:22px;overflow-x:auto;">
                        <button onclick="switchReportTab('sales')" id="repTab-sales" style="padding:10px 20px;border:none;background:none;font-size:13px;font-weight:600;color:#2FAE60;border-bottom:3px solid #2FAE60;cursor:pointer;white-space:nowrap;">&#128200; Sales</button>
                        <button onclick="switchReportTab('purchase')" id="repTab-purchase" style="padding:10px 20px;border:none;background:none;font-size:13px;font-weight:600;color:#718096;border-bottom:3px solid transparent;cursor:pointer;white-space:nowrap;">&#128722; Purchase</button>
                        <button onclick="switchReportTab('gst')" id="repTab-gst" style="padding:10px 20px;border:none;background:none;font-size:13px;font-weight:600;color:#718096;border-bottom:3px solid transparent;cursor:pointer;white-space:nowrap;">&#129534; GST</button>
                        <button onclick="switchReportTab('pl')" id="repTab-pl" style="padding:10px 20px;border:none;background:none;font-size:13px;font-weight:600;color:#718096;border-bottom:3px solid transparent;cursor:pointer;white-space:nowrap;">&#128176; P&amp;L</button>
                        <button onclick="switchReportTab('inventory')" id="repTab-inventory" style="padding:10px 20px;border:none;background:none;font-size:13px;font-weight:600;color:#718096;border-bottom:3px solid transparent;cursor:pointer;white-space:nowrap;">&#128230; Inventory</button>
                    </div>

                    <!-- ========== SALES SUB-TAB ========== -->
                    <div id="rep-content-sales">
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:22px;">
                            <div style="background:linear-gradient(135deg,#2FAE6015,#25A85815);padding:18px;border-radius:8px;border-left:4px solid #2FAE60;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Revenue</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-revenue">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#4facfe15,#00f2fe15);padding:18px;border-radius:8px;border-left:4px solid #4facfe;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Bills</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-bills">0</h3></div>
                            <div style="background:linear-gradient(135deg,#f59e0b15,#d9770615);padding:18px;border-radius:8px;border-left:4px solid #f59e0b;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Avg Bill</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-avgbill">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#8b5cf615,#7c3aed15);padding:18px;border-radius:8px;border-left:4px solid #8b5cf6;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">GST Collected</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-gst-total">&#8377;0</h3></div>
                        </div>
                        <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);margin-bottom:18px;">
                            <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">Daily Sales Breakdown</h3>
                            <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;">
                                <thead style="background:#f7fafc;border-bottom:2px solid #e2e8f0;"><tr>
                                    <th style="padding:10px 12px;text-align:left;font-weight:600;">Date</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Bills</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Revenue</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">GST</th>
                                </tr></thead>
                                <tbody id="repDailyBody"><tr><td colspan="4" style="text-align:center;padding:30px;color:#718096;">Loading...</td></tr></tbody>
                            </table></div>
                        </div>
                        <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);margin-bottom:18px;">
                            <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">Payment Mode Breakdown</h3>
                            <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;">
                                <thead style="background:#f7fafc;border-bottom:2px solid #e2e8f0;"><tr>
                                    <th style="padding:10px 12px;text-align:left;font-weight:600;">Mode</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Count</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Amount</th>
                                </tr></thead>
                                <tbody id="repPaymentBody"><tr><td colspan="3" style="text-align:center;padding:30px;color:#718096;">Loading...</td></tr></tbody>
                            </table></div>
                        </div>
                        <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);margin-bottom:18px;">
                            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                                <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0;">Top Selling Items</h3>
                                <button onclick="downloadRepCSV('items')" style="background:#f7fafc;border:1px solid #e2e8f0;padding:6px 12px;border-radius:6px;font-size:12px;cursor:pointer;font-weight:600;">&#11015; Items CSV</button>
                            </div>
                            <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;">
                                <thead style="background:#f7fafc;border-bottom:2px solid #e2e8f0;"><tr>
                                    <th style="padding:10px 12px;text-align:left;font-weight:600;">#</th>
                                    <th style="padding:10px 12px;text-align:left;font-weight:600;">Item</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Qty Sold</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Revenue</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">GST</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">% Share</th>
                                </tr></thead>
                                <tbody id="repTopItemsBody"><tr><td colspan="6" style="text-align:center;padding:30px;color:#718096;">Loading...</td></tr></tbody>
                            </table></div>
                        </div>
                        <div style="text-align:right;margin-bottom:8px;">
                            <button onclick="downloadRepCSV('sales')" style="background:linear-gradient(135deg,#2FAE60,#25A858);color:white;border:none;padding:9px 20px;border-radius:6px;font-size:13px;font-weight:600;cursor:pointer;">&#11015; Download Sales CSV</button>
                        </div>
                    </div>

                    <!-- ========== PURCHASE SUB-TAB ========== -->
                    <div id="rep-content-purchase" style="display:none;">
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:22px;">
                            <div style="background:linear-gradient(135deg,#2FAE6015,#25A85815);padding:18px;border-radius:8px;border-left:4px solid #2FAE60;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Total POs</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-po-count">0</h3></div>
                            <div style="background:linear-gradient(135deg,#4facfe15,#00f2fe15);padding:18px;border-radius:8px;border-left:4px solid #4facfe;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">PO Value</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-po-total">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#f59e0b15,#d9770615);padding:18px;border-radius:8px;border-left:4px solid #f59e0b;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Pending POs</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-po-pending">0</h3></div>
                            <div style="background:linear-gradient(135deg,#8b5cf615,#7c3aed15);padding:18px;border-radius:8px;border-left:4px solid #8b5cf6;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">GRN Total</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-grn-total">&#8377;0</h3></div>
                        </div>
                        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px;">
                            <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                                <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">Purchase Orders</h3>
                                <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:12px;">
                                    <thead style="background:#f7fafc;border-bottom:2px solid #e2e8f0;"><tr>
                                        <th style="padding:8px;text-align:left;font-weight:600;">PO #</th>
                                        <th style="padding:8px;text-align:left;font-weight:600;">Supplier</th>
                                        <th style="padding:8px;text-align:right;font-weight:600;">Amount</th>
                                        <th style="padding:8px;text-align:center;font-weight:600;">Status</th>
                                    </tr></thead>
                                    <tbody id="repPOListBody"><tr><td colspan="4" style="text-align:center;padding:20px;color:#718096;">Loading...</td></tr></tbody>
                                </table></div>
                            </div>
                            <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                                <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">Top Suppliers by Spend</h3>
                                <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:12px;">
                                    <thead style="background:#f7fafc;border-bottom:2px solid #e2e8f0;"><tr>
                                        <th style="padding:8px;text-align:left;font-weight:600;">Supplier</th>
                                        <th style="padding:8px;text-align:right;font-weight:600;">GRNs</th>
                                        <th style="padding:8px;text-align:right;font-weight:600;">Spend</th>
                                    </tr></thead>
                                    <tbody id="repSuppliersBody"><tr><td colspan="3" style="text-align:center;padding:20px;color:#718096;">Loading...</td></tr></tbody>
                                </table></div>
                            </div>
                        </div>
                    </div>

                    <!-- ========== GST SUB-TAB ========== -->
                    <div id="rep-content-gst" style="display:none;">
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-bottom:22px;">
                            <div style="background:linear-gradient(135deg,#2FAE6015,#25A85815);padding:18px;border-radius:8px;border-left:4px solid #2FAE60;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Taxable Amount</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-taxable-total">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#8b5cf615,#7c3aed15);padding:18px;border-radius:8px;border-left:4px solid #8b5cf6;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">GST Collected</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-gst-collected">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#4facfe15,#00f2fe15);padding:18px;border-radius:8px;border-left:4px solid #4facfe;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Gross Amount</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-gross-total">&#8377;0</h3></div>
                        </div>
                        <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                            <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">GST Slab-wise Breakdown</h3>
                            <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;">
                                <thead style="background:#f7fafc;border-bottom:2px solid #e2e8f0;"><tr>
                                    <th style="padding:10px 12px;text-align:left;font-weight:600;">Slab</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Taxable Amount</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">GST Collected</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Gross Amount</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Bills</th>
                                </tr></thead>
                                <tbody id="repGSTBody"><tr><td colspan="5" style="text-align:center;padding:30px;color:#718096;">Loading...</td></tr></tbody>
                            </table></div>
                        </div>
                    </div>

                    <!-- ========== P&L SUB-TAB ========== -->
                    <div id="rep-content-pl" style="display:none;">
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:22px;">
                            <div style="background:linear-gradient(135deg,#2FAE6015,#25A85815);padding:18px;border-radius:8px;border-left:4px solid #2FAE60;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Net Revenue</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-pl-revenue">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#ef444415,#dc262615);padding:18px;border-radius:8px;border-left:4px solid #ef4444;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">COGS (Est.)</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-pl-cogs">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#4facfe15,#00f2fe15);padding:18px;border-radius:8px;border-left:4px solid #4facfe;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Gross Profit</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-pl-profit">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#8b5cf615,#7c3aed15);padding:18px;border-radius:8px;border-left:4px solid #8b5cf6;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Gross Margin</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-pl-margin">0%</h3></div>
                        </div>
                        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
                            <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                                <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 14px;">Revenue Breakdown</h3>
                                <table style="width:100%;font-size:13px;border-collapse:collapse;">
                                    <tr style="border-bottom:1px solid #f0f0f0;"><td style="padding:9px 0;color:#718096;">Gross Revenue</td><td style="padding:9px 0;text-align:right;" id="rep-pl-gross-rev">&#8377;0</td></tr>
                                    <tr style="border-bottom:1px solid #f0f0f0;"><td style="padding:9px 0;color:#718096;">GST Collected</td><td style="padding:9px 0;text-align:right;" id="rep-pl-gst">&#8377;0</td></tr>
                                    <tr style="border-bottom:1px solid #f0f0f0;"><td style="padding:9px 0;color:#718096;">Discounts Given</td><td style="padding:9px 0;text-align:right;color:#ef4444;" id="rep-pl-disc">&#8377;0</td></tr>
                                    <tr><td style="padding:9px 0;font-weight:600;">Net Revenue</td><td style="padding:9px 0;text-align:right;font-weight:600;color:#2FAE60;" id="rep-pl-net">&#8377;0</td></tr>
                                </table>
                            </div>
                            <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                                <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 14px;">Profitability</h3>
                                <table style="width:100%;font-size:13px;border-collapse:collapse;">
                                    <tr style="border-bottom:1px solid #f0f0f0;"><td style="padding:9px 0;color:#718096;">Bills Count</td><td style="padding:9px 0;text-align:right;" id="rep-pl-bills">0</td></tr>
                                    <tr style="border-bottom:1px solid #f0f0f0;"><td style="padding:9px 0;color:#718096;">Purchase Spend (GRN)</td><td style="padding:9px 0;text-align:right;" id="rep-pl-pur">&#8377;0</td></tr>
                                    <tr style="border-bottom:1px solid #f0f0f0;"><td style="padding:9px 0;color:#718096;">COGS (Est.)</td><td style="padding:9px 0;text-align:right;" id="rep-pl-cogs2">&#8377;0</td></tr>
                                    <tr><td style="padding:9px 0;font-weight:600;">Gross Profit</td><td style="padding:9px 0;text-align:right;font-weight:600;color:#2FAE60;" id="rep-pl-gp">&#8377;0</td></tr>
                                </table>
                            </div>
                        </div>
                    </div>

                    <!-- ========== INVENTORY SUB-TAB ========== -->
                    <div id="rep-content-inventory" style="display:none;">
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-bottom:22px;">
                            <div style="background:linear-gradient(135deg,#2FAE6015,#25A85815);padding:18px;border-radius:8px;border-left:4px solid #2FAE60;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Total Items</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-inv-items">0</h3></div>
                            <div style="background:linear-gradient(135deg,#4facfe15,#00f2fe15);padding:18px;border-radius:8px;border-left:4px solid #4facfe;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Stock Value</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-inv-value">&#8377;0</h3></div>
                            <div style="background:linear-gradient(135deg,#f59e0b15,#d9770615);padding:18px;border-radius:8px;border-left:4px solid #f59e0b;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Low Stock</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-inv-low">0</h3></div>
                            <div style="background:linear-gradient(135deg,#ef444415,#dc262615);padding:18px;border-radius:8px;border-left:4px solid #ef4444;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Out of Stock</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-inv-out">0</h3></div>
                            <div style="background:linear-gradient(135deg,#8b5cf615,#7c3aed15);padding:18px;border-radius:8px;border-left:4px solid #8b5cf6;"><p style="color:#718096;font-size:11px;margin:0 0 6px;text-transform:uppercase;font-weight:600;">Expiring &#8804;90d</p><h3 style="color:#1a202c;font-size:24px;margin:0;" id="rep-inv-exp">0</h3></div>
                        </div>
                        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px;">
                            <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                                <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">&#9888; Low Stock Items</h3>
                                <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:12px;">
                                    <thead style="background:#fff8e1;border-bottom:2px solid #fcd34d;"><tr>
                                        <th style="padding:8px;text-align:left;font-weight:600;">Item</th>
                                        <th style="padding:8px;text-align:right;font-weight:600;">Stock</th>
                                        <th style="padding:8px;text-align:right;font-weight:600;">Reorder Pt</th>
                                    </tr></thead>
                                    <tbody id="repLowStockBody"><tr><td colspan="3" style="text-align:center;padding:20px;color:#718096;">Loading...</td></tr></tbody>
                                </table></div>
                            </div>
                            <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                                <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">&#9200; Expiring Soon (&#8804;90 days)</h3>
                                <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:12px;">
                                    <thead style="background:#fff5f5;border-bottom:2px solid #fc8181;"><tr>
                                        <th style="padding:8px;text-align:left;font-weight:600;">Item</th>
                                        <th style="padding:8px;text-align:right;font-weight:600;">Stock</th>
                                        <th style="padding:8px;text-align:center;font-weight:600;">Expiry</th>
                                    </tr></thead>
                                    <tbody id="repExpiryBody"><tr><td colspan="3" style="text-align:center;padding:20px;color:#718096;">Loading...</td></tr></tbody>
                                </table></div>
                            </div>
                        </div>
                        <div style="background:white;border-radius:8px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.1);">
                            <h3 style="color:#1a202c;font-size:15px;font-weight:700;margin:0 0 12px;">Top Items by Stock Value</h3>
                            <div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;">
                                <thead style="background:#f7fafc;border-bottom:2px solid #e2e8f0;"><tr>
                                    <th style="padding:10px 12px;text-align:left;font-weight:600;">Item Name</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Stock</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Unit Cost</th>
                                    <th style="padding:10px 12px;text-align:right;font-weight:600;">Value</th>
                                </tr></thead>
                                <tbody id="repInvValBody"><tr><td colspan="4" style="text-align:center;padding:30px;color:#718096;">Loading...</td></tr></tbody>
                            </table></div>
                        </div>
                    </div>
                </div>

                """

# Regex: from <!-- REPORTS TAB --> up to (but NOT including) <!-- OPTIMIZATION TAB
html_pattern = r'(?s)<!-- REPORTS TAB -->.*?(?=<!-- OPTIMIZATION TAB)'
if not re.search(html_pattern, content):
    print("ERROR: Could not find <!-- REPORTS TAB --> ... <!-- OPTIMIZATION TAB --> pattern")
    sys.exit(1)

content = re.sub(html_pattern, lambda m: NEW_HTML, content)
print("✓ HTML replaced")

# ============================================================
# 2.  NEW JS FUNCTIONS
#     Replace from the reports-tab JS comment through
#     the end of calculateReportStats(), just before
#     the Settings Tab comment
# ============================================================
NEW_JS = """\
        // ==================== REPORTS TAB (Phase 7) ====================
        var _repActiveSub = 'sales';

        function switchReportTab(name) {
            _repActiveSub = name;
            ['sales','purchase','gst','pl','inventory'].forEach(function(t) {
                var btn  = document.getElementById('repTab-' + t);
                var pane = document.getElementById('rep-content-' + t);
                var active = (t === name);
                if (btn)  { btn.style.color = active ? '#2FAE60' : '#718096'; btn.style.borderBottomColor = active ? '#2FAE60' : 'transparent'; }
                if (pane) { pane.style.display = active ? 'block' : 'none'; }
            });
            _loadRepSubTab(name);
        }

        function loadReportsTab() {
            var now = new Date();
            var firstDay = new Date(now.getFullYear(), now.getMonth(), 1).toISOString().split('T')[0];
            var today    = now.toISOString().split('T')[0];
            var df = document.getElementById('repDateFrom');
            var dt = document.getElementById('repDateTo');
            if (df && !df.value) df.value = firstDay;
            if (dt && !dt.value) dt.value = today;
            _loadRepSubTab(_repActiveSub || 'sales');
        }

        function _repDateParams() {
            var df = document.getElementById('repDateFrom');
            var dt = document.getElementById('repDateTo');
            return 'date_from=' + (df ? df.value : '') + '&date_to=' + (dt ? dt.value : '');
        }

        function _repFmt(v) {
            return '\\u20b9' + (v || 0).toLocaleString('en-IN', {minimumFractionDigits: 0, maximumFractionDigits: 0});
        }

        function _loadRepSubTab(name) {
            if (name === 'sales')     { _repLoadSales(); _repLoadTopItems(); }
            if (name === 'purchase')  _repLoadPurchase();
            if (name === 'gst')       _repLoadGST();
            if (name === 'pl')        _repLoadPL();
            if (name === 'inventory') _repLoadInventory();
        }

        async function _repLoadSales() {
            try {
                var r = await fetch(BASE_URL + '/api/reports/sales-summary?' + _repDateParams(), {credentials:'include'});
                var d = await r.json();
                if (!d.success) return;
                document.getElementById('rep-revenue').textContent   = _repFmt(d.kpi.revenue);
                document.getElementById('rep-bills').textContent     = (d.kpi.bill_count || 0).toLocaleString();
                document.getElementById('rep-avgbill').textContent   = _repFmt(d.kpi.avg_bill);
                document.getElementById('rep-gst-total').textContent = _repFmt(d.kpi.gst_collected);
                var dailyHtml = (d.daily || []).length
                    ? d.daily.map(function(row) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:9px 12px">' + row.day + '</td><td style="padding:9px 12px;text-align:right">' + row.bills + '</td><td style="padding:9px 12px;text-align:right">' + _repFmt(row.revenue) + '</td><td style="padding:9px 12px;text-align:right">' + _repFmt(row.gst) + '</td></tr>'; }).join('')
                    : '<tr><td colspan="4" style="text-align:center;padding:30px;color:#718096">No data for this period</td></tr>';
                document.getElementById('repDailyBody').innerHTML = dailyHtml;
                var pmHtml = (d.payment_modes || []).length
                    ? d.payment_modes.map(function(row) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:9px 12px">' + row.mode + '</td><td style="padding:9px 12px;text-align:right">' + row.count + '</td><td style="padding:9px 12px;text-align:right">' + _repFmt(row.amount) + '</td></tr>'; }).join('')
                    : '<tr><td colspan="3" style="text-align:center;padding:30px;color:#718096">No data</td></tr>';
                document.getElementById('repPaymentBody').innerHTML = pmHtml;
            } catch(e) { console.error('Reports sales error:', e); }
        }

        async function _repLoadTopItems() {
            try {
                var r = await fetch(BASE_URL + '/api/reports/top-items?' + _repDateParams() + '&limit=20', {credentials:'include'});
                var d = await r.json();
                if (!d.success) return;
                var html = (d.items || []).length
                    ? d.items.map(function(it, i) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:9px 12px;color:#718096">' + (i+1) + '</td><td style="padding:9px 12px">' + (it.item_name || '\\u2014') + '</td><td style="padding:9px 12px;text-align:right">' + it.qty_sold + '</td><td style="padding:9px 12px;text-align:right">' + _repFmt(it.revenue) + '</td><td style="padding:9px 12px;text-align:right">' + _repFmt(it.gst_amount) + '</td><td style="padding:9px 12px;text-align:right">' + it.pct + '%</td></tr>'; }).join('')
                    : '<tr><td colspan="6" style="text-align:center;padding:30px;color:#718096">No sales in this period</td></tr>';
                document.getElementById('repTopItemsBody').innerHTML = html;
            } catch(e) { console.error('Top items error:', e); }
        }

        async function _repLoadPurchase() {
            try {
                var r = await fetch(BASE_URL + '/api/reports/purchase-summary?' + _repDateParams(), {credentials:'include'});
                var d = await r.json();
                if (!d.success) return;
                document.getElementById('rep-po-count').textContent   = d.po_kpi.po_count || 0;
                document.getElementById('rep-po-total').textContent   = _repFmt(d.po_kpi.po_total);
                document.getElementById('rep-po-pending').textContent = d.po_kpi.pending_count || 0;
                document.getElementById('rep-grn-total').textContent  = _repFmt(d.grn_kpi.grn_total);
                var stMap = {approved:'#d1fae5|#065f46', pending:'#fef3c7|#92400e', rejected:'#fee2e2|#991b1b'};
                var poHtml = (d.po_list || []).length
                    ? d.po_list.map(function(p) {
                        var clr = (stMap[p.status] || '#e2e8f0|#374151').split('|');
                        return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:8px">' + (p.po_number||'\\u2014') + '</td><td style="padding:8px">' + (p.supplier_name||'\\u2014') + '</td><td style="padding:8px;text-align:right">' + _repFmt(p.total_amount) + '</td><td style="padding:8px;text-align:center"><span style="background:' + clr[0] + ';color:' + clr[1] + ';padding:2px 8px;border-radius:99px;font-size:11px;font-weight:600">' + p.status + '</span></td></tr>';
                    }).join('')
                    : '<tr><td colspan="4" style="text-align:center;padding:20px;color:#718096">No POs in this period</td></tr>';
                document.getElementById('repPOListBody').innerHTML = poHtml;
                var supHtml = (d.top_suppliers || []).length
                    ? d.top_suppliers.map(function(s) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:8px">' + (s.supplier_name||'\\u2014') + '</td><td style="padding:8px;text-align:right">' + s.grn_count + '</td><td style="padding:8px;text-align:right">' + _repFmt(s.spend) + '</td></tr>'; }).join('')
                    : '<tr><td colspan="3" style="text-align:center;padding:20px;color:#718096">No GRNs in this period</td></tr>';
                document.getElementById('repSuppliersBody').innerHTML = supHtml;
            } catch(e) { console.error('Purchase report error:', e); }
        }

        async function _repLoadGST() {
            try {
                var r = await fetch(BASE_URL + '/api/reports/gst-report?' + _repDateParams(), {credentials:'include'});
                var d = await r.json();
                if (!d.success) return;
                document.getElementById('rep-taxable-total').textContent = _repFmt(d.totals.taxable_amount);
                document.getElementById('rep-gst-collected').textContent = _repFmt(d.totals.gst_amount);
                document.getElementById('rep-gross-total').textContent   = _repFmt(d.totals.gross_amount);
                var html = (d.slabs || []).length
                    ? d.slabs.map(function(s) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:10px 12px"><span style="background:#ede9fe;color:#5b21b6;padding:3px 10px;border-radius:99px;font-weight:600;font-size:12px">' + (s.gst_slab !== null ? s.gst_slab : 0) + '%</span></td><td style="padding:10px 12px;text-align:right">' + _repFmt(s.taxable_amount) + '</td><td style="padding:10px 12px;text-align:right">' + _repFmt(s.gst_amount) + '</td><td style="padding:10px 12px;text-align:right">' + _repFmt(s.gross_amount) + '</td><td style="padding:10px 12px;text-align:right">' + s.bill_count + '</td></tr>'; }).join('')
                    : '<tr><td colspan="5" style="text-align:center;padding:30px;color:#718096">No GST data for this period</td></tr>';
                document.getElementById('repGSTBody').innerHTML = html;
            } catch(e) { console.error('GST report error:', e); }
        }

        async function _repLoadPL() {
            try {
                var r = await fetch(BASE_URL + '/api/reports/pl-summary?' + _repDateParams(), {credentials:'include'});
                var d = await r.json();
                if (!d.success) return;
                document.getElementById('rep-pl-revenue').textContent  = _repFmt(d.net_revenue);
                document.getElementById('rep-pl-cogs').textContent     = _repFmt(d.cogs);
                document.getElementById('rep-pl-profit').textContent   = _repFmt(d.gross_profit);
                document.getElementById('rep-pl-margin').textContent   = (d.gross_margin_pct || 0) + '%';
                document.getElementById('rep-pl-gross-rev').textContent = _repFmt(d.revenue);
                document.getElementById('rep-pl-gst').textContent      = _repFmt(d.gst_out);
                document.getElementById('rep-pl-disc').textContent     = _repFmt(d.discounts);
                document.getElementById('rep-pl-net').textContent      = _repFmt(d.net_revenue);
                document.getElementById('rep-pl-bills').textContent    = (d.bill_count || 0).toLocaleString();
                document.getElementById('rep-pl-pur').textContent      = _repFmt(d.purchase_spend);
                document.getElementById('rep-pl-cogs2').textContent    = _repFmt(d.cogs);
                document.getElementById('rep-pl-gp').textContent       = _repFmt(d.gross_profit);
            } catch(e) { console.error('P&L report error:', e); }
        }

        async function _repLoadInventory() {
            try {
                var r = await fetch(BASE_URL + '/api/reports/inventory-valuation', {credentials:'include'});
                var d = await r.json();
                if (!d.success) return;
                document.getElementById('rep-inv-items').textContent = d.kpi.total_items || 0;
                document.getElementById('rep-inv-value').textContent = _repFmt(d.kpi.total_value);
                document.getElementById('rep-inv-low').textContent   = d.kpi.low_stock_count || 0;
                document.getElementById('rep-inv-out').textContent   = d.kpi.out_of_stock_count || 0;
                document.getElementById('rep-inv-exp').textContent   = d.kpi.expiring_soon_count || 0;
                var lowHtml = (d.low_stock || []).length
                    ? d.low_stock.map(function(it) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:8px">' + it.item_name + '</td><td style="padding:8px;text-align:right;color:#ef4444;font-weight:600">' + it.current_stock + '</td><td style="padding:8px;text-align:right">' + it.reorder_point + '</td></tr>'; }).join('')
                    : '<tr><td colspan="3" style="text-align:center;padding:20px;color:#718096">No low stock items \\uD83C\\uDF89</td></tr>';
                document.getElementById('repLowStockBody').innerHTML = lowHtml;
                var expHtml = (d.expiring_soon || []).length
                    ? d.expiring_soon.map(function(it) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:8px">' + it.item_name + '</td><td style="padding:8px;text-align:right">' + it.current_stock + '</td><td style="padding:8px;text-align:center;color:#ef4444;font-weight:600">' + it.expiry_date + '</td></tr>'; }).join('')
                    : '<tr><td colspan="3" style="text-align:center;padding:20px;color:#718096">No items expiring soon \\uD83C\\uDF89</td></tr>';
                document.getElementById('repExpiryBody').innerHTML = expHtml;
                var valHtml = (d.items || []).slice(0, 20).map(function(it) { return '<tr style="border-bottom:1px solid #f0f0f0"><td style="padding:10px 12px">' + it.item_name + '</td><td style="padding:10px 12px;text-align:right">' + it.current_stock + '</td><td style="padding:10px 12px;text-align:right">' + _repFmt(it.unit_cost) + '</td><td style="padding:10px 12px;text-align:right;font-weight:600">' + _repFmt(it.value) + '</td></tr>'; }).join('')
                    || '<tr><td colspan="4" style="text-align:center;padding:30px;color:#718096">No inventory data</td></tr>';
                document.getElementById('repInvValBody').innerHTML = valHtml;
            } catch(e) { console.error('Inventory report error:', e); }
        }

        function downloadRepCSV(type) {
            var p = _repDateParams();
            if (type === 'sales') { window.location.href = BASE_URL + '/api/reports/download/sales-csv?' + p; }
            else if (type === 'items') { window.location.href = BASE_URL + '/api/reports/download/items-csv?' + p; }
        }

        // Backward-compat alias
        function loadReports() { loadReportsTab(); }

        """

js_pattern = r'(?s)// ==================== REPORTS TAB ====================.*?(?=// ==================== SETTINGS TAB ====================)'
if not re.search(js_pattern, content):
    print("ERROR: Could not find REPORTS TAB JS comment block")
    sys.exit(1)

content = re.sub(js_pattern, lambda m: NEW_JS, content)
print("✓ JS replaced")

# ============================================================
# 3.  UPDATE switchTab TRIGGER
# ============================================================
OLD_TRIGGER = "if (tabName === 'reports') loadReports();"
NEW_TRIGGER = "if (tabName === 'reports') loadReportsTab();"

if OLD_TRIGGER in content:
    content = content.replace(OLD_TRIGGER, NEW_TRIGGER)
    print("✓ switchTab trigger updated")
else:
    print("WARN: switchTab trigger not found (may already be updated)")

# ============================================================
# 4.  WRITE BACK
# ============================================================
with open(FILEPATH, 'w', encoding='utf-8') as f:
    f.write(content)

print("\nAll done! shop-dashboard.html updated for Phase 7.")
