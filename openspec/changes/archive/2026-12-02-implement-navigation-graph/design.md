# Design

## Context

Le réseau d’allées v1 fournit les emprises des voies, les axes et les jonctions. Une jonction peut être un segment de bord ou un rectangle commun.

## Goals / Non-Goals

**Objectifs.** Produire un graphe métrique reproductible, conserver les identifiants des voies et calculer un chemin filtrable.

**Hors périmètre.** Déduire un sens de circulation, faire rouler un véhicule, tester son gabarit et arrondir les angles de trajectoire.

## Decisions

- Utiliser la ligne centrale de chaque voie. Créer un nœud à chaque extrémité et à chaque point de connexion. Découper la ligne centrale en arcs et conserver les deux sens dans le graphe de base.
- Pour chaque paire de voies d’une jonction orthogonale, calculer l’intersection des axes prolongés et la projection sur chaque voie. Tester la couverture des segments entre les projections et l’intersection dans l’union des deux emprises d’allées. Ajouter le lien seulement quand ces segments restent dans les emprises. Raccorder les paires de voies du même côté à une extrémité colinéaire partagée.
- Identifier les nœuds par la voie et la coordonnée longitudinale canonique. Les liens conservent leurs points et leur longueur. Un lien entre des nœuds géométriquement confondus peut avoir une longueur nulle.
- Fournir Dijkstra avec poids de distance, ordre stable des arcs et filtre facultatif. Retourner une route vide au même nœud et un résultat absent si aucune route n’est possible.

## Risks / Trade-offs

- L’union des emprises suffit pour une connexion topologique. Un futur chemin de véhicule utilisera les contrôles de braquage, de gabarit et de trafic.
