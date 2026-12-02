# Proposal

## Why

Une trajectoire de simulation doit pouvoir être vérifiée contre les autres véhicules et les emprises fixes du site avant arbitrage.

## What Changes

- Détecter les contacts entre enveloppes convexes sur des sous-pas synchronisés.
- Détecter les collisions avec les emprises d’obstacles, de filmage et de travées, ainsi que les sorties du bâtiment.
- Restituer les identifiants impliqués et l’indice du sous-pas. Reporter la réservation et l’arbitrage à leurs changements prévus.

## Capabilities

### New Capabilities

- `collision-detection` signale les collisions conservatrices dans la simulation.

### Modified Capabilities

## Impact

- Consomme les enveloppes du moteur de mouvement et les emprises du site. Fournit les événements aux futures décisions de trafic.
