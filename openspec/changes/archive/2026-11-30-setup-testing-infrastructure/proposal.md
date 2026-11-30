# Proposal

## Why

Les tests et contrôles qualité d’IntraCore s’exécutent aujourd’hui depuis le poste de développement. Les lancer automatiquement sur GitHub permettra de détecter une régression avant la revue d’une modification et d’identifier si elle concerne le backend ou le frontend.

## What Changes

- Ajouter un workflow GitHub Actions avec deux tâches Windows indépendantes. Le workflow se lance sur les pull requests qui ciblent `main` et sur les mises à jour de `main`.
- Exécuter les tests et les contrôles de formatage et d’analyse statique déjà utilisés localement. Installer les dépendances Python et compiler le frontend en mode verrouillé.
- Afficher un résultat distinct par application et par étape de validation. Documenter les commandes locales équivalentes et la lecture des résultats dans GitHub.

## Capabilities

### New Capabilities

- `repository-quality-checks` — exécution automatique et résultats des vérifications Python et Rust sur GitHub.

### Modified Capabilities

## Impact

- Le changement s’appuie sur les commandes, les fichiers de verrouillage et la chaîne Rust établis par `initialize-project`. Cette base a été validée sous Windows. Son archivage et son premier commit précèdent l’implémentation du workflow.
- Le workflow sera défini dans `.github/workflows/` et sa procédure locale dans `README.md`. Une exécution sur GitHub nécessite la publication préalable du workflow sur le dépôt distant.

## Hors périmètre

- Seuils de couverture et règles GitHub de protection de branche.
- Publication d’artefacts, déploiement et distribution de l’application.
- Tests graphiques interactifs et développement de fonctionnalités métier.

## Décisions à valider

- Utiliser GitHub Actions sur Windows x64, avec `main` comme branche de référence et deux résultats de contrôle indépendants.
- Valider localement les commandes et le workflow avant de vérifier la première exécution distante une fois la publication autorisée.
