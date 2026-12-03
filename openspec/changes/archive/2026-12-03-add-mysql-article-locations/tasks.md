# Tasks

## 1. Intégrité et migration MySQL

- [x] 1.1 Créer et restaurer une sauvegarde dans un schéma de test isolé. Écrire les tests MySQL de conservation des données, de relance et de contraintes, puis constater l’absence de la table et de la contrainte attendues sur le schéma initial.
- [x] 1.2 Ajouter la migration sous `database/mysql/`, documenter son exécution et la faire passer sur la copie. Vérifier la clé composite, l’index de recherche, les multiples travées et allées par référence, ainsi que les refus d’affectations dupliquées et de travées incohérentes en insertion et en mise à jour.

## 2. Recherche et export de travail

- [x] 2.1 Écrire les cas SQL de recherche par site et SKU, puis fournir les requêtes correspondantes sous `database/mysql/`. Vérifier une affectation sans travée, un N0 vide, du stock N0 et de réserve, ainsi que l’exclusion des palettes en réception et d’un autre site.
- [x] 2.2 Actualiser l’export autonome et les requêtes du dossier de travail. Réimporter l’export dans un schéma isolé et vérifier que les affectations, les données de démonstration et la nouvelle contrainte sont présentes.

## 3. Application et vérification

- [x] 3.1 Appliquer la migration à `intracore_travail` une fois les essais réussis. Comparer les tables existantes à la sauvegarde, vérifier la couverture de chaque couple de `travees` et exécuter les requêtes documentées sur la base de travail.
- [x] 3.2 Exécuter `openspec validate add-mysql-article-locations --strict` et `git diff --check`. Relire les scripts SQL et les commandes documentées, puis consigner les vérifications exécutées et le chemin de sauvegarde.

## Vérification locale

- Tests MySQL 8.4.13 réussis sur la sauvegarde restaurée puis migrée et sur l’export autonome importé dans un schéma vide. Les tests couvrent les contraintes, la relance de la migration et les trois modes de recherche du stock.
- Base de travail migrée avec 1 500 affectations et aucune travée sans affectation. Les exports de données des 13 tables d’origine ont le même SHA-256 avant et après migration. Les requêtes d’exemple ont été exécutées sur la base de travail.
- Validation stricte OpenSpec, contrôle Git des espaces, Ruff et Mypy réussis.
- Sauvegarde antérieure à la migration dans `%LOCALAPPDATA%/IntraCore/mysql-atelier/sauvegardes/localisations-20261203-053144/intracore_travail-avant-localisations.sql`.

## Workflow follow-up

- Archiver après validation de l’utilisateur, puis committer le changement avec ses spécifications à jour.
