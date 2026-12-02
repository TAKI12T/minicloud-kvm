import shutil
import math

from pathlib import Path
from fastapi import HTTPException

GIB = 1024 ** 3
MIB = 1024 ** 2

POOL = "minicloud"
DIRECTORY = "/var/lib/libvirt/minicloud/images"

DISK_QUOTA = 15 * GIB
RAM_RESERVE_MB = 1536
DISK_RESERVE = 3 * GIB


def memory_info():
    values = {}

    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        values[key] = int(value.strip().split()[0])

    return {
        "total_mb": values["MemTotal"] // 1024,
        "available_mb": values["MemAvailable"] // 1024,
        "used_mb": (
            values["MemTotal"] - values["MemAvailable"]
        ) // 1024
    }


def storage_info(conn):
    pool = conn.storagePoolLookupByName(POOL)

    if not pool.isActive():
        raise HTTPException(503, "Pool indisponible")


    provisioned = 0
    allocated = 0
    volumes = []

    for volume in pool.listAllVolumes():
        info = volume.info()

        if volume.name().endswith(".qcow2"):
            provisioned += info[1]

        allocated += info[2]

        volumes.append({
            "name": volume.name(),
            "capacity_bytes": info[1],
            "allocated_bytes": info[2]
        })

    physical = shutil.disk_usage(DIRECTORY)

    return {
        "pool": POOL,
        "quota_gb": DISK_QUOTA / GIB,
        "provisioned_gb": round(provisioned / GIB, 2),
        "quota_available_gb": round(
            max(0, DISK_QUOTA - provisioned) / GIB, 2
        ),
        "quota_usage_percent": round(
            provisioned / DISK_QUOTA * 100, 2
        ),
        "allocated_gb": round(allocated / GIB, 2),
        "physical_total_gb": round(physical.total / GIB, 2),
        "physical_available_gb": round(physical.free / GIB, 2),
        "volumes": volumes
    }


def resource_summary(conn, registry):
    host = conn.getInfo()

    managed = [
        vm for vm in conn.listAllDomains()
        if registry.get(vm.UUIDString()) == vm.name()
    ]

    active = [vm for vm in managed if vm.isActive()]

    return {
        "hostname": conn.getHostname(),
        "cpu": {
            "host_vcpus": host[2],
            "provisioned_vcpus": sum(
                vm.info()[3] for vm in managed
            ),
            "active_vcpus": sum(
                vm.info()[3] for vm in active
            )
        },
        "memory": {
            **memory_info(),
            "reserve_mb": RAM_RESERVE_MB,
            "managed_provisioned_mb": sum(
                vm.info()[1] // 1024 for vm in managed
            ),
            "managed_active_mb": sum(
                vm.info()[1] // 1024 for vm in active
            )
        },
        "storage": storage_info(conn),
        "vms": {
            "total": len(managed),
            "active": len(active),
            "inactive": len(managed) - len(active)
        }
    }


def check_start_resources(vm):
    required_mb = math.ceil(vm.info()[1] / 1024)
    available_mb = memory_info()["available_mb"]

    if available_mb < required_mb + RAM_RESERVE_MB:
        raise HTTPException(
            409,
            "RAM insuffisante pour demarrer la VM"
        )

    if shutil.disk_usage(DIRECTORY).free < DISK_RESERVE:
        raise HTTPException(
            409,
            "Espace physique insuffisant"
        )
