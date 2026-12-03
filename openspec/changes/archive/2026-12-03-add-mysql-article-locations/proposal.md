# Proposal

## Why

Dans la base MySQL de travail, les affectations d’articles aux allées sont aujourd’hui déduites des travées. Une affectation explicite permet de réserver une allée à une référence avant de lui attribuer une travée et fournit le point de départ d’une recherche de stock par site.

## What Changes

- Créer `localisations_articles` avec la clé primaire `(allee_id, sku)` et un index de recherche `(sku, allee_id)`.
- Initialiser les affectations à partir des travées existantes. Chaque travée devra ensuite référencer une affectation valide de son allée et de son article, y compris lors d’un changement d’affectation.
- Fournir des requêtes SQL pour les affectations, les emplacements N0 avec du stock et les palettes disponibles en réserve.
- Livrer une migration versionnée de la base MySQL locale et actualiser l’export autonome fourni avec la base de travail.

## Capabilities

### New Capabilities

- `mysql-article-locations` couvre l’affectation des articles aux allées, sa cohérence avec les travées et les recherches de stock par site dans MySQL.

### Modified Capabilities

Aucune exigence des capacités applicatives existantes ne change dans ce périmètre.

## Impact

La migration cible la base locale `intracore_travail` sur MySQL 8.4 et les scripts distribués avec le jeu de données. Elle s’appuie sur les tables `allees`, `articles`, `travees`, `emplacements` et `palettes` existantes. MySQL 8.4 fournit les contraintes nécessaires sans ajout de dépendance.

Après la migration, un script SQL qui crée une nouvelle travée doit d’abord créer l’affectation correspondante. La connexion du moteur de navigation à MySQL et le choix d’un itinéraire restent hors périmètre. Aucun arbitrage fonctionnel supplémentaire n’est ouvert.
