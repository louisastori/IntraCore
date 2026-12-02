# deadlock-management Specification

## Purpose

Analyser les attentes circulaires et libérer des réservations futures sans modifier les emprises en cours.

## Requirements

### Requirement: Detect circular vehicle waits
Le moteur SHALL retourner les groupes de véhicules qui se bloquent mutuellement. Un enchaînement sans cycle SHALL être ignoré.

#### Scenario: Trois véhicules attendent en cercle
- **GIVEN** A attend B, B attend C et C attend A
- **WHEN** les blocages sont analysés
- **THEN** un seul groupe contient A, B et C.

### Requirement: Yield only future reservations
La politique SHALL préserver les engagements en cours et choisir un 1B avant un 5 quand les deux peuvent libérer un engagement futur.

#### Scenario: Reprise par replanification
- **GIVEN** un cycle entre un 1B et un 5 avec une réservation future de part et d’autre
- **WHEN** la reprise est préparée
- **THEN** seule la réservation future du 1B est libérée et le groupe est signalé.
