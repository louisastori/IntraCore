# navigation-graph Specification

## Purpose

Construire des routes de référence à partir des voies et des jonctions géométriques du réseau d’allées.

## Requirements

### Requirement: Build stable metric links for lanes
Le moteur SHALL construire des arcs dans les deux sens le long des axes centraux des voies et identifier les nœuds par leur voie et leur position. Les arcs SHALL conserver leurs points et leur longueur en mètres.

#### Scenario: Une allée à deux voies
- **GIVEN** une allée sans intersection et longue de 7 m
- **WHEN** le graphe est construit
- **THEN** il contient quatre nœuds et chaque voie contient deux arcs de 7 m.

### Requirement: Connect only geometrically joined routes
Le moteur SHALL raccorder les jonctions orthogonales et les bouts colinéaires partagés. Chaque segment de liaison SHALL rester dans l’union des emprises des allées concernées.

#### Scenario: Couloir débouchant sur un axe principal
- **GIVEN** un couloir perpendiculaire dont le bord touche celui d’un axe principal
- **WHEN** les voies compatibles sont reliées
- **THEN** un chemin peut rejoindre l’axe principal depuis ce couloir.
- **WHEN** le couloir est écarté de cet axe de telle sorte que les emprises ne se touchent plus
- **THEN** le chemin entre le couloir et l’axe est absent.

### Requirement: Find a deterministic minimum-distance route
Le moteur SHALL retourner une route de moindre distance et SHALL respecter un filtre d’arcs fourni par le consommateur.

#### Scenario: Sens d’un arc désactivé
- **GIVEN** deux extrémités d’une voie isolée
- **WHEN** le filtre retire le seul arc allant de la première vers la seconde
- **THEN** la première ne peut plus atteindre la seconde et l’arc inverse reste accessible.
