# Proposal

## Why

Le bureau doit afficher la flotte simulée, les zones réservées et les alertes. Le backend doit appliquer les contrôles de trafic sur le même pas que celui affiché.

## What Changes

- Ajouter un mode de session avec contrôle de trafic. Une demande refusée laisse le véhicule immobile et fournit son motif.
- Exposer l’état de supervision du site avec le temps, les poses, les réservations, les chemins candidats et les alertes.
- Afficher les chariots 1B en jaune et les 5 en violet. Afficher les flèches, les réservations orange, les chemins pointillés, les enveloppes et les alertes.
- Reporter les emplacements de palette vides ou occupés au stockage.

## Capabilities

### New Capabilities

- `fleet-supervision` rend visible le trafic du site et ses décisions simulées.

### Modified Capabilities

## Impact

- Raccorde l’horloge, les enveloppes, les contacts, les réservations, les priorités et les blocages. La vue Rust utilise une lecture périodique asynchrone du site sélectionné.
