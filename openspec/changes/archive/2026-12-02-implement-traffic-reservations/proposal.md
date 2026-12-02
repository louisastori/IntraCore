# Proposal

## Why

Les chariots simulés doivent annoncer l’espace dont ils auront besoin avant de l’occuper.

## What Changes

- Enregistrer les enveloppes prévues pour un véhicule et une durée de simulation.
- Refuser les engagements incompatibles et remplacer un trajet en une seule opération.
- Libérer les engagements expirés avec le temps de simulation.

## Capabilities

### New Capabilities

- `traffic-reservations` conserve et arbitre les demandes d’espace par site.

### Modified Capabilities

## Impact

- Réutilise les polygones d’enveloppe et la détection des contacts. La priorité par catégorie sera intégrée séparément.
