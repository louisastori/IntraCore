# repository-quality-checks Specification

## Purpose

Donner aux contributeurs un résultat reproductible pour les tests et les contrôles qualité Python et Rust avant la revue d’une modification.

## Requirements

### Requirement: Automatic checks on main
Le dépôt SHALL déclencher les vérifications Windows x64 lors de l’ouverture, de la réouverture ou de la mise à jour d’une pull request vers `main`, ainsi que lors d’un push sur `main`.

#### Scenario: Pull request vers main
- **GIVEN** GitHub Actions est activé et le workflow est publié
- **WHEN** une pull request vers `main` est ouverte, rouverte ou reçoit un nouveau commit
- **THEN** GitHub planifie les vérifications du backend et du frontend.

#### Scenario: Mise à jour de la branche principale
- **GIVEN** GitHub Actions est activé et le workflow est publié
- **WHEN** un commit est envoyé sur `main`
- **THEN** GitHub planifie les deux vérifications pour ce commit.

### Requirement: Separate quality results
La vérification Python SHALL couvrir les tests, le formatage, le lint et le typage strict. La vérification Rust SHALL couvrir la compilation, les tests, le formatage et Clippy. GitHub SHALL afficher un résultat indépendant par application et identifier chaque étape exécutée.

#### Scenario: Toutes les vérifications passent
- **GIVEN** le code et les fichiers de verrouillage sont cohérents
- **WHEN** les commandes de compilation, de tests et d’analyse terminent avec le code `0`
- **THEN** GitHub affiche deux résultats réussis et les étapes correspondantes dans les journaux.

#### Scenario: Une application échoue
- **GIVEN** les deux tâches ont été planifiées
- **WHEN** un test ou un contrôle d’une application termine avec un code non nul
- **THEN** la tâche correspondante signale l’échec et identifie l’étape fautive, tandis que l’autre tâche peut terminer avec son propre résultat.

### Requirement: Locked dependencies
Les tâches SHALL utiliser les fichiers de verrouillage du dépôt pour résoudre les dépendances Python et Rust.

#### Scenario: Manifeste et verrouillage incohérents
- **GIVEN** une modification du manifeste d’une application exige une mise à jour de son fichier de verrouillage
- **WHEN** la tâche tente d’installer ou de compiler les dépendances
- **THEN** cette étape échoue et le fichier de verrouillage reste identique.

### Requirement: Local reproduction
Le README SHALL indiquer les répertoires et commandes permettant de reproduire les contrôles de chaque application sous Windows.

#### Scenario: Diagnostic d’un contrôle en échec
- **GIVEN** un contrôle GitHub a échoué et les prérequis locaux sont installés
- **WHEN** un contributeur consulte l’étape dans GitHub puis le README
- **THEN** il peut identifier la commande et le répertoire à utiliser pour reproduire le contrôle.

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
