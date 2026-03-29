import requests
import json

BASE_URL = 'http://localhost:5000'

# Test data
signup_data = {
    'name': 'Test Owner',
    'email': 'testowner@pharmacy.com',
    'phone': '9876543210',
    'password': 'password123',
    'shop_name': 'Test Medical Store'
}

print('Testing Signup...')
response = requests.post(f'{BASE_URL}/api/auth/signup', json=signup_data)
print(f'Status: {response.status_code}')
print(f'Response: {json.dumps(response.json(), indent=2)}')

if response.status_code == 201 and response.json()['success']:
    print('')
    print('✅ SIGNUP SUCCESSFUL!')
    user = response.json()['user']
    print(f'User ID: {user.get("user_id")}')
    print(f'Email: {user.get("email")}')
    print(f'Shop ID: {user.get("shop_id")}')
    print(f'Role: {user.get("role")}')
    print('')
    print('Testing Login...')
    login_data = {
        'email': signup_data['email'],
        'password': signup_data['password']
    }
    login_response = requests.post(f'{BASE_URL}/api/auth/login', json=login_data)
    print(f'Login Status: {login_response.status_code}')
    print(f'Login Response: {json.dumps(login_response.json(), indent=2)}')
    if login_response.status_code == 200 and login_response.json()['success']:
        print('')
        print('✅ LOGIN SUCCESSFUL!')
        print('Account is working perfectly!')
else:
    print('')
    print('❌ SIGNUP FAILED')
    print(f'Error: {response.json().get("message")}')
