"""
Comprehensive test: checks shop-dashboard.html for:
1. JS syntax errors (using Node.js or basic heuristics)
2. onclick= handlers pointing to functions that don't exist in the inline script
3. Duplicate var/const/let declarations at top level
4. Unclosed strings/template literals in JS
5. All tab IDs referenced in switchTab that don't have matching <div id="...">
6. Key element IDs used in JS that are missing from HTML
"""
import re, sys

FILEPATH = r'C:\Users\Vivek\Documents\Workspace\OptiSolve_Inventory_Shop\shop-dashboard.html'

with open(FILEPATH, 'r', encoding='utf-8') as f:
    full = f.read()

issues = []
ok_list = []

# ── 1. Extract inline script content (between <script> and </script>, not src=)
script_blocks = re.findall(r'<script(?![^>]*\bsrc\b)[^>]*>(.*?)</script>', full, re.DOTALL)
inline_js = '\n'.join(script_blocks)

# ── 2. Check for unmatched \' sequences outside template literals (the bug we just fixed)
bad_escaped = re.findall(r"\\'+\s*\)", inline_js)
if bad_escaped:
    issues.append(f"ESCAPED QUOTE bug: found {len(bad_escaped)} instance(s) of \\' followed by )")
else:
    ok_list.append("No escaped-quote syntax bugs found")

# ── 3. Find all function definitions in inline JS
fn_defs = set(re.findall(r'function\s+(\w+)\s*\(', inline_js))
# Also pick up arrow functions assigned to vars
fn_defs |= set(re.findall(r'(?:var|let|const)\s+(\w+)\s*=\s*(?:async\s*)?\(', inline_js))
ok_list.append(f"Found {len(fn_defs)} function definitions in inline script")

# ── 4. Find all onclick/onchange/onsubmit= calls in HTML
handler_calls = re.findall(r'on(?:click|change|submit|input|keyup|focus)\s*=\s*["\']([^"\']+)["\']', full)
called_fns = set()
for h in handler_calls:
    # Extract function names from handler like "foo()" or "foo(); bar()"
    for fn in re.findall(r'(\w+)\s*\(', h):
        called_fns.add(fn)

# Built-in JS functions, browser APIs, DOM methods, and purchase.js external functions
builtins = {
    # JS built-ins
    'alert','confirm','parseInt','parseFloat','Number','String','Boolean',
    'console','fetch','window','document','encodeURIComponent','decodeURIComponent',
    'setTimeout','clearTimeout','setInterval','clearInterval','JSON','Object','Array',
    'Date','Math','Error','Promise','location','history','event','this','void',
    # DOM methods often captured by regex (el.closest(), el.open(), etc.)
    'closest','open','getAttribute','setAttribute','getElementById',
    'querySelector','querySelectorAll','addEventListener','removeEventListener',
    'dispatchEvent','stopPropagation','preventDefault',
    # purchase.js exported functions
    'loadPurchaseOrders','initializeOptimizationTab','loadPOsForGRN','submitPO','submitGRN',
    'addGRNItem','addPOItem','createGRN','createPO','loadSupplierItems','saveRate',
    'loadPhase4BatchLedger','loadPhase4ExpiryAlerts',
}

missing_fns = []
for fn in sorted(called_fns):
    if fn in builtins:
        continue
    if fn not in fn_defs:
        missing_fns.append(fn)

if missing_fns:
    issues.append(f"onclick/handler calls to UNDEFINED functions ({len(missing_fns)}): {missing_fns}")
else:
    ok_list.append(f"All {len(called_fns)} onclick/handler functions are defined")

# ── 5. Check for duplicate TOP-LEVEL const declarations (inside functions is fine)
# Strip function bodies before testing for true top-level duplicates
from collections import Counter
# Find const declarations NOT inside a function body by checking indentation == 0
top_level_consts = re.findall(r'^const\s+(\w+)', inline_js, re.MULTILINE)
dupes = [k for k,v in Counter(top_level_consts).items() if v > 1]
if dupes:
    issues.append(f"DUPLICATE top-level const (SyntaxError risk): {dupes}")
else:
    ok_list.append("No duplicate top-level const declarations")

top_level_lets = re.findall(r'^let\s+(\w+)', inline_js, re.MULTILINE)
let_dupes = [k for k,v in Counter(top_level_lets).items() if v > 1]
if let_dupes:
    issues.append(f"Possible duplicate top-level let declarations: {let_dupes}")
else:
    ok_list.append("No duplicate top-level let declarations")

# ── 6. Tab IDs vs switchTab tab names
tab_names_called = re.findall(r"switchTab\s*\(\s*['\"](\w+)['\"]", full)
# tab_divs captures the prefix before '-tab', e.g. 'compliance' from id="compliance-tab"
tab_divs = re.findall(r'id="(\w+)-tab"', full)
missing_tabs = [t for t in tab_names_called if t not in tab_divs]
if missing_tabs:
    missing_tabs = sorted(set(missing_tabs))
    issues.append(f"switchTab called for tabs with no matching div: {missing_tabs}")
else:
    ok_list.append(f"All {len(set(tab_names_called))} switchTab() tab names have matching divs")

# ── 7. Key element IDs used in JS — spot-check critical ones
critical_ids = [
    # compliance
    'cmpMonth','cmpYear','cmpOutputBody','cmpInputBody',
    'cmpGstr1SlabBody','cmpGstr1InvBody','cmpGstr2Body',
    'cmpMappedBody','cmpUnmappedBody','cmpHsnItem','cmpHsnCode','cmpHsnSlab',
    'cmp-output-gst','cmp-input-gst','cmp-net-gst',
    'cmp-inward-total','cmp-inward-gst',
    # reports
    'repDailyBody','repPaymentBody','repTopItemsBody','repPOListBody',
    'repSuppliersBody','repGSTBody','rep-pl-revenue','repInvValBody',
    'repLowStockBody','repExpiryBody',
    # general
    'pageTitle','pageSubtitle',
]
missing_ids = [id_ for id_ in critical_ids if f'id="{id_}"' not in full]
if missing_ids:
    issues.append(f"Critical element IDs missing from HTML: {missing_ids}")
else:
    ok_list.append(f"All {len(critical_ids)} critical element IDs present")

# ── 8. Check backtick template literal balance in inline JS
bt_count = inline_js.count('`')
if bt_count % 2 != 0:
    issues.append(f"Odd number of backticks ({bt_count}) in inline JS — possible unclosed template literal")
else:
    ok_list.append(f"Backtick count balanced ({bt_count})")

# ── RESULTS
print("=" * 60)
print("SHOP-DASHBOARD.HTML  STATIC ANALYSIS")
print("=" * 60)
print(f"\n  PASSED ({len(ok_list)}):")
for m in ok_list:
    print(f"    [OK]  {m}")

if issues:
    print(f"\n  ISSUES ({len(issues)}):")
    for i in issues:
        print(f"    [!!]  {i}")
    print("\nResult: ISSUES FOUND")
    sys.exit(1)
else:
    print("\nResult: ALL CLEAR")
    sys.exit(0)
