import sys
import json
import getpass
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"
VM = "/api/vms/00000000-0000-0000-0000-000000000000"

def call(path, method="GET", token="", data=None):
    headers = {"Authorization": f"Bearer {token}"}
    headers["Content-Type"] = "application/json"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body,
                                 headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as exc:
        return exc.code, None

role = sys.argv[1]
password = getpass.getpass(f"Mot de passe {role} : ")
status, result = call("/api/auth/login", "POST", data={
    "username": role, "password": password
})
assert status == 200, f"Connexion refusee : HTTP {status}"
token = result["access_token"]
assert result["role"] == role

checks = [
    ("GET", "/api/vms", 200),
    ("GET", "/api/resources", 200),
    ("GET", "/api/storage", 200),
    ("GET", "/api/network", 200),
    ("POST", VM + "/start", 403 if role == "viewer" else 404),
    ("POST", VM + "/stop", 403 if role == "viewer" else 404),
    ("POST", VM + "/reboot", 403 if role == "viewer" else 404),
    ("DELETE", VM, 404 if role == "admin" else 403),
    ("POST", VM + "/snapshots/test/restore?confirm=test",
     404 if role == "admin" else 403)
]

for method, path, expected in checks:
    status, _ = call(path, method, token)
    assert status == expected, (method, path, status, expected)
    print(f"[OK] {method} {path} : HTTP {status}")

print(f"Tous les tests du compte {role} sont reussis.")
