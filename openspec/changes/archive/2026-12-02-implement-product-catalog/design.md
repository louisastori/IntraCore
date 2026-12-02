## Context

Associer des dimensions et une masse unitaires à chaque référence d’article utilisée par le stock et la préparation.

## Goals / Non-Goals

Ajouter un référentiel partagé entre sites. L’inventaire et la saisie bureau sont traités dans les changements qui consomment ce référentiel.

## Decisions

- GET /api/v1/products trie les SKU. GET et PUT /api/v1/products/{sku} traitent une référence exacte.
- Les dimensions sont en mètres, la masse en kilogrammes. L’orientation vaut upright ou any. La charge maximale au-dessus est facultative.
- products-v1.json est remplacé atomiquement sous verrou. Le catalogue commence vide.

## Risks / Trade-offs

Les données et les opérations restent locales.
