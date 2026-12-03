## ADDED Requirements

### Requirement: Validate OpenSpec and reuse checks at the packaged revision
GitHub Actions SHALL valider strictement toutes les spécifications et les changements OpenSpec sur les pull requests, les mises à jour de `main` et les commits candidats à la livraison. Les contrôles de livraison SHALL couvrir la même révision que l’archive construite.

#### Scenario: Une spécification échoue
- **GIVEN** la révision contient un changement OpenSpec invalide
- **WHEN** la CI s’exécute
- **THEN** le résultat OpenSpec signale l’erreur, indépendamment des contrôles Python et Rust.

#### Scenario: Un tag désigne une révision ancienne
- **GIVEN** un tag de livraison pointe sur une révision distincte de la tête actuelle de `main`
- **WHEN** les contrôles du tag s’exécutent
- **THEN** ils utilisent la révision du tag.
