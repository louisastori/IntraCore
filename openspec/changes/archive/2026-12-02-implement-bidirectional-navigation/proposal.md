# Proposal

## Why

Les chariots 5 doivent pouvoir rejoindre un point de manutention dans les deux sens, y compris si plusieurs voies offrent des accès possibles.

## What Changes

- Rechercher un chemin de moindre distance parmi plusieurs nœuds de destination.
- Conserver les arcs bidirectionnels et permettre au moteur de trafic d’exclure des allées ou des arcs.
- Reporter les changements de voie, les enveloppes et les conflits dynamiques à leurs étapes respectives.

## Capabilities

### New Capabilities

- `bidirectional-navigation` recherche un trajet métrique pour un chariot 5.

### Modified Capabilities

## Impact

- Réutilise les arcs et le calcul de chemin du graphe. Fournit une route sélectionnée à la future simulation.
