import requests
import json
import sys

BASE_URL = 'http://localhost:5000'

# Test 1: Login
print('=== TEST 1: Adding a Test Unit ===')
login_data = {
    'email': 'admin@optisolve.com',
    'password': 'admin123'
}
session = requests.Session()
response = session.post(f'{BASE_URL}/api/auth/login', json=login_data)
if response.status_code != 200:
    print(f'Login failed: {response.status_code}')
    print(response.text)
    sys.exit(1)
print('✓ Login successful')

# Test 2: Add a unit
unit_data = {
    'unit_code': 'TEST_TAB',
    'unit_name': 'Test Tablet',
    'short_name': 'T_T',
    'decimal_places': 2
}
response = session.post(f'{BASE_URL}/api/masters/units', json=unit_data)
data = response.json()
if data.get('success'):
    print(f'✓ Unit added successfully')
else:
    print(f'✗ Unit add failed: {data}')

# Test 3: Get all units
response = session.get(f'{BASE_URL}/api/masters/units')
data = response.json()
if data.get('success'):
    print(f'✓ Units retrieve successful. Count: {len(data.get("data", []))}')
    for unit in data.get('data', [])[:3]:
        print(f'  - {unit.get("unit_code")}: {unit.get("unit_name")}')
else:
    print(f'✗ Units retrieve failed: {data}')

print('\n=== TEST 2: Adding a Test Customer ===')
customer_data = {
    'customer_code': 'CUST001',
    'customer_name': 'Test Customer Pharmacy',
    'customer_type': 'retail',
    'phone': '9876543210',
    'email': 'cust@example.com',
    'city': 'Mumbai',
    'credit_limit': 50000,
    'credit_days': 30
}
response = session.post(f'{BASE_URL}/api/masters/customers', json=customer_data)
data = response.json()
if data.get('success'):
    print(f'✓ Customer added successfully')
else:
    print(f'✗ Customer add failed: {data}')

# Test 4: Get all customers
response = session.get(f'{BASE_URL}/api/masters/customers')
data = response.json()
if data.get('success'):
    print(f'✓ Customers retrieve successful. Count: {len(data.get("data", []))}')
else:
    print(f'✗ Customers retrieve failed: {data}')

print('\n=== All Tests Completed ===')
