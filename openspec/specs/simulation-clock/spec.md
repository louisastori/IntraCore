# simulation-clock Specification

## Purpose

Avancer des véhicules simulés à une cadence déterministe dans une session de site isolée des fichiers de configuration.

## Requirements

### Requirement: Advance time and poses atomically
Le moteur SHALL calculer les poses d’un pas avec la cinématique configurée. Le temps simulé SHALL avancer du nombre de millisecondes déclaré. Une commande invalide SHALL préserver la session précédente.

#### Scenario: Deux pas du même scénario
- **GIVEN** une session et le même ordre de commandes à vitesse constante
- **WHEN** les commandes sont appliquées avec des pas de même durée
- **THEN** les numéros de pas, temps et poses concordent sur deux exécutions.

### Requirement: Scope and version simulation sessions
Le backend SHALL limiter la session à son site et refuser un pas portant un identifiant ou un numéro obsolète. Il SHALL conserver les données enregistrées quand une session avance ou se ferme.

#### Scenario: Pas réessayé après sa réussite
- **GIVEN** une session a déjà appliqué une commande pour le pas courant
- **WHEN** un client réessaie en envoyant le numéro précédent
- **THEN** le backend retourne HTTP `409` et garde le dernier état.
