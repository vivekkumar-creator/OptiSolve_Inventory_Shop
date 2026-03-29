import requests
import json

BASE_URL = 'http://localhost:5000'

# Test admin login
print("🔑 Testing Admin Login...")
login_data = {
    'email': 'admin@optisol.test',
    'password': 'admin@123'
}

response = requests.post(
    f'{BASE_URL}/api/auth/login',
    json=login_data,
    headers={'Content-Type': 'application/json'}
)

print(f"Status: {response.status_code}")
print(f"Response: {json.dumps(response.json(), indent=2)}")

if response.status_code == 200:
    data = response.json()
    if data['success']:
        user = data['user']
        print(f"\n✅ LOGIN SUCCESSFUL!")
        print(f"   User ID: {user['user_id']}")
        print(f"   Email: {user['email']}")
        print(f"   Role: {user['role']}")
        print(f"   Name: {user['full_name']}")
        
        if user['role'] == 'Admin':
            print(f"\n✓ Redirect to: /system-analytics")
        else:
            print(f"\n✗ Unexpected role: {user['role']}")
    else:
        print(f"\n❌ Login failed: {data.get('error', 'Unknown error')}")
else:
    print(f"\n❌ Login failed with status {response.status_code}")
