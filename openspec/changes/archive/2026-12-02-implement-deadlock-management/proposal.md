# Proposal

## Why

Une attente circulaire peut maintenir tous les véhicules concernés à l’arrêt même lorsque certaines réservations futures peuvent être révisées.

## What Changes

- Détecter les composantes d’attente cycliques.
- Libérer, si possible, les réservations futures d’un véhicule par cycle. Préserver les engagements en cours et retourner les groupes à replanifier.

## Capabilities

### New Capabilities

- `deadlock-management` détecte des cycles d’attente et prépare une reprise.

### Modified Capabilities

## Impact

- Consomme les motifs des décisions de trafic et le registre d’occupation simulée.
