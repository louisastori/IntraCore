# warehouse-state Specification

## Purpose

Permettre au backend et au frontend de s’accorder sur un instantané versionné des sites et de la flotte, avec des unités et des références explicites.

## Requirements

### Requirement: Valid site dimensions
Un site SHALL posséder un identifiant technique, un nom non vide et trois dimensions en mètres strictement positives et finies.

#### Scenario: Dimensions physiques invalides
- **GIVEN** une définition de site avec un identifiant et un nom valides
- **WHEN** une dimension vaut zéro, est négative ou n’est pas finie
- **THEN** le backend rejette la définition.

### Requirement: Valid vehicle pose and category
Un véhicule SHALL référencer un site et un modèle par identifiant et déclarer une catégorie `1B` ou `5`. Sa pose SHALL contenir des coordonnées planes en mètres et un angle fini en radians.

#### Scenario: Flotte mixte dans un repère local
- **GIVEN** un site et deux véhicules de catégories différentes
- **WHEN** leurs poses finies et leurs références sont fournies dans un instantané
- **THEN** le backend accepte les deux catégories et conserve les valeurs de pose.

#### Scenario: Catégorie inconnue
- **GIVEN** un véhicule correctement référencé
- **WHEN** sa catégorie est différente de `1B` et `5`
- **THEN** le backend rejette le véhicule.

### Requirement: Consistent references
Un instantané SHALL avoir des identifiants de sites uniques et des identifiants de véhicules uniques. Chaque `site_id` SHALL correspondre à un site présent dans cet instantané.

#### Scenario: Site absent
- **GIVEN** un instantané contenant un véhicule dont le site est absent
- **WHEN** le backend valide l’instantané
- **THEN** il rejette l’instantané et signale la référence de site.

#### Scenario: Identifiant dupliqué
- **GIVEN** deux sites ou deux véhicules partagent le même identifiant
- **WHEN** le backend valide l’instantané
- **THEN** il rejette l’instantané et signale l’identifiant en double.

### Requirement: Versioned JSON contract
L’instantané SHALL déclarer `schema_version` comme la chaîne `"1"` et contenir les listes `sites` et `vehicles`. Un schéma JSON et un exemple v1 SHALL être accessibles dans `contracts/` et vérifiés par les deux applications.

#### Scenario: État initial vide
- **GIVEN** les deux listes sont présentes et vides
- **WHEN** la version `"1"` est fournie
- **THEN** le backend accepte l’instantané et le frontend lit les deux listes vides.

#### Scenario: Version incompatible
- **GIVEN** un document de structure valide
- **WHEN** la version manque ou diffère de `"1"`
- **THEN** le backend et le frontend rejettent le document.
