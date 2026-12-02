# product-catalog Specification

## Purpose
Associer des dimensions et une masse unitaires à chaque référence d’article utilisée par le stock et la préparation.

## Requirements

### Requirement: Persist validated product references
Le backend SHALL enregistrer un article valide sous son SKU et SHALL restituer les articles triés après redémarrage. Un SKU SHALL contenir de 1 à 64 caractères ASCII parmi lettres, chiffres, tirets, points et traits de soulignement. Il SHALL commencer par une lettre ou un chiffre.

#### Scenario: Persistance des articles
- **GIVEN** un catalogue vide
- **WHEN** deux articles valides sont enregistrés puis le backend redémarre
- **THEN** les mesures persistent et les SKU reviennent dans l’ordre.

### Requirement: Reject inconsistent changes
Les dimensions et masses SHALL être positives et finies. La charge maximale SHALL être positive ou nulle si fournie. Le SKU de la route SHALL correspondre au corps. Les refus SHALL conserver le catalogue.

#### Scenario: Remplacement invalide
- **GIVEN** une référence enregistrée
- **WHEN** le remplacement soumet une masse nulle ou un SKU différent
- **THEN** la référence reste identique.
