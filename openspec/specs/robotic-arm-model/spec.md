# robotic-arm-model Specification

## Purpose
Décrire la géométrie tridimensionnelle d’un bras de simulation monté sur un chariot 1B.

## Requirements

### Requirement: Describe configurable arm geometry in three dimensions
Le modèle SHALL définir un montage XYZ dans le repère du chariot, les deux segments, leurs rayons, leurs limites articulaires et leur charge maximale simulée. Il SHALL exposer ses segments en coordonnées métriques à angles nuls pour visualiser le repère de référence.

#### Scenario: Montage décalé
- **GIVEN** un montage à (0,2 m, 0,1 m, 0,8 m) et deux segments de 0,6 m et 0,4 m
- **WHEN** la géométrie de référence est évaluée
- **THEN** les segments restent à 0,8 m de hauteur et l’extrémité atteint (1,2 m, 0,1 m, 0,8 m).

### Requirement: Validate articulation parameters
Le modèle SHALL rejeter les rayons, longueurs et charges non positifs, les limites désordonnées et les positions en dehors des limites fournies.

#### Scenario: Coude hors limites
- **GIVEN** un coude limité entre -1 et 1 radian
- **WHEN** l’état articulaire demande 1,2 radian
- **THEN** le modèle refuse cet état.
