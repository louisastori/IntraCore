# Design

## Context

MySQL 8.4.13 héberge le jeu de travail `intracore_travail`, déjà migré par `001-localisations-articles.sql`. L’export local contient les données fictives d’origine, notamment 1 500 affectations et 4 099 expéditions. Le lanceur `.cmd`, le script de démarrage PowerShell installé localement et le `basedir` du serveur font référence à un dossier de version précis.

## Goals / Non-Goals

- Permettre l’initialisation de plusieurs bases de démonstration indépendantes sur le même serveur et préserver les données de travail lors de la migration.
- Fournir des commandes documentées pour générer l’export, choisir un schéma cible, ouvrir l’atelier et enregistrer une expédition.
- Conserver l’atelier comme environnement SQL local. L’intégration au backend et le changement de version des binaires MySQL suivent leurs propres parcours.

## Decisions

- Versionner sous `database/mysql/` la définition du schéma, les données fictives nécessaires et le générateur. Capturer les données initiales depuis l’export fictif livré, avec des listes de colonnes explicites pour les tables qui évoluent. Générer l’export sous `dist/` dans un ordre stable, en UTF-8 et sans date variable. Le générateur n’a pas besoin de se connecter à la base de travail et les données de démonstration restent identiques.
- L’importeur prend un nom de schéma explicite et un profil MySQL local. Un schéma vierge est un schéma sans objet applicatif. Dans la même session, l’importeur acquiert un verrou par nom de schéma, vérifie la cible et exécute l’export avec arrêt à la première erreur. Le verrou sérialise les imports qui utilisent ce lanceur. Un schéma partiellement initialisé est traité comme occupé au prochain essai. [Verrous nommés MySQL](https://dev.mysql.com/doc/refman/8.4/en/locking-functions.html)
- Garantir en base que chaque affectation pointe vers une allée interne, y compris si l’affectation ou le type de l’allée change. Préférer une clé étrangère composite vers l’identifiant et le type de l’allée, avec une valeur interne imposée côté affectation. Conserver la vérification `(allee_id, site_id)` des travées et retirer la clé étrangère directe vers `articles` seulement une fois la liaison composite avec `localisations_articles` vérifiée. [Clés étrangères MySQL](https://dev.mysql.com/doc/refman/8.4/en/create-table-foreign-keys.html)
- Fournir une opération SQL d’expédition qui verrouille la commande, vérifie son état `en_preparation`, la passe à `expediee` et enregistre l’expédition avant de valider la transaction. Un échec annule les deux écritures. Une contrainte SQL protège également l’état requis par les expéditions existantes lors d’écritures directes. Les contraintes de dates et d’unicité existantes s’appliquent à l’opération. [Lectures verrouillantes InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking-reads.html)
- Construire `v_occupation_allees` à partir des allées filtrées sur `type_allee = 'interne'`, avec des jointures externes vers les travées, emplacements et palettes. Agréger les identifiants des lignes jointes pour obtenir des compteurs à zéro en l’absence de travée.
- Centraliser la résolution du dossier MySQL 8.4 dans une entrée PowerShell versionnée. Résoudre conjointement `mysql.exe`, `mysqld.exe` et le `basedir` du serveur, avec un chemin explicite possible si plusieurs installations existent. Réutiliser le répertoire de données et les profils INI locaux. Le `.cmd` distribué appelle ce point d’entrée et conserve son code d’échec.

## Risks / Trade-offs

- MySQL valide implicitement la plupart des instructions DDL. L’import protège la cible par un contrôle avant écriture. Si un incident survient en cours d’initialisation, l’utilisateur peut relancer sur un autre schéma vierge et diagnostiquer la cible d’origine. [Instructions MySQL avec validation implicite](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html)
- Une base de travail peut avoir été modifiée depuis la vérification initiale. La migration vérifie les affectations, les expéditions et les références avant de poser les contraintes. Si elle trouve une ligne incompatible, elle indique les identifiants concernés pour correction explicite.

## Migration Plan

1. Sauvegarder la base locale et restaurer la sauvegarde dans un schéma isolé.
2. Exécuter les essais de migration et de réimportation sur des copies, comparer les identifiants et les données existantes et vérifier les refus d’écritures incohérentes.
3. Appliquer la migration à la base locale pendant une pause des écritures, valider le lanceur avec l’instance existante et mettre à jour l’export distribué. Garder la sauvegarde initiale et consigner le résultat.
