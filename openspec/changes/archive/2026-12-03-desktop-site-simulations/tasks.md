# Tasks

## 1. Backend : simulation de commande de site par défaut

- [x] 1.1 Écrire les tests `pytest` dans `backend/tests/test_digital_twin.py` couvrant `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation/default` : commande servie (incluant réapprovisionnement et arrivages en réception), commande bloquée par rupture (`blocked` renseigné, `dispatched_orders == 0`), site ou commande introuvable (`404`), site incomplet ou commande dépassant 256 unités (`409`), et préservation des fichiers du site.
- [x] 1.2 Implémenter `backend/intracore/simulation_defaults.py` (dérivation déterministe des `TwinParameters` à partir du plan, des allées, de l’inventaire et de la commande) et exposer `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation/default` dans `backend/intracore/digital_twin_routes.py`. Vérifier `cd backend; uv run --locked pytest tests/test_digital_twin.py`.
- [x] 1.3 Documenter la nouvelle route dans `contracts/README.md` (section Simulation de commande v1).

## 2. Backend : pilotage simulé de la flotte par site

- [x] 2.1 Écrire les tests `pytest` dans `backend/tests/test_fleet_supervision.py` couvrant `POST /api/v1/sites/{site_id}/simulation/autopilot/start` et `POST /api/v1/sites/{site_id}/simulation/autopilot/step` : ouverture avec `traffic_enabled=True`, avancement effectif des chariots 1B et 5 avec réservations, respect des obstacles/limites, refus `409` si une session est déjà active ou si le site n’a aucun véhicule, fermeture propre via `DELETE /simulation`, et aucune écriture sur disque.
- [x] 2.2 Implémenter la dérivation des profils cinématiques provisoires et des consignes de patrouille dans `backend/intracore/simulation_defaults.py`, raccorder les endpoints `/autopilot/start` et `/autopilot/step` dans `backend/intracore/simulation_sessions.py`, puis vérifier `cd backend; uv run --locked pytest tests/test_fleet_supervision.py`, `uv run --locked ruff format --check .`, `uv run --locked ruff check .` et `uv run --locked mypy --strict intracore tests`.
- [x] 2.3 Documenter les routes `/simulation/autopilot/start` et `/simulation/autopilot/step` dans `contracts/README.md`.

## 3. Bureau Rust : sélection et rejeu d’une commande du site

- [x] 3.1 Ajouter les tests unitaires Rust (`frontend/src/orders.rs` et `frontend/src/desktop/twin_panel.rs`) vérifiant la désérialisation de `SiteOrders`, le basculement entre **Démonstration embarquée** et une commande du site sélectionné, et le rejet des réponses périmées après changement de site ou de sélection.
- [x] 3.2 Ajouter `fetch_orders` et `simulate_site_order` (timeout dédié 15 s) dans `frontend/src/transport.rs`, les commandes/événements asynchrones dans `frontend/src/desktop/network.rs`, et le sélecteur de commande dans `frontend/src/desktop/twin_panel.rs` + `frontend/src/desktop.rs`. Vérifier `cd frontend; cargo test --locked`.

## 4. Bureau Rust : contrôle des mouvements de robots dans la supervision

- [x] 4.1 Ajouter les tests unitaires Rust dans `frontend/src/desktop/supervision_monitor.rs` vérifiant le cycle démarrer → lecture/pause → pas suivant → arrêter, le mode observation seule face à une session externe déjà ouverte, et le rejet des réponses d’un ancien site.
- [x] 4.2 Ajouter `start_autopilot`, `step_autopilot` et `stop_simulation` dans `frontend/src/transport.rs` et `frontend/src/desktop/network.rs`, puis exposer les boutons **Démarrer les robots**, **Lecture / Pause**, **Pas suivant** et **Arrêter la session** dans `frontend/src/desktop/view.rs` et `frontend/src/desktop.rs`. Vérifier `cd frontend; cargo test --locked`, `cargo fmt --all -- --check` et `cargo clippy --locked --all-targets -- -D warnings`.

## 5. Intégration, documentation utilisateur et validation finale

- [x] 5.1 Mettre à jour `README.md` et `docs/environnements-test.md` pour décrire le rejeu de commandes par site et le pilotage direct des robots depuis le bureau.
- [x] 5.2 Exécuter la validation complète : `cd backend; uv run --locked pytest`, `uv run --locked ruff check .`, `uv run --locked mypy --strict intracore tests`, `cd frontend; cargo test --locked`, `cargo clippy --locked --all-targets -- -D warnings`, et `openspec validate desktop-site-simulations --strict`.
- [x] 5.3 Reconstruire la distribution autonome Windows (`./scripts/build-windows.ps1`), régénérer `dist/IntraCore-Environnements-Test` (`generer --remplacer`) et vérifier visuellement dans `IntraCore.exe` le plan, le rejeu d’une commande de `test-mini`/`test-stock` et le mouvement temps réel des robots 1B/5 dans **Superviser la simulation** (distribution et environnement régénérés ; clôture visuelle validée par l’utilisateur avant archivage).

## Workflow follow-up

- Soumettre les résultats et demander l’accord de l’utilisateur avant d’archiver le changement avec `$openspec-archive-change`.
- Créer un commit Git propre au changement une fois l’archivage validé.
