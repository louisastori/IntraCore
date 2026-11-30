# Tasks — implement-api-communication

## 1. Transport

- [x] 1.1 Écrire les tests REST, WebSocket et client Rust avant les adaptateurs. Exécuter les tests pour constater l’absence des points d’entrée et méthodes attendus.
- [x] 1.2 Implémenter le stockage local, la lecture et le flux FastAPI. Vérifier l’état vide, les deux abonnés et la lecture du nouvel état avec `uv run --locked pytest`.
- [x] 1.3 Implémenter le client asynchrone Rust. Vérifier le traitement REST et WebSocket sur le réseau local et le rejet d’une version incompatible avec `cargo test --locked`.

## 2. Validation

- [x] 2.1 Documenter les routes et dépendances. Vérifier le démarrage réel d’Uvicorn, les deux transports et le contrat de santé, puis les contrôles qualité Python et Rust et `openspec validate implement-api-communication --strict`.
