# Proposal

## Why

Une demande de circulation 5 doit passer avant une demande 1B concurrente lorsque les deux mouvements sont admissibles.

## What Changes

- Donner l’ordre d’examen aux 5, avec un départage déterministe à catégorie égale.
- Écarter toute demande accompagnée d’un contact détecté et conserver les engagements déjà pris.

## Capabilities

### New Capabilities

- `forklift-priority` arbitre les demandes des véhicules 5 et 1B.

### Modified Capabilities

## Impact

- Consomme les enveloppes réservables et les résultats de collision. Produit une décision et les blocages utiles à la régulation.
