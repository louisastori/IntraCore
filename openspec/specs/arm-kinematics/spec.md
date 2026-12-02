# arm-kinematics Specification

## Purpose
Calculer la position d’un outil et les configurations articulaires qui atteignent un point dans le repère du 1B.

## Requirements

### Requirement: Solve the arm tool position in both directions
La cinématique directe SHALL appliquer les angles du modèle et retourner l’extrémité en mètres. L’inverse SHALL retrouver des configurations dans les butées pour les branches possibles, classées par proximité de la référence si fournie.

#### Scenario: Fermer une boucle directe-inverse
- **GIVEN** une configuration non singulière et deux branches permises
- **WHEN** la position calculée est donnée à l’inverse
- **THEN** les branches rendues retrouvent cette position avec une erreur inférieure à 0,000001 m.

### Requirement: Handle unreachable targets and singular geometry
Une cible inaccessible SHALL donner une liste vide. Une cible sur l’axe vertical ou au bord de portée SHALL produire une configuration déterministe lorsqu’elle admet une solution.

#### Scenario: Cible hors portée
- **GIVEN** deux segments dont la portée cumulée est inférieure à la distance à la cible
- **WHEN** on demande la configuration inverse
- **THEN** aucune solution n’est retournée.
