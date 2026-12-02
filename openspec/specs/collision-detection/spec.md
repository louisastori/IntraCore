# collision-detection Specification

## Purpose

Identifier les contacts simulés avec les obstacles et entre des véhicules, ainsi que les sorties de la zone du site.

## Requirements

### Requirement: Detect collisions across synchronized swept segments
Le moteur SHALL tester les enveloppes convexes des véhicules pour chaque sous-pas commun et signaler les contacts avec les emprises fixes.

#### Scenario: Croisement entre deux poses
- **GIVEN** deux véhicules dont les poses finales sont séparées mais dont les enveloppes d’un même sous-pas se croisent
- **WHEN** la scène est vérifiée
- **THEN** un événement identifie les deux véhicules et ce sous-pas.

### Requirement: Distinguish polygon contacts and boundary violations
Le moteur SHALL exclure les rectangles englobants qui se recouvrent sans contact entre les polygones. Il SHALL signaler une enveloppe qui sort du bâtiment.

#### Scenario: Emprise hors site avec véhicule éloigné
- **GIVEN** un véhicule dépasse un bord du site et le deuxième véhicule reste distant
- **WHEN** le contrôle est effectué
- **THEN** seul un événement de sortie est produit.
