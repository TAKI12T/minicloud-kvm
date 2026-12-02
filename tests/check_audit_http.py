import sys
import json
import getpass
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"
role = sys.argv[1]
token = ""

def call(path, data=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    body = json.dumps(data).encode() if data is not None else None

    req = urllib.request.Request(
        BASE + path,
        headers=headers,
        data=body
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)


status, _ = call("/api/audit")
assert status == 401
print("[OK] Acces anonyme refuse")

password = getpass.getpass(f"Mot de passe {role} : ")

status, result = call("/api/auth/login", {
    "username": role,
    "password": password
})

assert status == 200, ("Connexion", status)
assert result["role"] == role

token = result["access_token"]

status, result = call("/api/audit?limit=5")

if role != "admin":
    assert status == 403
    print("[OK] Consultation des audits interdite")
    sys.exit(0)

assert status == 200
assert len(result["items"]) == 5

print("[OK] Consultation des audits autorisee")

first_ids = {row["id"] for row in result["items"]}
cursor = result["next_before_id"]

assert cursor is not None

status, result = call(
    f"/api/audit?limit=5&before_id={cursor}"
)

assert status == 200
assert len(result["items"]) == 5
assert not first_ids.intersection(
    row["id"] for row in result["items"]
)

print("[OK] Pagination fonctionnelle")

status, result = call("/api/audit?actor=operator")

assert status == 200
assert result["items"]
assert all(
    row["actor"] == "operator"
    for row in result["items"]
)

print("[OK] Filtrage par utilisateur")

status, result = call("/api/audit?status_code=403")

assert status == 200
assert result["items"]
assert all(
    row["status_code"] == 403
    for row in result["items"]
)

print("[OK] Filtrage par code HTTP")

status, _ = call("/api/audit?limit=500")

assert status == 422
print("[OK] Limite excessive refusee")

print("Tous les tests audit sont reussis.")
