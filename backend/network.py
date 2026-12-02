import time
import ipaddress
import xml.etree.ElementTree as ET

from fastapi import HTTPException


NETWORK = "minicloud-net"


def network_summary(conn, registry):
    network = conn.networkLookupByName(NETWORK)

    root = ET.fromstring(network.XMLDesc(0))

    bridge = root.find("bridge")
    forward = root.find("forward")
    ip = root.find("ip")

    if ip is None:
        raise HTTPException(
            503, "Configuration IP indisponible"
        )

    gateway = ip.get("address")

    subnet = str(ipaddress.ip_network(
        f"{gateway}/{ip.get('netmask')}",
        strict=False
    ))

    ranges = [
        {
            "start": item.get("start"),
            "end": item.get("end")
        }
        for item in ip.findall("./dhcp/range")
    ]

    active = bool(network.isActive())

    leases = network.DHCPLeases() if active else []

    machines = []

    for vm in conn.listAllDomains():

        if registry.get(vm.UUIDString()) != vm.name():
            continue

        domain = ET.fromstring(vm.XMLDesc(0))

        for interface in domain.findall(
            "./devices/interface"
        ):
            source = interface.find("source")
            mac = interface.find("mac")

            if source is None or mac is None:
                continue

            if source.get("network") != NETWORK:
                continue

            mac_address = mac.get("address")

            vm_leases = [
                {
                    "ip": lease.get("ipaddr"),
                    "prefix": lease.get("prefix"),
                    "expiry_time": lease.get("expirytime")
                }
                for lease in leases
                if lease.get("mac") == mac_address
                and lease.get("expirytime", 0) > time.time()
            ]

            machines.append({
                "name": vm.name(),
                "uuid": vm.UUIDString(),
                "active": bool(vm.isActive()),
                "mac": mac_address,
                "dhcp_leases": vm_leases
            })

    return {
        "name": network.name(),
        "active": active,
        "persistent": bool(network.isPersistent()),
        "autostart": bool(network.autostart()),
        "bridge": (
            bridge.get("name")
            if bridge is not None else None
        ),
        "mode": (
            forward.get("mode", "nat")
            if forward is not None else "isolated"
        ),
        "subnet": subnet,
        "gateway": gateway,
        "dhcp_enabled": ip.find("dhcp") is not None,
        "dhcp_ranges": ranges,
        "managed_interfaces": len(machines),
        "machines": machines
    }
