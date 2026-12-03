# Proposal

## Why

Dans le bureau Windows IntraCore, le bouton **Simuler une commande** rejoue uniquement le scénario figé de démonstration (`GET /api/v1/simulation-demo`) sans permettre de choisir une commande du site sélectionné. Par ailleurs, **Superviser la simulation** reste vide tant qu’un client externe ne pilote pas la session, ce qui empêche de visualiser les mouvements des chariots 1B et 5 directement dans l’exécutable Windows autonome.

## What Changes

- Permettre de sélectionner et rejouer une commande enregistrée du site actif dans la fenêtre **Simulation de commande** du bureau Rust, tout en conservant l’accès au scénario de démonstration embarqué.
- Calculer côté backend Python les paramètres par défaut de simulation de commande (zones du site, allées en serpentin, point de départ 1B, palettes en réception, bras simulé et palette cible) pour le site sélectionné afin que le bureau Rust ne duplique aucune règle métier.
- Permettre de démarrer, mettre en lecture/pause, avancer pas à pas et arrêter une session contrôlée de mouvement de flotte (`traffic_enabled: true`) sur le site actif directement depuis le bureau, afin de voir les chariots 1B et 5 se déplacer en temps réel avec leurs réservations, trajectoires et alertes.
- Conserver les routes existantes (`GET /api/v1/simulation-demo`, `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation`, `POST /api/v1/sites/{site_id}/simulation`, `/step`, `/supervision`, `DELETE`) sans rupture de compatibilité.

## Capabilities

### New Capabilities

_(Aucune nouvelle capacité racine : l’évolution prolonge deux capacités existantes.)_

### Modified Capabilities

- `warehouse-digital-twin`: permettre au bureau Windows de lister les commandes du site sélectionné et de rejouer l’une d’elles via le jumeau numérique du backend, en affichant les phases exécutées, les trajets, le bras robotisé 3D, les statistiques ou le motif de blocage.
- `fleet-supervision`: permettre au bureau Windows de démarrer, faire avancer (lecture continue ou pas à pas) et arrêter une session de mouvement simulé de la flotte du site sélectionné, avec protection contre les réponses périmées et respect des contrôles de collision.

## Non-Goals

- Aucun actionnement d’équipement réel : tous les mouvements et prises restent purement simulés.
- Pas de création, modification ou suppression de commandes depuis l’interface bureau (les commandes restent gérées via l’API et les jeux de données du site).
- Pas de modification des algorithmes de cinématique, de détection de collision, de priorité 5/1B ou de placement 3D.
- Pas de couplage entre le backend Python et la base MySQL.

## Dependencies

- Capacités existantes : `warehouse-digital-twin`, `fleet-supervision`, `store-orders`, `simulation-clock`, `vehicle-catalog`, `desktop-workspace`.
- Aucune nouvelle dépendance Python ou Rust requise.

## Unresolved Decisions

- **Comportement si une session externe est déjà active** : lorsque **Superviser la simulation** détecte une session déjà ouverte par un outil externe (ex. pilote CLI), le bureau doit-il rester en observation seule et exiger un clic explicite sur « Arrêter la session » avant d’en ouvrir une nouvelle ? (Recommandé : oui, pour ne pas écraser une session externe.)
- **Cotes provisoires de cinématique pour les véhicules sans cotes complètes dans le catalogue** : utiliser un profil de simulation documenté par catégorie (`1B`/`5`) lorsque des champs constructeur sont encore « À préciser », en l’indiquant explicitement comme profil provisoire de simulation.

## Impact

- Backend Python : `backend/intracore/digital_twin_routes.py`, `backend/intracore/simulation_sessions.py`, nouveau module ou fonctions dédiées de pilotage simulé, tests `pytest` correspondants.
- Frontend Rust : `frontend/src/transport.rs`, `frontend/src/desktop/network.rs`, `frontend/src/desktop/twin_panel.rs`, `frontend/src/desktop/supervision_monitor.rs`, `frontend/src/desktop/view.rs`, `frontend/src/desktop.rs`, nouveau modèle de commandes client si nécessaire, tests `cargo test`.
- Documentation et contrats : `contracts/README.md`, `README.md`, et rebuild du bundle autonome Windows après implémentation.
