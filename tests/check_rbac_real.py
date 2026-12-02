import sys
import json
import time
import getpass
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"
role = sys.argv[1]
token = ""

def call(path, method="GET", data=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        BASE + path, data=body,
        headers=headers, method=method
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)

password = getpass.getpass(f"Mot de passe {role} : ")

status, result = call("/api/auth/login", "POST", {
    "username": role,
    "password": password
})

assert status == 200, ("Connexion", status)
assert result["role"] == role
token = result["access_token"]

status, machines = call("/api/vms")
assert status == 200

vm = next(v for v in machines if v["name"] == "mc-vm-05")
path = "/api/vms/" + vm["uuid"]

print("VM de test :", vm["name"])
print("Etat initial :", vm["status"])

status, result = call("/api/vms", "POST", {
    "name": "mc-vm-05",
    "cpu": 1,
    "ram_mb": 1024,
    "disk_gb": 5
})

assert status == (403 if role == "viewer" else 409)
print("[OK] Test creation : HTTP", status)

fake = "/api/vms/00000000-0000-0000-0000-000000000000"

status, _ = call(fake + "/snapshots", "POST", {
    "name": "test-rbac"
})
assert status == (403 if role == "viewer" else 404)
print("[OK] Creation snapshot : HTTP", status)

status, _ = call(
    fake + "/snapshots/test-rbac?confirm=test-rbac",
    "DELETE"
)
assert status == (404 if role == "admin" else 403)
print("[OK] Suppression snapshot : HTTP", status)

if role == "viewer":
    status, _ = call(path + "/stop", "POST")
    assert status == 403
    print("[OK] Arret de la vraie VM interdit")

if role == "operator":
    assert vm["status"] == "running", "VM non demarree"

    status, _ = call(path + "/stop", "POST")
    assert status == 202
    print("[OK] Demande d'arret acceptee")

    for _ in range(30):
        time.sleep(2)
        status, vm = call(path)
        assert status == 200
        if vm["status"] == "stopped":
            break
    else:
        raise SystemExit("Arret non confirme")

    print("[OK] VM reellement arretee")

    status, result = call(path + "/start", "POST")
    assert status == 200, result

    status, vm = call(path)
    assert status == 200
    assert vm["status"] == "running"
    print("[OK] VM reellement redemarree")

print("Tous les tests complementaires sont reussis.")
