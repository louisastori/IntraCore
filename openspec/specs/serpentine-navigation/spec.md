# serpentine-navigation Specification

## Purpose

Déterminer les directions et le parcours de visite des allées internes pour les chariots 1B simulés.

## Requirements

### Requirement: Alternate and enforce internal aisle directions
La politique 1B SHALL affecter des sens alternés aux allées internes ordonnées. Les deux voies d’une même allée SHALL respecter le même sens. Une configuration dont les identifiants sont dupliqués, absents ou ne couvrent pas les allées internes SHALL être rejetée.

#### Scenario: Trois allées internes
- **GIVEN** trois allées internes ordonnées et un premier sens positif
- **WHEN** la politique est construite
- **THEN** les directions sont positive, négative et positive. Les arcs en sens inverse sont refusés sur les deux voies.

### Requirement: Traverse aisles in sequence or return no route
Le moteur SHALL construire une route continue qui traverse chaque allée dans son sens et utilise les axes principaux pour les transitions. Il SHALL retourner une absence de route quand deux passages ne peuvent pas être reliés.

#### Scenario: Deux axes principaux et un serpent complet
- **GIVEN** trois allées parallèles reliées aux mêmes axes principaux aux extrémités
- **WHEN** le parcours est calculé
- **THEN** il traverse les trois allées dans l’ordre prévu avec des transitions sur des côtés alternés.
- **WHEN** une liaison nécessaire disparaît
- **THEN** le moteur retourne une absence de route.
