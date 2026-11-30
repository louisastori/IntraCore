# Design

## Context

La fenêtre native, le contrat et le client asynchrone existent. La première vue présente des sites et des chariots fictifs ainsi que les états reçus du backend local. [Spécification du bureau](specs/desktop-workspace/spec.md)

## Goals / Non-Goals

- Structurer le bureau autour de la sélection des sites, du plan et de l’inspection de la flotte.
- Garder les règles métier et l’édition persistante dans les changements du backend prévus sur la feuille de route.

## Decisions

- L’état d’interface conserve la source affichée et les identifiants sélectionnés. Au démarrage, il charge l’exemple v1 commun et choisit son premier site. Les instantanés backend alimentent une source dédiée.
- Un thread Tokio lit l’état REST puis le WebSocket de `127.0.0.1:8000`. Il signale ses résultats au rendu egui par un canal et lui demande de rafraîchir l’affichage. Après une déconnexion, il attend avant une nouvelle tentative. Le bureau reste disponible pendant cette attente.
- Le plan dessine le périmètre du site et les poses des véhicules dans leur repère. Il conserve le ratio longueur/largeur et transpose Y vers le haut de la vue. Les catégories 1B et 5 utilisent respectivement le cyan et l’ambre issus des maquettes.
- La cible Cargo bâtit l’exécutable de développement. La commande documentée place une copie nommée `IntraCore.exe` à la racine du dossier.

## Risks / Trade-offs

- Une vue locale doit rester lisible pendant une panne du backend. L’indicateur distingue une connexion en cours, un état reçu et une interruption.
- Les tests unitaires couvrent la sélection et les changements de source. Le démarrage graphique et la mise à jour du fichier exécutable sont vérifiés sous Windows.
