# Proposal

## Why

Le graphe métrique relie les voies sans choisir de sens. Les chariots 1B doivent parcourir les allées de stockage en serpent, avec alternance du sens et sans contresens sur ces allées.

## What Changes

- Attribuer une direction à chacune des allées internes d’après un ordre de visite et un premier sens configurés.
- Rechercher un parcours continu qui traverse successivement les allées et utilise les axes principaux pour les transitions.
- Exposer le contrôle de sens comme filtre du graphe. Reporter la circulation 5, les déplacements latéraux et les contrôles de trafic aux changements prévus.

## Capabilities

### New Capabilities

- `serpentine-navigation` calcule et applique le parcours en serpent des chariots 1B.

### Modified Capabilities

## Impact

- Ajoute une politique Python au-dessus du graphe des allées. L’ordre, le premier sens et le côté de voie sont des entrées explicites pour chaque parcours.
