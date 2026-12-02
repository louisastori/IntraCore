## Context

Affecter des références par travée dans une allée et suivre le niveau réellement occupé par chaque palette.

## Goals / Non-Goals

Ajouter l’affectation d’une travée, le placement et le retrait. Le stockage utilise les emplacements du plan généré et empêche la disparition d’une travée affectée.

## Decisions

- GET /api/v1/sites/{site_id}/stock expose les emplacements avec rôle, affectation et occupation.
- PUT /stock/bays/{bay_id} affecte un SKU connu à une travée. Une nouvelle affectation est possible si la travée est vide. PUT /stock/pallets/{pallet_id} place, déplace ou ramène la palette en réception. Ces opérations exigent un chariot 5 déclaré sur le site.
- Chaque niveau contient au plus une palette. L’enveloppe doit tenir à l’horizontale (rotation de 90° autorisée) et entre ce niveau et le niveau suivant ou le plafond. Affectations, mouvements et quantités partagent le document des palettes.

## Risks / Trade-offs

Les données et les opérations restent locales.
