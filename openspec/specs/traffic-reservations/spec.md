# traffic-reservations Specification

## Purpose

Maintenir les engagements temporaires d’occupation pour les véhicules d’un site simulé.

## Requirements

### Requirement: Reserve space and time atomically
Le moteur SHALL accepter une demande si aucune autre réservation ne recouvre à la fois son temps et son emprise. Un remplacement en conflit SHALL préserver l’ancien trajet.

#### Scenario: Nouveau trajet bloqué
- **GIVEN** deux véhicules ont des engagements valides
- **WHEN** le premier propose un trajet qui recouvre le second durant la même fenêtre
- **THEN** la demande signale le second et l’ancien trajet du premier reste réservé.

### Requirement: Release simulations windows on expiry
Le registre SHALL expirer les fenêtres finies quand le temps simulé augmente et SHALL prendre en charge une libération volontaire.

#### Scenario: Deux fenêtres contiguës
- **GIVEN** une réservation finit à 200 ms
- **WHEN** une autre commence à 200 ms sur la même surface
- **THEN** les deux fenêtres sont compatibles, puis la première expire à 200 ms.
