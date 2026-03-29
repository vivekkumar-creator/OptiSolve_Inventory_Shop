txt = open('shop-dashboard.html', encoding='utf-8').read()
app = open('app.py', encoding='utf-8').read()
db  = open('database.py', encoding='utf-8').read()

checks = [
    # DB
    ('DB: gst_ledger table',        'CREATE TABLE IF NOT EXISTS gst_ledger'    in db),
    ('DB: hsn_mapping table',       'CREATE TABLE IF NOT EXISTS hsn_mapping'   in db),
    # API routes
    ('API: gst-slabs',              '/api/compliance/gst-slabs'                in app),
    ('API: hsn-mapping GET',        '/api/compliance/hsn-mapping'              in app),
    ('API: gst-ledger',             '/api/compliance/gst-ledger'               in app),
    ('API: gstr1',                  '/api/compliance/gstr1'                    in app),
    ('API: gstr2',                  '/api/compliance/gstr2'                    in app),
    ('API: download/gstr1-csv',     '/api/compliance/download/gstr1-csv'       in app),
    ('API: download/gstr2-csv',     '/api/compliance/download/gstr2-csv'       in app),
    ('API: hsn-mapping DELETE',     'hsn_id>, methods=[.DELETE',               False),  # checked differently
    # Sidebar nav
    ('HTML: sidebar compliance btn','switchTab(\'compliance\')'                in txt),
    # Tab div
    ('HTML: compliance-tab div',    'id="compliance-tab"'                      in txt),
    ('HTML: 4 sub-tab btns',        'cmpTab-hsn'                               in txt),
    ('HTML: cmpOutputBody',         'cmpOutputBody'                            in txt),
    ('HTML: cmpInputBody',          'cmpInputBody'                             in txt),
    ('HTML: cmpGstr1SlabBody',      'cmpGstr1SlabBody'                         in txt),
    ('HTML: cmpGstr1InvBody',       'cmpGstr1InvBody'                          in txt),
    ('HTML: cmpGstr2Body',          'cmpGstr2Body'                             in txt),
    ('HTML: cmpMappedBody',         'cmpMappedBody'                            in txt),
    ('HTML: cmpUnmappedBody',       'cmpUnmappedBody'                          in txt),
    # JS
    ('JS: loadComplianceTab',       'function loadComplianceTab()'             in txt),
    ('JS: switchComplianceTab',     'function switchComplianceTab(name)'       in txt),
    ('JS: _cmpLoadLedger',          '_cmpLoadLedger'                           in txt),
    ('JS: _cmpLoadGstr1',           '_cmpLoadGstr1'                            in txt),
    ('JS: _cmpLoadGstr2',           '_cmpLoadGstr2'                            in txt),
    ('JS: _cmpLoadHsn',             '_cmpLoadHsn'                              in txt),
    ('JS: saveHsnMapping',          'function saveHsnMapping()'                in txt),
    ('JS: deleteHsnMapping',        'function deleteHsnMapping(hsnId)'         in txt),
    ('JS: downloadComplianceCSV',   'function downloadComplianceCSV(type)'    in txt),
    ('JS: switchTab trigger',       "loadComplianceTab();"                     in txt),
    ('JS: titles compliance entry', "'compliance'"                             in txt),
]

# Fix the DELETE check
checks[9] = ('API: hsn-mapping DELETE', "methods=['DELETE']" in app or 'methods=[\'DELETE\']' in app)

all_ok = True
for label, result in checks:
    status = 'OK  ' if result else 'FAIL'
    if not result: all_ok = False
    print(f'  [{status}]  {label}')

print()
print('All Phase 8 checks passed!' if all_ok else 'SOME CHECKS FAILED.')
