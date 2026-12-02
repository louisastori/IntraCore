# bidirectional-navigation Specification

## Purpose

Choisir un itinéraire de manutention de moindre distance pour un véhicule 5 qui peut circuler dans les deux sens.

## Requirements

### Requirement: Preserve both travel directions for category 5
Le moteur SHALL permettre un trajet entre les extrémités d’une voie dans chaque sens si cette voie reste disponible.

#### Scenario: Retour par la même voie
- **GIVEN** deux points sur une voie disponible
- **WHEN** la route aller et la route retour sont recherchées
- **THEN** les deux trajets existent et ont la même longueur.

### Requirement: Select an available destination by distance
Le moteur SHALL choisir la destination atteignable de moindre distance et respecter les fermetures et exclusions d’arcs.

#### Scenario: Accès proche indisponible
- **GIVEN** plusieurs accès possibles à un ordre de manutention
- **WHEN** l’allée de l’accès le plus proche est fermée
- **THEN** le moteur choisit le meilleur accès restant ou retourne une absence de trajet.
