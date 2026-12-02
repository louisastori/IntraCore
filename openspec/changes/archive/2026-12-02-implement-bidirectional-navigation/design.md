# Design

## Context

Le graphe métrique conserve les deux sens de chaque voie. La politique de serpent est réservée aux 1B.

## Goals / Non-Goals

**Objectifs.** Retourner la destination atteignable de moindre distance et conserver la possibilité de calculer le trajet inverse.

**Hors périmètre.** Conduire le véhicule, valider son gabarit et appliquer des priorités.

## Decisions

- Fournir un Dijkstra à destinations multiples dans le graphe. La première destination extraite à distance minimale détermine le résultat. Appliquer un ordre déterministe aux arcs et aux nœuds.
- Fournir une politique 5 qui garde les deux sens, ignore les accès inconnus et refuse les arcs qui touchent une allée déclarée fermée, avec un filtre d’arc additionnel facultatif.
- Conserver dans le résultat le départ, l’arrivée, les arcs et la distance. Renvoyer une absence de trajet pour un départ sans accès ou une destination inaccessible.

## Risks / Trade-offs

- Le choix par distance conserve les mêmes unités que le graphe. Les coûts de trafic et les contraintes de véhicule viendront avec la simulation.
