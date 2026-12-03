# Design

## Context

La base de travail `intracore_travail` est disponible sur MySQL 8.4.13. `allees.id` identifie une allée parmi tous les sites. `travees` protège déjà l’appartenance au site avec `(allee_id, site_id)` et référence directement `articles.sku`. Les 1 500 travées actuelles utilisent chacune un couple allée et SKU distinct. Le script d’import autonome et les requêtes d’exemple sont distribués sous `dist/IntraCore-BDD-Travail/`.

## Goals / Non-Goals

**Goals**

- Ajouter une association indépendante des travées, tout en conservant les identifiants de travée, d’emplacement et de palette.
- Fournir des exemples SQL paramétrés par site et SKU. Les résultats de stock fournissent les coordonnées physiques en mètres et les quantités en unités.

**Non-Goals**

- Calcul d’itinéraires, vérification de la compatibilité des gabarits et exécution des transferts par un chariot.
- Modification du catalogue d’articles ou des quantités et affectations physiques du jeu existant.

## Decisions

- `localisations_articles` utilise InnoDB, le même type d’identifiant que `allees.id` et le même type, jeu de caractères et classement pour `sku` que `articles.sku`. La clé primaire `(allee_id, sku)` garantit l’unicité d’une affectation et permet la recherche par allée. L’index `(sku, allee_id)` sert pour la recherche par article. Un index seul dans `travees` permettrait la recherche physique, tandis que la table rend possible une affectation avant la création d’une travée. [Documentation MySQL sur les clés étrangères](https://dev.mysql.com/doc/refman/8.4/en/create-table-foreign-keys.html)
- La nouvelle clé étrangère `(allee_id, sku)` de `travees` référence l’affectation avec le comportement restrictif par défaut. La clé étrangère existante `(allee_id, site_id)` continue de vérifier l’appartenance au site. Plusieurs travées peuvent utiliser le même couple via leurs identifiants indépendants.
- La requête d’affectation filtre `localisations_articles` par `sku` et rejoint `allees` pour limiter les résultats au site demandé. Les requêtes de stock joignent les travées du couple, les emplacements et les palettes `en_rack` de quantité positive. Le filtre `niveau = 0` fournit les candidats au prélèvement et `niveau > 0` les palettes de réserve à examiner pour le réapprovisionnement.
- Versionner la migration, les requêtes et la documentation sous `database/mysql/`. Distribuer sous `dist/IntraCore-BDD-Travail/` un export importable sur un schéma vide et les requêtes d’exemple, avec un même modèle de données validé par les tests.

## Risks / Trade-offs

- Une nouvelle clé étrangère vérifie les données existantes et peut bloquer temporairement les écritures pendant `ALTER TABLE`. La migration s’exécute dans une fenêtre sans écritures concurrentes, après validation sur une copie de la base.
- Les instructions DDL MySQL valident implicitement les transactions. La migration vérifie le schéma présent et remplit les affectations manquantes avant d’ajouter la contrainte. Une relance après interruption doit conserver les affectations existantes et reconnaître une contrainte déjà en place. [Documentation MySQL sur les validations implicites](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html)

## Migration Plan

1. Sauvegarder la base locale et vérifier que la sauvegarde se restaure dans un schéma isolé.
2. Créer la table d’affectation sur cette copie et y insérer les couples distincts issus de `travees`. Ajouter la contrainte avec les vérifications de clés étrangères actives.
3. Vérifier la préservation des lignes existantes, les refus d’écritures incohérentes, la relance de la migration et l’import de l’export autonome.
4. Appliquer la même migration à `intracore_travail` et contrôler les comptes et les affectations. En cas d’échec, conserver la sauvegarde, examiner l’étape atteinte et reprendre après correction. La sauvegarde reste disponible pour restaurer le schéma antérieur si nécessaire.
