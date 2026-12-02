# Validation et limites

## Tests déjà réalisés pendant le développement
- Création, arrêt, démarrage et suppression de VM via API et navigateur ; suppression des volumes de mc-vm-05 puis création de mc-vm-06.
- SSH sur mc-vm-06, Debian 12, cloud-init done, disque 5 Gio, adresse 172.28.50.30 (bail susceptible de changer).
- Quota 15 Gio atteint : refus HTTP 409 ; tests unitaires de réserve RAM/disque.
- JWT invalide/expiré refusé ; rôles admin/operator/viewer ; arrêt et démarrage réels par operator, refus viewer.
- Snapshots internes via API : création, restauration et suppression, blocage sur VM active ; restauration du fichier initial observée. La preuve du contenu modifié avant restauration reste à enregistrer pour la vidéo.
- Réseau : DHCP, communication entre VM, refus du routage IPv4 extérieur même avec route ajoutée, filtrage des ports de l'hôte, SSH hôte vers VM.
- Audit : acteur, méthode, endpoint et code HTTP ; pagination et filtres, accès réservé à admin.

## À exécuter avant remise (ne pas cocher sans preuve)
- [ ] `npm run build` et `npm run lint` après la finalisation.
- [ ] `python -m unittest discover -s tests -p 'test_*.py' -v`.
- [ ] `python tests/check_final_http.py` (trois comptes, tests non destructifs).
- [ ] Réseau : trois VM, MAC/IP, absence de VM supprimée dans l'inventaire géré.
- [ ] Snapshot graphique : écrire V1 dans une VM de test, arrêter, créer, démarrer, écrire V2 et vérifier, arrêter, restaurer, démarrer, vérifier V1 ; arrêter et supprimer le snapshot, redémarrer.
- [ ] Operator peut créer un snapshot arrêté mais ne peut pas restaurer/supprimer ; viewer consulte uniquement.
- [ ] Audit : filtre viewer/403, pagination, absence du menu pour les autres rôles.
- [ ] Mode compilé : connexion, API 401 sans jeton, service utilisateur actif, ports locaux seulement.
- [ ] Vérifier le pare-feu après redémarrage planifié si possible ; ne pas interrompre les anciens TP sans accord.
- [ ] Dépôt relu sans secrets, accès formateur vérifié, vidéo et bilan IA réels.

## Limites connues
- Un seul hyperviseur administré, pas de HA ni migration dans MiniCloud. Réseau et pool fixes ; consultation graphique du réseau et du stockage, pas de création arbitraire de réseaux/pools. L'application configure le rattachement et les volumes lors du provisionnement.
- Debian 12 uniquement ; clé publique de déploiement commune ; pas de séparation par locataire. Les rôles sont globaux.
- Surallocation CPU autorisée, pas de mesure instantanée CPU. Réserve RAM/disque vérifiée au démarrage/création, pas de réservation permanente. QCOW2 thin provisioning ; snapshots consomment du disque physique. Un snapshot n'est pas une sauvegarde indépendante.
- Journal SQLite local non immuable, pas de collecte distante. Les réponses 202 indiquent l'acceptation d'une demande. Pas de révocation individuelle des JWT ni de limitation de débit ; accès local via SSH. Les jetons restent en mémoire côté navigateur.
- Le compte de service possède des droits Libvirt plus larges que le périmètre applicatif ; le registre filtre les VM côté API. Un seul worker requis pour les verrous en mémoire. Les échecs partiels de suppression/provisionnement peuvent nécessiter une intervention administrative. Pas de garantie de restauration après panne hôte.
- Le contrôle des références de stockage est local à Libvirt ; les références externes ne sont pas toutes détectables. La persistance des règles réseau après reboot et le filtrage IPv6 complet doivent encore être vérifiés.
