import requests
for p in [5000, 5001, 5002]:
    try:
        r = requests.get(f"http://localhost:{p}/api/health", timeout=2)
        print(f"Port {p}: {r.status_code} {r.json().get('status','?')}")
    except Exception as e:
        print(f"Port {p}: {e}")
