import os
import re
import xml.etree.ElementTree as ET

from pathlib import Path
from fastapi import HTTPException

POOL = "minicloud"
DIRECTORY = Path("/var/lib/libvirt/minicloud/images")


def references_storage(xml, paths, names):
    root = ET.fromstring(xml)

    for element in root.iter():
        values = list(element.attrib.values())

        if element.text:
            values.append(element.text.strip())

        for value in values:
            if value.startswith("/"):
                if os.path.realpath(value) in paths:
                    return True

        if (
            element.get("pool") == POOL
            and element.get("volume") in names
        ):
            return True

    return False


def prepare_purge(conn, name, target=None):
    if not re.fullmatch(
        r"mc-[a-z0-9]+(-[a-z0-9]+)*", name
    ) or len(name) > 63:
        raise HTTPException(409, "Nom de VM invalide")

    pool = conn.storagePoolLookupByName(POOL)

    if not pool.isActive():
        raise HTTPException(503, "Pool indisponible")

    pool.refresh(0)

    names = {
        f"{name}.qcow2",
        f"{name}-seed.iso"
    }

    paths = {
        str(DIRECTORY / volume_name)
        for volume_name in names
    }

    volumes = []

    for volume_name in sorted(names):
        volume = pool.storageVolLookupByName(volume_name)

        expected = str(DIRECTORY / volume_name)

        if (
            volume.path() != expected
            or os.path.realpath(volume.path()) != expected
        ):
            raise HTTPException(
                409, "Chemin de stockage non autorise"
            )

        volumes.append(volume)

    if target is not None:
        root = ET.fromstring(target.XMLDesc(0))

        disks = root.findall("./devices/disk")
        sources = {
            disk.find("source").get("file")
            for disk in disks
            if disk.find("source") is not None
        }

        if len(disks) != 2 or sources != paths:
            raise HTTPException(
                409, "Configuration de stockage inattendue"
            )

    for domain in conn.listAllDomains():
        if target is not None:
            if domain.UUIDString() == target.UUIDString():
                continue

        if domain.name() == name:
            raise HTTPException(
                409, "Une VM portant ce nom existe encore"
            )

        xml_documents = [domain.XMLDesc(0)]

        if domain.isPersistent():
            xml_documents.append(domain.XMLDesc(2))

        for snapshot in domain.listAllSnapshots(0):
            xml_documents.append(snapshot.getXMLDesc(0))

        for xml in xml_documents:
            if references_storage(xml, paths, names):
                raise HTTPException(
                    409,
                    "Volume utilise par une autre VM"
                )

    for volume in pool.listAllVolumes():
        if volume.name() in names:
            continue

        if references_storage(
            volume.XMLDesc(0), paths, names
        ):
            raise HTTPException(
                409,
                "Volume utilise comme disque de reference"
            )

    return volumes


def purge_storage(conn, name):
    volumes = prepare_purge(conn, name)
    deleted = []

    for volume in volumes:
        volume_name = volume.name()
        volume.delete(0)
        deleted.append(volume_name)

    return deleted
