txt = open('shop-dashboard.html', encoding='utf-8').read()
app = open('app.py', encoding='utf-8').read()

checks = [
    ('HTML: reports-tab div',      'tab-content" id="reports-tab"' in txt or 'id="reports-tab" class="tab-content"' in txt or 'id="reports-tab"' in txt),
    ('HTML: 5th sub-tab (inv)',    'repTab-inventory' in txt),
    ('HTML: daily sales body',     'repDailyBody' in txt),
    ('HTML: payment mode body',    'repPaymentBody' in txt),
    ('HTML: top items body',       'repTopItemsBody' in txt),
    ('HTML: purchase KPI',         'rep-po-count' in txt),
    ('HTML: PO list body',         'repPOListBody' in txt),
    ('HTML: GST body',             'repGSTBody' in txt),
    ('HTML: PL revenue',           'rep-pl-revenue' in txt),
    ('HTML: inv val body',         'repInvValBody' in txt),
    ('HTML: low stock body',       'repLowStockBody' in txt),
    ('HTML: expiry body',          'repExpiryBody' in txt),
    ('JS: loadReportsTab fn',      'function loadReportsTab()' in txt),
    ('JS: switchReportTab fn',     'function switchReportTab(name)' in txt),
    ('JS: _repLoadSales',          '_repLoadSales' in txt),
    ('JS: _repLoadPurchase',       '_repLoadPurchase' in txt),
    ('JS: _repLoadGST',            '_repLoadGST' in txt),
    ('JS: _repLoadPL',             '_repLoadPL' in txt),
    ('JS: _repLoadInventory',      '_repLoadInventory' in txt),
    ('JS: downloadRepCSV',         'downloadRepCSV' in txt),
    ('JS: switchTab trigger',      "loadReportsTab();" in txt),
    ('JS: old fn removed',         'calculateReportStats' not in txt),
    ('API: sales-summary',         '/api/reports/sales-summary' in app),
    ('API: top-items',             '/api/reports/top-items' in app),
    ('API: purchase-summary',      '/api/reports/purchase-summary' in app),
    ('API: gst-report',            '/api/reports/gst-report' in app),
    ('API: pl-summary',            '/api/reports/pl-summary' in app),
    ('API: inventory-valuation',   '/api/reports/inventory-valuation' in app),
    ('API: download/sales-csv',    '/api/reports/download/sales-csv' in app),
    ('API: download/items-csv',    '/api/reports/download/items-csv' in app),
]

all_ok = True
for label, result in checks:
    status = 'OK  ' if result else 'FAIL'
    if not result:
        all_ok = False
    print(f'  [{status}]  {label}')

print()
print('All checks passed!' if all_ok else 'Some checks FAILED — see above.')
