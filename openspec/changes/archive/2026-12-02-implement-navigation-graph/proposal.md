# Proposal

## Why

Les allées enregistrées donnent les emprises et les contacts. Les moteurs de navigation ont besoin d’un graphe métrique pour relier leurs extrémités, leurs voies et leurs jonctions.

## What Changes

- Construire un graphe à partir des deux voies de chaque allée et de leurs jonctions.
- Relier les traversées et les débouchés quand le lien géométrique reste dans les couloirs. Raccorder les axes colinéaires qui partagent une extrémité.
- Exposer une recherche déterministe du chemin de moindre distance et une possibilité de filtrer les arcs.
- Reporter les sens réservés aux 1B ou aux 5, les changements de voie et les contrôles d’enveloppe à leurs changements respectifs.

## Capabilities

### New Capabilities

- `navigation-graph` transforme un réseau en graphe de navigation métrique.

### Modified Capabilities

## Impact

- Ajoute un moteur Python autonome à partir du contrat des allées. L’horloge et les politiques de circulation seront les consommateurs de ce graphe.
