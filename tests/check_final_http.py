"""Tests HTTP non destructifs sur le serveur local. Aucun secret affiché."""
import getpass
import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
FAKE = "00000000-0000-0000-0000-000000000000"

def call(path, token=None, method="GET", data=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, headers=headers, method=method,
        data=json.dumps(data).encode() if data is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)

def check(path, expected, token=None, method="GET", data=None):
    status, result = call(path, token, method, data)
    if status != expected:
        raise RuntimeError(f"{method} {path}: HTTP {status}, attendu {expected}")
    print(f"[OK] {method} {path}: HTTP {status}")
    return result

def main():
    for path in ("/api/vms", "/api/resources", "/api/storage", "/api/network", "/api/audit"):
        check(path, 401)
    check("/api/vms", 401, "invalid-token")
    for role in ("admin", "operator", "viewer"):
        print("\nCompte", role)
        login = check("/api/auth/login", 200, method="POST", data={"username": role, "password": getpass.getpass("Mot de passe : ")})
        token = login["access_token"]
        assert check("/api/auth/me", 200, token)["role"] == role
        vms = check("/api/vms", 200, token)
        for path in ("/api/host", "/api/resources", "/api/storage", "/api/network"):
            check(path, 200, token)
        for vm in vms:
            assert vm["name"].startswith("mc-")
            check(f"/api/vms/{vm['uuid']}/snapshots", 200, token)
        for action in ("start", "stop", "reboot"):
            check(f"/api/vms/{FAKE}/{action}", 403 if role == "viewer" else 404, token, "POST")
        check(f"/api/vms/{FAKE}/snapshots", 403 if role == "viewer" else 404, token, "POST", {"name": "test-final"})
        check(f"/api/vms/{FAKE}/snapshots/test-final/restore?confirm=test-final", 404 if role == "admin" else 403, token, "POST")
        check(f"/api/vms/{FAKE}/snapshots/test-final?confirm=test-final", 404 if role == "admin" else 403, token, "DELETE")
        check(f"/api/vms/{FAKE}", 404 if role == "admin" else 403, token, "DELETE")
        if vms:
            # Le nom existe déjà : aucune création réelle.
            check("/api/vms", 403 if role == "viewer" else 409, token, "POST", {"name": vms[0]["name"], "cpu": 1, "ram_mb": 1024, "disk_gb": 5})
        audit = check("/api/audit?limit=2", 200 if role == "admin" else 403, token)
        if role == "admin":
            assert len(audit["items"]) <= 2
            filtered = check("/api/audit?actor=viewer&status_code=403&limit=10", 200, token)
            assert all(x["actor"] == "viewer" and x["status_code"] == 403 for x in filtered["items"])
            check("/api/audit?limit=201", 422, token)
    print("\nTous les tests HTTP non destructifs sont réussis.")

if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, AssertionError, OSError, KeyError) as exc:
        print("ECHEC :", exc, file=sys.stderr)
        sys.exit(1)
