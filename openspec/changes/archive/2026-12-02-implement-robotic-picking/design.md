## Context

Simuler le prélèvement d’une unité au N0 d’une commande magasin et garder le stock cohérent.

## Goals / Non-Goals

Valider la référence, la portée et la charge, puis enregistrer une unité et décompter la palette en une seule écriture. La pose du chariot et la vérification d’encombrement sont ajoutées par la coordination mobile.

## Decisions

- POST et GET /api/v1/sites/{site_id}/orders/{order_id}/picks utilisent le journal des prélèvements du même fichier que les palettes. POST reçoit pick_id, vehicle_id, bay_id, model, source et destination dans le repère du véhicule.
- Produire les configurations de prise et de dépôt par cinématique inverse. Refuser un véhicule hors site ou hors catégorie 1B, un N0 vide, une ligne déjà servie, un article trop lourd ou une cible hors portée.
- Le dernier prélèvement retire la palette vide du N0. La palette reste dans l’inventaire avec zéro unité. Le même identifiant et la même demande peuvent être rejoués sans retirer une deuxième unité.

## Risks / Trade-offs

Les données et les opérations restent locales.
