## Context

Rendre une palette de réserve accessible au niveau N0 lorsque le point de prélèvement est vide.

## Goals / Non-Goals

Identifier les N0 vides et affectés, afficher une palette de réserve admissible et transférer celle-ci en une opération de stock sous responsabilité d’un chariot 5.

## Decisions

- GET /api/v1/sites/{site_id}/replenishment retourne les demandes calculées sur le stock. POST /replenishment/{bay_id} valide le chariot 5 et applique la première demande admissible.
- Trier les candidats par même travée, hauteur, identifiant de travée et identifiant de palette. Filtrer selon le SKU et le gabarit du N0.
- Un N0 plein, une réserve incompatible ou un échec d’écriture conserve le stock. La demande peut réapparaître lorsque le N0 est vidé.

## Risks / Trade-offs

Les données et les opérations restent locales.
