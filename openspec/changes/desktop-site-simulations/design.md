# Design

## Context

Voir `proposal.md` pour le problème et le périmètre. Actuellement :
- `backend/intracore/digital_twin_routes.py` expose `GET /api/v1/simulation-demo` et `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation` (qui attend un corps complet `TwinParameters`).
- `backend/intracore/simulation_sessions.py` expose `POST/GET/DELETE /api/v1/sites/{site_id}/simulation`, `POST /step` et `GET /supervision`.
- Côté Rust, `frontend/src/desktop/twin_panel.rs` ne consomme que `BackendCommand::SimulateDemo`, et `frontend/src/desktop/supervision_monitor.rs` ne fait qu’interroger périodiquement `GET /supervision`.
- En mode autonome Windows (`IntraCore.exe`), le backend embarqué écoute sur un port aléatoire `127.0.0.1:0` connu uniquement du processus Rust, ce qui empêche un script externe d’alimenter la supervision.

## Goals / Non-Goals

**Goals:**
- Garder 100 % des règles métier (dérivation des paramètres de jumeau numérique, profils cinématiques provisoires, génération des consignes de mouvement dans les allées) dans le backend Python.
- Garder le frontend Rust mince : affichage, sélecteurs, appels REST asynchrones sur le thread Tokio (`network.rs`) et protection par numéros de séquence (`u64`) contre les courses lors d’un changement de site.
- Réutiliser intégralement `run_twin`, `SimulationSessions`, `TrafficController`, `TwinPanel` et la vue de supervision existante.

**Non-Goals:**
- Remplacer ou casser les contrats REST existants.
- Ajouter de la persistance pour les sessions de simulation (elles restent en mémoire dans `SimulationSessions`).
- Simuler un entrepôt multi-commandes simultané dans `TwinReplay` (une commande par rejeu).

## Decisions

### 1. Endpoint backend de simulation par défaut d’une commande de site
- **Choix** : ajouter `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation/default` dans `backend/intracore/digital_twin_routes.py` (déléguant la dérivation de `TwinParameters` à un module dédié `backend/intracore/simulation_defaults.py`).
- **Dérivation déterministe** :
  - Zones : première zone `receiving`, première zone `wrapping`, première zone `dispatch` du `SiteLayout` (sinon HTTP `409` explicite).
  - Allées : toutes les allées `internal` triées par identifiant (`SerpentineConfig(order=..., first_forward=True)`), point de départ `start_1b` sur l’axe de la première allée interne (`start.x_m + 0.5, start.y_m`).
  - Arrivages (`arrivals`) : pour chaque SKU demandé par la commande qui n’a ni palette N0 ni palette en réserve mais possède une palette en réception et une travée affectée avec un niveau `reserve` libre et compatible, associer cette palette à la première réserve libre. Cela permet de rejouer le cycle complet 6 phases sans configuration manuelle.
  - Gabarit palette et bras simulé : paramètres provisoires de simulation documentés en unités SI (`Deck(1.2, 0.8, 1.4, 500.0)`, bras portée 3,0 m / 10 kg, vitesses 1,1 et 1,2 m/s, durées 4 000 / 1 500 / 5 000 ms).
- **Alternative écartée** : construire `TwinParameters` côté Rust. Écartée car elle violerait la règle d’architecture interdisant de dupliquer la logique métier dans le frontend.

### 2. Endpoints backend de pilotage simulé de la flotte
- **Choix** : ajouter sous `/api/v1/sites/{site_id}/simulation/autopilot` :
  - `POST /start` (`step_ms` optionnel, défaut `250`, borné par `StepMilliseconds`) : ouvre une session `traffic_enabled=True` dans `SimulationSessions` si aucune session n’est active (HTTP `409` sinon), en construisant les `VehicleKinematics` depuis le catalogue des véhicules ou, pour les cotes « À préciser », depuis des profils provisoires de simulation documentés par catégorie (`1B` et `5`) dans `simulation_defaults.py`, et initialise l’état de patrouille (directions par véhicule). Retourne `FleetSupervision`.
  - `POST /step` (`session_id` requis) : vérifie que la session correspond, calcule les `MotionCommand` déterministes (va-et-vient des `1B` sur leurs allées internes et des `5` sur l’axe principal/réception dans les limites du site) et délègue à l’avancement normal de `SimulationSessions` (collision + réservations + priorité 5/1B). Retourne `FleetSupervision`.
  - Arrêt : réutilise directement `DELETE /api/v1/sites/{site_id}/simulation?session_id=...`.
- **Alternative écartée** : faire tourner une boucle `asyncio.create_task` infinie dans le backend. Écartée car le pas-à-pas piloté par le client garantit le déterminisme, évite les tâches orphelines si la fenêtre se ferme, et permet naturellement Pause / Pas suivant / Lecture depuis le bureau.

### 3. Interfaces Rust (`frontend/src/`)
- Nouveau module `frontend/src/orders.rs` : modèles Serde minimaux (`SiteOrders`, `StoreOrder`, `OrderLine`) alignés sur `contracts/README.md`.
- `WarehouseClient` (`transport.rs`) :
  - `fetch_orders(site_id) -> Result<SiteOrders, String>`
  - `simulate_site_order(site_id, order_id) -> Result<TwinReplay, String>` (`POST .../simulation/default`, timeout adapté ex. 15 s pour les grands sites)
  - `start_autopilot(site_id, step_ms) -> Result<FleetTelemetry, String>`
  - `step_autopilot(site_id, session_id) -> Result<FleetTelemetry, String>`
  - `stop_simulation(site_id, session_id) -> Result<(), String>`
- `TwinPanel` (`desktop/twin_panel.rs`) :
  - Conserve le `site_id` courant, la liste des commandes chargées, la sélection (`Demo` ou `SiteOrder(order_id)`), et un numéro de séquence `u64` pour ignorer toute réponse périmée.
  - Charge automatiquement `GET /orders` à l’ouverture ou au changement de site en mode `Source::Backend`.
- `SupervisionMonitor` (`desktop/supervision_monitor.rs`) :
  - Ajoute les états de pilotage (`playing: bool`, `owned_session: Option<String>`, verrou anti-concurrence `command_in_flight`).
  - Expose les actions UI dans `view.rs` lorsque la supervision est active : **Démarrer les robots** (si `frame` est `None`), **Lecture / Pause**, **Pas suivant** et **Arrêter la session**.
  - Si une session externe est observée (`session_id` ≠ `owned_session`), affiche un libellé « Session externe » et laisse uniquement l’observation (plus un bouton explicite d’arrêt si l’utilisateur veut reprendre la main).

## Configuration Parameters

- `step_ms` : pas de simulation en millisecondes (défaut `250`, strictement positif, validé par `StepMilliseconds`).
- Cotes provisoires de simulation `1B` / `5` et bras robotisé : centralisées dans `backend/intracore/simulation_defaults.py` en unités SI explicites et documentées comme paramètres de simulation.
- Timeout HTTP dédié aux simulations de commandes côté Rust : `15 s` pour couvrir les grands entrepôts (ex. `test-grand`) sans bloquer le thread de rendu.

## Risks / Trade-offs

- **Grand site (`test-grand`) et temps de calcul de `run_twin`** → `run_twin` s’exécute déjà via `asyncio.to_thread` côté Python et hors thread de rendu côté Rust ; un spinner clair reste affiché pendant le calcul et le timeout HTTP dédié (15 s) évite les faux échecs.
- **Changement de site pendant une requête en vol** → Numéros de séquence (`sequence: u64`) sur les chargements de commandes, rejeux et pas de supervision pour écarter toute réponse obsolète.
- **Risque de collision sur site incomplet ou géométrie serrée** → Le moteur `TrafficController` bloque proprement tout mouvement invalide, conserve la pose précédente et remonte l’alerte rouge dans le panneau de supervision sans planter la session.
