import re
import shutil
import xml.etree.ElementTree as ET

import libvirt

from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict


class SnapshotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=40,
        pattern=r"^[a-z0-9][a-z0-9-]*$"
    )


def snapshot_details(snapshot):
    root = ET.fromstring(snapshot.getXMLDesc(0))

    return {
        "name": snapshot.getName(),
        "state": root.findtext("state"),
        "creation_time": root.findtext("creationTime"),
        "description": root.findtext("description")
    }


def check_snapshot_vm(vm):
    if vm.isActive():
        raise HTTPException(
            409, "Arretez la VM avant cette operation"
        )

    if not vm.isPersistent():
        raise HTTPException(409, "VM non persistante")

    if vm.hasManagedSaveImage(0):
        raise HTTPException(409, "Etat sauvegarde present")

    if vm.listAllCheckpoints(0):
        raise HTTPException(409, "Checkpoints presents")

    root = ET.fromstring(
        vm.XMLDesc(libvirt.VIR_DOMAIN_XML_INACTIVE)
    )

    disks = {}

    for disk in root.findall("./devices/disk"):
        target = disk.find("target")

        if target is not None:
            disks[target.get("dev")] = disk

    if set(disks) != {"vda", "vdb"}:
        raise HTTPException(
            409, "Configuration des disques non supportee"
        )

    driver = disks["vda"].find("driver")

    if driver is None or driver.get("type") != "qcow2":
        raise HTTPException(409, "Disque QCOW2 requis")

    if disks["vdb"].find("readonly") is None:
        raise HTTPException(
            409, "Disque Cloud-init non protege"
        )


def create_snapshot(vm, spec):
    check_snapshot_vm(vm)

    if vm.snapshotNum(0) >= 1:
        raise HTTPException(
            409, "Un seul snapshot par VM est autorise"
        )

    free = shutil.disk_usage(
        "/var/lib/libvirt/minicloud/images"
    ).free

    if free < 3 * 1024**3:
        raise HTTPException(
            409, "Espace disque insuffisant"
        )

    root = ET.Element("domainsnapshot")

    ET.SubElement(root, "name").text = spec.name

    ET.SubElement(root, "description").text = (
        "MiniCloud KVM - snapshot interne"
    )

    ET.SubElement(root, "memory", snapshot="no")

    disks = ET.SubElement(root, "disks")

    ET.SubElement(
        disks, "disk",
        name="vda",
        snapshot="internal"
    )

    ET.SubElement(
        disks, "disk",
        name="vdb",
        snapshot="no"
    )

    xml = ET.tostring(root, encoding="unicode")

    snapshot = vm.snapshotCreateXML(xml, 0)

    return snapshot_details(snapshot)


def get_snapshot(vm, name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", name):
        raise HTTPException(422, "Nom de snapshot invalide")

    try:
        return vm.snapshotLookupByName(name, 0)

    except libvirt.libvirtError as exc:
        if exc.get_error_code() == libvirt.VIR_ERR_NO_DOMAIN_SNAPSHOT:
            raise HTTPException(404, "Snapshot introuvable")

        raise


def check_managed_snapshot(vm, snapshot):
    check_snapshot_vm(vm)

    details = snapshot_details(snapshot)

    if (
        details["state"] != "shutoff"
        or details["description"] !=
        "MiniCloud KVM - snapshot interne"
        or vm.snapshotNum(0) != 1
    ):
        raise HTTPException(
            409, "Snapshot non supporte"
        )

    root = ET.fromstring(snapshot.getXMLDesc(0))

    for disk in root.findall("./disks/disk"):
        if disk.get("snapshot") not in ("internal", "no"):
            raise HTTPException(
                409, "Snapshot externe non supporte"
            )


def restore_snapshot(vm, name):
    snapshot = get_snapshot(vm, name)

    check_managed_snapshot(vm, snapshot)

    vm.revertToSnapshot(snapshot, 0)

    return {
        "message": "Snapshot restaure",
        "snapshot": name,
        "vm": vm.name()
    }


def delete_snapshot(vm, name):
    snapshot = get_snapshot(vm, name)

    check_managed_snapshot(vm, snapshot)

    snapshot.delete(0)

    return {
        "message": "Snapshot supprime",
        "snapshot": name,
        "vm": vm.name()
    }
