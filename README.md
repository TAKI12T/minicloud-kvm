# MiniCloud KVM

Plateforme pédagogique de gestion réelle de machines virtuelles KVM/Libvirt : authentification JWT, rôles, inventaire, cycle de vie, provisionnement Debian 12 avec Cloud-init, stockage QCOW2, réseau isolé, snapshots internes, ressources et audit.

## Architecture et documentation

- [Architecture](docs/architecture.md)
- [Tests et limites](docs/validation.md)
- [Contributions et bilan IA](docs/contributions-ia.md)
- [Vidéo](docs/video.md)
- [Exemple de journal](docs/audit-example.txt)

## Prérequis

Hôte Debian 12 avec virtualisation KVM disponible (`/dev/kvm`), par exemple une VM GCE avec virtualisation imbriquée activée, suffisamment de RAM/disque. Installation sur un hôte de laboratoire dédié. Ne pas écraser un pool, un réseau ou un registre existant. Les commandes suivantes sont à adapter si les ressources existent déjà.

```bash
sudo apt update
sudo apt install qemu-system-x86 libvirt-daemon-system libvirt-clients virtinst cloud-image-utils python3-venv python3-libvirt git iptables
sudo usermod -aG libvirt,kvm "$USER"
```

Reconnecter la session puis vérifier `virsh -c qemu:///system list --all`. Cloner le dépôt dans `~/minicloud-kvm`.

```bash
cd ~/minicloud-kvm
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
sudo mkdir -p /var/lib/libvirt/minicloud/{images,templates}
```

Obtenir une image cloud Debian 12 QCOW2 de source officielle et vérifier son intégrité. La placer à l'emplacement suivant (exemple : fichier source `~/debian12-base.qcow2` ; ne pas écraser un template existant) :

```bash
sudo qemu-img convert -O qcow2 ~/debian12-base.qcow2 /var/lib/libvirt/minicloud/templates/debian12-base.qcow2
sudo chmod 444 /var/lib/libvirt/minicloud/templates/debian12-base.qcow2
virsh -c qemu:///system pool-define-as minicloud dir --target /var/lib/libvirt/minicloud/images
virsh -c qemu:///system pool-start minicloud
virsh -c qemu:///system pool-autostart minicloud
virsh -c qemu:///system net-define configs/minicloud-net.xml
virsh -c qemu:///system net-start minicloud-net
virsh -c qemu:///system net-autostart minicloud-net
```

Vérifier que le compte de l'application peut accéder à Libvirt et que QEMU peut lire le template. Installer le pare-feu dédié après relecture de `scripts/firewall.sh` :

```bash
sudo install -m 755 scripts/firewall.sh /usr/local/sbin/minicloud-firewall
sudo install -m 644 configs/minicloud-firewall.service /etc/systemd/system/minicloud-firewall.service
sudo systemctl daemon-reload
sudo systemctl enable --now minicloud-firewall.service
```

Créer les données locales uniquement si absentes (ne jamais remplacer un registre existant) :

```bash
umask 077
mkdir -p ~/.config/minicloud ~/.local/state/minicloud ~/.ssh
[ -f configs/managed-vms.json ] || printf '{}\n' > configs/managed-vms.json
[ -f ~/.config/minicloud/jwt-secret ] || python -c 'import secrets; print(secrets.token_hex(32))' > ~/.config/minicloud/jwt-secret
chmod 600 ~/.config/minicloud/jwt-secret
```

Créer la clé de déploiement `ssh-keygen -t ed25519 -f ~/.ssh/minicloud-demo` si elle n'existe pas, avec une phrase secrète. Ne jamais publier la clé privée. Créer les comptes avec des mots de passe uniques d'au moins 12 caractères :

```bash
python -m backend.auth create-user admin admin
python -m backend.auth create-user operator operator
python -m backend.auth create-user viewer viewer
```

## Frontend et lancement

Installer Node.js 24 (par exemple via NVM). Puis :

```bash
cd ~/minicloud-kvm/frontend
npm ci
npm run build
npm run lint
cd ..
source .venv/bin/activate
python -m uvicorn backend.web:app --host 127.0.0.1 --port 8000 --workers 1
```

Depuis le poste client, créer un tunnel SSH local 5173 vers 127.0.0.1:8000 de l'hôte. Ouvrir http://127.0.0.1:5173. Ne pas exposer les ports 8000/5173 sur Internet. En développement, utiliser `backend.main:app` sur 8000 et `npm run dev` sur 5173 ; tunnel vers 5173 distant. Pour un lancement persistant, installer `configs/minicloud-web.service` dans `~/.config/systemd/user/`, puis `systemctl --user daemon-reload` et `systemctl --user enable --now minicloud-web` (après arrêt des anciens processus). Linger peut être activé par un administrateur pour survivre à la déconnexion SSH.

## Permissions

| Fonction | admin | operator | viewer |
|---|---|---|---|
| Inventaire, ressources, stockage, réseau, snapshots (lecture) | Oui | Oui | Oui |
| Création, démarrage, arrêt, redémarrage VM | Oui | Oui | Non |
| Création snapshot | Oui | Oui | Non |
| Restauration/suppression snapshot, suppression VM et stockage | Oui | Non | Non |
| Audit | Oui | Non | Non |

## Tests

```bash
cd ~/minicloud-kvm
source .venv/bin/activate
python -m unittest discover -s tests -p 'test_*.py' -v
python tests/check_final_http.py
```

Les tests HTTP demandent les mots de passe localement et utilisent des UUID inexistants ou un nom en doublon pour vérifier les refus sans supprimer de VM. Les tests graphiques et la démonstration réelle sont décrits dans `docs/validation.md`.

## Sécurité

Les secrets et bases SQLite restent hors du dépôt. Le registre de l'environnement courant n'est pas publié. Le réseau et le pool sont dédiés, le backend vérifie les permissions, le quota et les confirmations. Voir les limites documentées : solution de laboratoire, pas une plateforme de production multi-tenant.
