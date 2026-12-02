# pallet-packing Specification

## Purpose
Placer les unités d’une commande sur un support 3D de dimensions et de charge configurables.

## Requirements

### Requirement: Place orthogonal supported boxes within the pallet
Le moteur SHALL placer les unités dans la hauteur, la superficie et la charge totale maximales. Il SHALL respecter les rotations autorisées, l’absence d’intersection et l’appui complet de chaque boîte. Une entrée identique SHALL produire la même disposition.

#### Scenario: Empilement sur une base remplie
- **GIVEN** trois colis cubiques de 0,5 m de côté et une palette de 1 m par 0,5 m avec une hauteur libre de 1 m
- **WHEN** la charge et les orientations permettent les trois unités
- **THEN** deux unités occupent la base et la troisième le niveau supérieur.

### Requirement: Report unplaced units explicitly
Le moteur SHALL identifier toutes les unités qu’il n’a pas placées.

#### Scenario: Colis trop grand
- **GIVEN** une unité qui dépasse la palette dans toutes ses rotations permises
- **WHEN** le placement est demandé
- **THEN** cette unité est signalée comme non placée.
