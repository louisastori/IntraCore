# forklift-priority Specification

## Purpose

Attribuer les réservations concurrentes aux véhicules selon leur catégorie et les contrôles de collision simulée.

## Requirements

### Requirement: Prefer admissible category five requests
Le moteur SHALL traiter les demandes 5 admissibles avant les demandes 1B concurrentes.

#### Scenario: Deux demandes sur une zone libre
- **GIVEN** un 5 et un 1B demandent la même emprise libre au même instant
- **WHEN** les deux propositions sont admissibles
- **THEN** le 5 obtient la réservation et le 1B reçoit son identifiant comme blocage.

### Requirement: Preserve collision decisions and existing reservations
Une demande présentant un contact détecté SHALL être refusée. La priorité SHALL préserver les engagements en cours des autres véhicules.

#### Scenario: Demande 5 en collision
- **GIVEN** un 5 présente un contact détecté et un 1B présente une demande admissible
- **WHEN** l’arbitrage a lieu
- **THEN** le 5 est refusé pour collision et le 1B peut réserver si son emprise reste libre.
