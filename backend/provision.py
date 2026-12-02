import io
import os
import json
import shutil
import logging
import tempfile
import subprocess
import threading
from pathlib import Path
from uuid import uuid4

import libvirt
from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict

BASE = "/var/lib/libvirt/minicloud/templates/debian12-base.qcow2"
POOL = "minicloud"
NETWORK = "minicloud-net"
PUBLIC_KEY = Path.home() / ".ssh/minicloud-demo.pub"

GIB = 1024 ** 3
CREATE_LOCK = threading.Lock()
logger = logging.getLogger("minicloud.provision")


class VMCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        pattern=r"^mc-[a-z0-9]+(-[a-z0-9]+)*$",
        max_length=63
    )
    cpu: int = Field(default=1, ge=1, le=2, strict=True)
    ram_mb: int = Field(default=1024, ge=512, le=2048, strict=True)
    disk_gb: int = Field(default=5, ge=5, le=10, strict=True)


def check_resources(conn, pool, spec):
    meminfo = Path("/proc/meminfo").read_text()

    available_mb = next(
        int(line.split()[1]) // 1024
        for line in meminfo.splitlines()
        if line.startswith("MemAvailable:")
    )

    if available_mb < spec.ram_mb + 1536:
        raise HTTPException(
            409, "Memoire RAM disponible insuffisante"
        )

    if spec.cpu > conn.getInfo()[2]:
        raise HTTPException(
            409, "Nombre de CPU insuffisant"
        )

    available_disk = min(
        pool.info()[3],
        shutil.disk_usage(
            "/var/lib/libvirt/minicloud/images"
        ).free
    )

    if available_disk < (spec.disk_gb + 3) * GIB:
        raise HTTPException(
            409, "Espace disque disponible insuffisant"
        )

    allocated_capacity = sum(
        vol.info()[1]
        for vol in pool.listAllVolumes()
        if vol.name().endswith(".qcow2")
    )

    if allocated_capacity + spec.disk_gb * GIB > 15 * GIB:
        raise HTTPException(
            409, "Quota de stockage MiniCloud depasse"
        )


def save_registry(path, registry):
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=path.parent,
            delete=False
        ) as file:
            temp_path = Path(file.name)
            json.dump(registry, file, indent=4)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, path)

    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def build_seed(name, vm_uuid):
    subprocess.run(
        ["ssh-keygen", "-lf", str(PUBLIC_KEY)],
        check=True,
        capture_output=True,
        timeout=10
    )

    key = " ".join(
        PUBLIC_KEY.read_text().split()[:2]
    )

    user_data = f"""#cloud-config
hostname: {name}
manage_etc_hosts: true
users:
  - name: clouduser
    groups: [sudo]
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    shell: /bin/bash
    lock_passwd: true
    ssh_authorized_keys:
      - {key}
ssh_pwauth: false
disable_root: true
"""

    meta_data = f"""instance-id: {vm_uuid}
local-hostname: {name}
"""

    with tempfile.TemporaryDirectory() as directory:
        directory = Path(directory)

        user_file = directory / "user-data"
        meta_file = directory / "meta-data"
        seed_file = directory / "seed.iso"

        user_file.write_text(user_data)
        meta_file.write_text(meta_data)

        subprocess.run(
            [
                "cloud-localds",
                str(seed_file),
                str(user_file),
                str(meta_file)
            ],
            check=True,
            capture_output=True,
            timeout=30
        )

        return seed_file.read_bytes()


def upload_seed(conn, volume, payload):
    stream = conn.newStream(0)

    try:
        volume.upload(stream, 0, len(payload), 0)

        stream.sendAll(
            lambda stream, size, source: source.read(size),
            io.BytesIO(payload)
        )

        stream.finish()

    except Exception:
        try:
            stream.abort()
        except libvirt.libvirtError:
            pass
        raise


def provision_vm(conn, spec, registry, registry_path):
    pool = conn.storagePoolLookupByName(POOL)
    network = conn.networkLookupByName(NETWORK)

    if not pool.isActive() or not network.isActive():
        raise HTTPException(
            503, "Stockage ou reseau indisponible"
        )

    pool.refresh(0)

    name = spec.name
    disk_name = f"{name}.qcow2"
    seed_name = f"{name}-seed.iso"

    if (
        name in registry.values()
        or any(vm.name() == name for vm in conn.listAllDomains())
        or disk_name in pool.listVolumes()
        or seed_name in pool.listVolumes()
    ):
        raise HTTPException(
            409, "VM ou fichiers deja existants"
        )

    check_resources(conn, pool, spec)

    vm_uuid = str(uuid4())
    payload = build_seed(name, vm_uuid)

    volumes = []
    domain = None

    try:
        disk_xml = f"""
        <volume>
            <name>{disk_name}</name>
            <capacity unit="GiB">{spec.disk_gb}</capacity>
            <allocation>0</allocation>
            <target>
                <format type="qcow2"/>
            </target>
            <backingStore>
                <path>{BASE}</path>
                <format type="qcow2"/>
            </backingStore>
        </volume>
        """

        disk = pool.createXML(disk_xml, 0)
        volumes.append(disk)

        seed_xml = f"""
        <volume>
            <name>{seed_name}</name>
            <capacity unit="bytes">{len(payload)}</capacity>
            <target>
                <format type="raw"/>
            </target>
        </volume>
        """

        seed = pool.createXML(seed_xml, 0)
        volumes.append(seed)

        upload_seed(conn, seed, payload)

        domain_xml = f"""
        <domain type="kvm">
            <name>{name}</name>
            <uuid>{vm_uuid}</uuid>
            <memory unit="MiB">{spec.ram_mb}</memory>
            <currentMemory unit="MiB">{spec.ram_mb}</currentMemory>
            <vcpu>{spec.cpu}</vcpu>
            <os>
                <type arch="x86_64" machine="pc-q35-7.2">hvm</type>
                <boot dev="hd"/>
            </os>
            <features>
                <acpi/>
                <apic/>
            </features>
            <cpu mode="host-passthrough"/>
            <clock offset="utc"/>
            <on_poweroff>destroy</on_poweroff>
            <on_reboot>restart</on_reboot>
            <on_crash>destroy</on_crash>
            <devices>
                <emulator>/usr/bin/qemu-system-x86_64</emulator>

                <disk type="file" device="disk">
                    <driver name="qemu" type="qcow2"/>
                    <source file="{disk.path()}"/>
                    <target dev="vda" bus="virtio"/>
                </disk>

                <disk type="file" device="disk">
                    <driver name="qemu" type="raw"/>
                    <source file="{seed.path()}"/>
                    <target dev="vdb" bus="virtio"/>
                    <readonly/>
                </disk>

                <interface type="network">
                    <source network="{NETWORK}"/>
                    <model type="virtio"/>
                </interface>

                <serial type="pty">
                    <target port="0"/>
                </serial>

                <console type="pty">
                    <target type="serial" port="0"/>
                </console>

                <memballoon model="virtio"/>

                <rng model="virtio">
                    <backend model="random">/dev/urandom</backend>
                </rng>
            </devices>
        </domain>
        """

        domain = conn.defineXML(domain_xml)

        updated_registry = dict(registry)
        updated_registry[vm_uuid] = name

        save_registry(registry_path, updated_registry)

    except Exception:
        safe_cleanup = True

        if domain is not None:
            try:
                domain.undefine()
            except libvirt.libvirtError:
                safe_cleanup = False
                logger.exception("Nettoyage du domaine impossible")

        if safe_cleanup:
            for volume in reversed(volumes):
                try:
                    volume.delete(0)
                except libvirt.libvirtError:
                    logger.exception("Nettoyage du volume impossible")

        raise

    try:
        domain.create()
    except libvirt.libvirtError:
        raise HTTPException(
            503,
            f"VM {name} creee et enregistree, mais demarrage impossible"
        )

    return domain
