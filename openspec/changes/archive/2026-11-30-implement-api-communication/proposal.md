# Proposal

## Why

Le bureau doit lire l’état du backend au démarrage et recevoir les mises à jour de la simulation. Le contrat d’instantané v1 permet d’ajouter les deux transports.

## What Changes

- Exposer un instantané en lecture sur `GET /api/v1/snapshot`.
- Exposer un WebSocket sur `/api/v1/snapshot/stream` pour l’état courant et les nouvelles observations.
- Ajouter un client asynchrone Rust qui décode les deux flux avec les types communs.

## Capabilities

### New Capabilities

- `warehouse-state-transport` — lecture REST et abonnement WebSocket à l’état courant.

### Modified Capabilities

## Impact

- Dépend de `warehouse-state` et préserve le contrat de santé du backend.
- Le backend reste accessible en local par défaut. Le bureau pourra utiliser le client lors de la création de son interface.

## Hors périmètre

- Écriture de données via le réseau, authentification distante et persistance.
- Éditeur de sites, simulation et rendu graphique.
