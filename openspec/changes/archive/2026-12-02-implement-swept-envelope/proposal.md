# Proposal

## Why

Une empreinte instantanée peut manquer un obstacle franchi entre deux poses. Les contrôles de trafic ont besoin d’une emprise conservative sur la durée du mouvement.

## What Changes

- Calculer une enveloppe par segment d’un chemin de poses orientées.
- Inclure la translation, la rotation, les porte-à-faux et la marge saisie.
- Exposer des polygones convexes et leurs bornes pour les futurs calculs de collision.

## Capabilities

### New Capabilities

- `swept-envelope` représente l’espace balayé par un véhicule simulé.

### Modified Capabilities

## Impact

- Réutilise les empreintes du moteur cinématique. Ajoute une primitive géométrique autonome.
