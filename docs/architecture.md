# Architecture MiniCloud KVM

```mermaid
flowchart TD
  B[Navigateur Windows] -->|Tunnel SSH| W[Uvicorn local 127.0.0.1:8000]
  W --> F[React compilé / Tailwind]
  W --> A[FastAPI / JWT / RBAC]
  A --> U[(SQLite utilisateurs et audits)]
  A --> R[Registre JSON des VM]
  A --> L[Libvirt Python / qemu system]
  L --> K[QEMU / KVM imbriqué sur Google Compute Engine]
  K --> V1[mc-vm-01]
  K --> V2[mc-vm-02]
  K --> V3[mc-vm-06]
  V1 --- N[virbr-mc / minicloud-net / DHCP]
  V2 --- N
  V3 --- N
  K --> P[Pool minicloud / QCOW2 / seed Cloud-init]
  P --> T[Image Debian 12 de référence en lecture seule]
```

En développement : Vite 127.0.0.1:5173 relaie /api vers FastAPI 127.0.0.1:8000. En mode compilé : un seul processus ASGI sur 8000, un seul worker. Le port local du navigateur reste 5173 si le tunnel est redirigé vers 8000.

Le réseau 172.28.50.0/24 est isolé du routage extérieur par Libvirt ; les VM partagent le même bridge. Les règles MC_HOST_IN limitent les services accessibles sur l'hyperviseur depuis ce bridge. Le stockage est local et le quota de capacité virtuelle est de 15 Gio. Les anciens TP et les autres hyperviseurs ne sont pas administrés par cette application.

Réutilisés : KVM, QEMU, Libvirt, Debian, Cloud-init, FastAPI, SQLite, React, Tailwind, Vite, Argon2 et PyJWT. Développés/intégrés : API métier, registre, orchestration de provisionnement, contrôles de ressources, permissions, audit, interface et tests. L'application n'est pas un nouvel hyperviseur.
