import requests, json
s = requests.Session()
s.post("http://localhost:5000/api/auth/login", json={"email":"owner@test.shop","password":"owner@123"})
r = s.post("http://localhost:5000/api/phase4/bootstrap-inventory", json={"red_days":30,"orange_days":90,"yellow_days":365})
with open("bootstrap_resp.txt", "w") as f:
    f.write(json.dumps(r.json(), indent=2))
print("Done, status:", r.status_code)
