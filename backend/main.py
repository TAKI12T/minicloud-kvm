import os
import json
import hmac
from pathlib import Path
from uuid import UUID
from contextlib import contextmanager

import libvirt
from fastapi import FastAPI, HTTPException, Depends, Request
from backend.audit import init_db, audit_request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# Configuration
BASE_DIR = Path(__file__).resolve().parent.parent
REGISTRY = BASE_DIR / "configs" / "managed-vms.json"

from fastapi import APIRouter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.exception_handlers import request_validation_exception_handler

from backend.auth import init_users_db, get_secret
from backend.api_auth import router as auth_router
from backend.api_auth import require_admin

init_users_db()
get_secret()

app = FastAPI(
    title="MiniCloud KVM",
    description="Plateforme de gestion de machines virtuelles",
    version="1.6.0"
)


from backend.rbac import require_reader, require_operator

reader_router = APIRouter(
    dependencies=[Depends(require_reader)]
)

operator_router = APIRouter(
    dependencies=[Depends(require_operator)]
)

protected = APIRouter(
    dependencies=[Depends(require_admin)]
)


@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    if request.url.path == "/api/auth/login":
        return JSONResponse(
            status_code=422,
            content={"detail": "Donnees de connexion invalides"}
        )

    return await request_validation_exception_handler(
        request, exc
    )


init_db()
app.middleware("http")(audit_request)


# Registre des VM autorisees
def managed_vms():
    try:
        return json.loads(REGISTRY.read_text())
    except (OSError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="Registre des VM indisponible"
        )


# Connexion Libvirt
@contextmanager
def connect_kvm(write=False):
    conn = None
    try:
        if write:
            conn = libvirt.open("qemu:///system")
        else:
            conn = libvirt.openReadOnly("qemu:///system")

        if conn is None:
            raise HTTPException(
                status_code=503,
                detail="Hyperviseur indisponible"
            )

        yield conn

    except libvirt.libvirtError:
        raise HTTPException(
            status_code=503,
            detail="Operation Libvirt impossible"
        )
    finally:
        if conn is not None:
            conn.close()


# Verification des permissions sur une VM
def get_managed_vm(conn, vm_uuid):
    registry = managed_vms()
    vm_uuid = str(vm_uuid)

    if vm_uuid not in registry:
        raise HTTPException(
            status_code=404,
            detail="VM introuvable ou non autorisee"
        )

    try:
        vm = conn.lookupByUUIDString(vm_uuid)
    except libvirt.libvirtError as exc:
        if exc.get_error_code() == libvirt.VIR_ERR_NO_DOMAIN:
            raise HTTPException(
                status_code=404,
                detail="VM introuvable"
            )
        raise

    if vm.name() != registry[vm_uuid]:
        raise HTTPException(
            status_code=404,
            detail="VM non autorisee"
        )

    return vm


# Informations sur une VM
def vm_details(vm):
    info = vm.info()

    states = {
        1: "running",
        2: "blocked",
        3: "paused",
        4: "shutdown",
        5: "stopped",
        6: "crashed",
        7: "suspended"
    }

    return {
        "name": vm.name(),
        "uuid": vm.UUIDString(),
        "status": states.get(info[0], "unknown"),
        "cpu": info[3],
        "ram_mb": info[1] // 1024
    }


# Accueil
@reader_router.get("/")
def home():
    return {
        "application": "MiniCloud KVM",
        "status": "online",
        "version": "1.2.0"
    }


# Informations hyperviseur
@reader_router.get("/api/host")
def host_info():
    registry = managed_vms()

    with connect_kvm() as conn:
        info = conn.getInfo()

        machines = [
            vm for vm in conn.listAllDomains()
            if registry.get(vm.UUIDString()) == vm.name()
        ]

        return {
            "hostname": conn.getHostname(),
            "hypervisor": conn.getType(),
            "cpu": info[2],
            "ram_mb": info[1],
            "managed_vms": len(machines),
            "active_vms": sum(vm.isActive() for vm in machines)
        }


# Inventaire des VM
@reader_router.get("/api/vms")
def list_vms():
    registry = managed_vms()

    with connect_kvm() as conn:
        return [
            vm_details(vm)
            for vm in conn.listAllDomains()
            if registry.get(vm.UUIDString()) == vm.name()
        ]


# Details d'une VM
@reader_router.get("/api/vms/{vm_uuid}")
def get_vm(vm_uuid: UUID):
    with connect_kvm() as conn:
        vm = get_managed_vm(conn, vm_uuid)
        return vm_details(vm)


# Demarrage
@operator_router.post("/api/vms/{vm_uuid}/start")
def start_vm(vm_uuid: UUID):
    with CREATE_LOCK, connect_kvm(write=True) as conn:
        vm = get_managed_vm(conn, vm_uuid)

        if vm.isActive():
            raise HTTPException(
                status_code=409,
                detail="La VM est deja active"
            )

        check_start_resources(vm)
        vm.create()

        return {
            "message": "VM demarree",
            "vm": vm_details(vm)
        }


# Arret propre
@operator_router.post("/api/vms/{vm_uuid}/stop", status_code=202)
def stop_vm(vm_uuid: UUID):
    with CREATE_LOCK, connect_kvm(write=True) as conn:
        vm = get_managed_vm(conn, vm_uuid)

        if not vm.isActive():
            raise HTTPException(
                status_code=409,
                detail="La VM est deja arretee"
            )

        vm.shutdown()

        return {
            "message": "Demande d'arret envoyee",
            "name": vm.name()
        }


# Redemarrage
@operator_router.post("/api/vms/{vm_uuid}/reboot", status_code=202)
def reboot_vm(vm_uuid: UUID):
    with CREATE_LOCK, connect_kvm(write=True) as conn:
        vm = get_managed_vm(conn, vm_uuid)

        if not vm.isActive():
            raise HTTPException(
                status_code=409,
                detail="La VM est arretee"
            )

        vm.reboot(0)

        return {
            "message": "Demande de redemarrage envoyee",
            "name": vm.name()
        }


# Creation automatisee des VM
from backend.provision import VMCreate, provision_vm, CREATE_LOCK
import subprocess


@operator_router.post("/api/vms", status_code=201)
def create_vm(spec: VMCreate):
    with CREATE_LOCK:
        with connect_kvm(write=True) as conn:
            try:
                vm = provision_vm(
                    conn,
                    spec,
                    managed_vms(),
                    REGISTRY
                )
            except (OSError, subprocess.SubprocessError):
                raise HTTPException(
                    503,
                    "Erreur pendant la preparation de la VM"
                )

            return {
                "message": "VM creee et demarree",
                "vm": vm_details(vm)
            }



# Suppression securisee des VM
from backend.provision import save_registry
from backend.storage import prepare_purge, purge_storage


@protected.delete("/api/vms/{vm_uuid}")
def delete_vm(
    vm_uuid: UUID,
    confirm: str = "",
    delete_storage: bool = False
):
    with CREATE_LOCK:
        with connect_kvm(write=True) as conn:
            vm = get_managed_vm(conn, vm_uuid)
            name = vm.name()

            if confirm != name:
                raise HTTPException(
                    409, "Confirmation du nom requise"
                )

            if vm.isActive():
                raise HTTPException(
                    409, "Arretez la VM avant sa suppression"
                )

            if not vm.isPersistent():
                raise HTTPException(409, "VM non persistante")

            if vm.snapshotNum(0) > 0:
                raise HTTPException(409, "Snapshots presents")

            if vm.listAllCheckpoints(0):
                raise HTTPException(409, "Checkpoints presents")

            if vm.hasManagedSaveImage(0):
                raise HTTPException(409, "Etat sauvegarde present")

            if delete_storage:
                prepare_purge(conn, name, target=vm)

            registry = managed_vms()

            vm.undefine()
            registry.pop(str(vm_uuid), None)

            try:
                save_registry(REGISTRY, registry)
            except OSError:
                raise HTTPException(
                    503,
                    "VM supprimee mais registre a reconciler"
                )

            deleted = []

            if delete_storage:
                try:
                    deleted = purge_storage(conn, name)
                except (libvirt.libvirtError, HTTPException):
                    raise HTTPException(
                        503,
                        "VM supprimee mais nettoyage du stockage incomplet"
                    )

            return {
                "message": "VM supprimee",
                "name": name,
                "uuid": str(vm_uuid),
                "storage_deleted": delete_storage,
                "deleted_volumes": deleted
            }


# Gestion des snapshots
from backend.snapshots import (
    SnapshotCreate,
    snapshot_details,
    create_snapshot,
    restore_snapshot,
    delete_snapshot
)


@reader_router.get("/api/vms/{vm_uuid}/snapshots")
def list_vm_snapshots(vm_uuid: UUID):
    with CREATE_LOCK, connect_kvm() as conn:
        vm = get_managed_vm(conn, vm_uuid)

        return [
            snapshot_details(snapshot)
            for snapshot in vm.listAllSnapshots(0)
        ]


@operator_router.post("/api/vms/{vm_uuid}/snapshots", status_code=201)
def create_vm_snapshot(vm_uuid: UUID, spec: SnapshotCreate):
    with CREATE_LOCK, connect_kvm(write=True) as conn:
        vm = get_managed_vm(conn, vm_uuid)

        return create_snapshot(vm, spec)


@protected.post("/api/vms/{vm_uuid}/snapshots/{name}/restore")
def restore_vm_snapshot(
    vm_uuid: UUID,
    name: str,
    confirm: str = ""
):
    with CREATE_LOCK, connect_kvm(write=True) as conn:
        vm = get_managed_vm(conn, vm_uuid)

        if confirm != name:
            raise HTTPException(
                409, "Confirmation du snapshot requise"
            )

        return restore_snapshot(vm, name)


@protected.delete("/api/vms/{vm_uuid}/snapshots/{name}")
def delete_vm_snapshot(
    vm_uuid: UUID,
    name: str,
    confirm: str = ""
):
    with CREATE_LOCK, connect_kvm(write=True) as conn:
        vm = get_managed_vm(conn, vm_uuid)

        if confirm != name:
            raise HTTPException(
                409, "Confirmation du snapshot requise"
            )

        return delete_snapshot(vm, name)


# Gestion des ressources et du stockage
from backend.resources import (
    resource_summary,
    storage_info,
    check_start_resources
)


@reader_router.get("/api/resources")
def get_resources():
    with CREATE_LOCK, connect_kvm() as conn:
        return resource_summary(conn, managed_vms())


@reader_router.get("/api/storage")
def get_storage():
    with CREATE_LOCK, connect_kvm() as conn:
        return storage_info(conn)


# Gestion du reseau MiniCloud
from backend.network import network_summary


@reader_router.get("/api/network")
def get_network():
    with CREATE_LOCK, connect_kvm() as conn:
        return network_summary(conn, managed_vms())


# Gestion du reseau MiniCloud
from backend.network import network_summary




# Enregistrement des routes
app.include_router(auth_router)
app.include_router(reader_router)
app.include_router(operator_router)
app.include_router(protected)

# Consultation des journaux d'audit
from backend.audit_api import router as audit_router

app.include_router(audit_router)
