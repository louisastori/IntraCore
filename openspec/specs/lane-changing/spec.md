# lane-changing Specification

## Purpose

Préparer les changements de voie et le positionnement latéral à partir des cotes et des limites du chariot simulé.

## Requirements

### Requirement: Resolve left and right from travel direction
Le moteur SHALL déterminer la voie de gauche et de droite selon le sens longitudinal et l’orientation de l’allée.

#### Scenario: Inverser le sens dans une allée horizontale
- **GIVEN** une allée horizontale avec une voie basse et une voie haute
- **WHEN** la voie de gauche est demandée suivant X croissant puis X décroissant
- **THEN** la première réponse est la voie haute et la seconde la voie basse.

### Requirement: Produce a feasible candidate lane change
Le moteur SHALL fournir un chemin tangent aux deux centres de voie qui respecte la courbure maximale configurée et les marges latérales aux centres. Une demande inexécutable SHALL retourner une absence de chemin.

#### Scenario: Écartement et braquage
- **GIVEN** une demande de changement de voie compatible à vide mais trop courbe en charge
- **WHEN** le moteur calcule la trajectoire dans les deux cas
- **THEN** le chemin comporte les centres de départ et d’arrivée à vide et le cas en charge est refusé.
