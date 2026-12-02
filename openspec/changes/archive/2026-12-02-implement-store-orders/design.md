## Context

Enregistrer les demandes des magasins par site et les lignes d’articles à préparer.

## Goals / Non-Goals

Créer et consulter des commandes versionnées. La progression du prélèvement et de l’expédition est ajoutée dans les étapes qui exécutent ces opérations.

## Decisions

- GET et POST /api/v1/sites/{site_id}/orders et GET /orders/{order_id} exposent les commandes du site.
- Chaque commande a un identifiant unique dans le site, un magasin et au moins une ligne de SKU connu et quantité entière. Un SKU figure une seule fois.
- Écriture atomique par site. Les commandes restent immuables pour permettre de leur référencer des prélèvements.

## Risks / Trade-offs

Les données et les opérations restent locales.
