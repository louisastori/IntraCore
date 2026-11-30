# Proposal

## Why

IntraCore a besoin d’un socle commun pour développer la simulation d’entrepôts multisites et l’orchestration de flotte par changements indépendants. Deux applications exécutables et vérifiables sous Windows permettront de valider les frontières de l’architecture dès le premier changement.

## What Changes

- Créer le monorepo Git avec `backend/`, `frontend/`, `contracts/`, `configuration/`, `docs/`, `scripts/` et `.github/workflows/`, en intégrant les fichiers OpenSpec existants.
- Rendre le backend Python exécutable localement avec un endpoint `GET /health`.
- Rendre le frontend Rust exécutable localement avec une fenêtre native minimale qui s’ouvre indépendamment du backend.
- Préparer les emplacements pour les contrats d’échange, les configurations métier et les tests automatisés des deux projets.
- Documenter dans le README les prérequis Windows, l’installation reproductible, le lancement, les tests, le formatage, l’analyse statique et les limites du socle.

## Capabilities

### New Capabilities

- `backend-health` — démarrage local du backend et disponibilité de son endpoint de santé.
- `desktop-launch` — ouverture et fermeture de la fenêtre native, avec ou sans backend en cours d’exécution.
- `developer-bootstrap` — installation reproductible, frontières du monorepo et vérifications initiales sous Windows.

### Modified Capabilities

## Impact

- Aucun changement OpenSpec antérieur n’est requis. Le dossier de travail contient les maquettes Stitch et les fichiers de préparation OpenSpec. Les applications et le dépôt Git seront créés après la revue.
- Les dépendances à valider comprennent Python et uv, FastAPI, Pydantic et Uvicorn, les outils de test et de qualité Python, ainsi que Rust stable et egui/eframe. Le design précise les dépendances nécessaires au socle.
- Le premier contrat HTTP se limite à la santé du processus. Le canal WebSocket et les échanges métier relèvent de `implement-api-communication`. `setup-testing-infrastructure` prolongera les vérifications locales par une infrastructure de tests et de qualité.

## Hors périmètre

- Génération d’entrepôts, navigation et physique des véhicules, simulation du bras, inventaire et palettisation.
- Interfaces graphiques finales et intégration des maquettes Stitch.
- Communication avec du matériel réel et commandes d’actionnement.

## Décisions à valider pendant la revue

- Python 3.12 comme version de référence, uv et ses fichiers de verrouillage, Rust stable et egui/eframe pour la fenêtre native.
- Le contrat de santé proposé et l’écoute locale sur `127.0.0.1:8000`.
- Le report de Tokio, Serde et Reqwest comme dépendances directes jusqu’à la conception des échanges frontend-backend. Les versions exactes seront fixées lors de l’implémentation et validées sous Windows.
