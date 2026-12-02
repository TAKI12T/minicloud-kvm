#!/bin/bash
set -euo pipefail

NAME="${2:-mc-vm-01}"
if [[ ! "$NAME" =~ ^mc-[a-z0-9]+(-[a-z0-9]+)*$ ]] || [[ ${#NAME} -gt 63 ]]; then
    echo "Erreur : nom de VM invalide."
    exit 1
fi
BASE="/var/lib/libvirt/minicloud/templates/debian12-base.qcow2"
DIR="/var/lib/libvirt/minicloud/images"
DISK="$DIR/$NAME.qcow2"
SEED="$DIR/$NAME-seed.iso"
PUBKEY="${1:?Clé publique SSH requise}"

if virsh dominfo "$NAME" >/dev/null 2>&1 ||
   [ -e "$DISK" ] || [ -e "$SEED" ]; then
    echo "Erreur : VM ou fichiers déjà existants."
    exit 1
fi

ssh-keygen -lf "$PUBKEY" >/dev/null
KEY=$(awk '{print $1, $2}' "$PUBKEY")

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "[1/4] Création du disque virtuel"

qemu-img create -f qcow2 -F qcow2 \
-b "$BASE" "$DISK" 5G

echo "[2/4] Configuration Cloud-init"

cat > "$TMP/user-data" <<EOF
#cloud-config
hostname: $NAME
manage_etc_hosts: true
users:
  - name: clouduser
    groups: [sudo]
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    shell: /bin/bash
    lock_passwd: true
    ssh_authorized_keys:
      - $KEY
ssh_pwauth: false
disable_root: true
EOF

cat > "$TMP/meta-data" <<EOF
instance-id: $NAME
local-hostname: $NAME
EOF

cloud-localds "$SEED" \
"$TMP/user-data" "$TMP/meta-data"

echo "[3/4] Déploiement de la VM"

virt-install \
--connect qemu:///system \
--name "$NAME" \
--memory 1024 \
--vcpus 1 \
--disk path="$DISK",format=qcow2,bus=virtio \
--disk path="$SEED",device=disk,format=raw,bus=virtio,readonly=on \
--os-variant debian11 \
--network network=minicloud-net,model=virtio \
--graphics none \
--import \
--noautoconsole

echo "[4/4] Actualisation du stockage"

virsh pool-refresh minicloud

echo "VM $NAME créée avec succès."
