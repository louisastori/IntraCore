# mysql-workshop Specification

## Purpose

Recréer et utiliser la base MySQL de démonstration d’IntraCore en préservant les schémas de travail existants et la cohérence des opérations logistiques.

## Requirements

### Requirement: Reproduce the workshop SQL export from tracked inputs

Le générateur SHALL recréer l’export SQL de démonstration à partir des sources versionnées dans le dépôt. À sources identiques, deux générations SHALL produire le même fichier, avec les données et le schéma MySQL attendus.

#### Scenario: Régénération depuis un dépôt propre

- **GIVEN** un dépôt propre et les sources versionnées du jeu de démonstration
- **WHEN** la commande documentée génère l’export deux fois
- **THEN** les deux fichiers ont le même SHA-256 et peuvent recréer le jeu de démonstration dans des schémas indépendants.

### Requirement: Import the demo into an explicitly named empty schema

L’importeur SHALL demander le nom du schéma cible, accepter un schéma absent ou vierge et refuser un schéma qui contient déjà des objets avant toute écriture. Les imports de l’atelier visant le même schéma SHALL se sérialiser.

#### Scenario: Import dans un schéma de test

- **GIVEN** un nom valide de schéma de test absent ou vierge
- **WHEN** l’import documenté est lancé pour ce nom
- **THEN** le schéma demandé contient les données de démonstration et la base de travail reste intacte.

#### Scenario: Deuxième import dans le même schéma

- **GIVEN** un schéma qui contient déjà des tables, des vues ou des routines
- **WHEN** l’import est relancé sur ce schéma
- **THEN** il échoue avec un message indiquant que la cible est occupée, et les définitions et données présentes sont identiques.

#### Scenario: Deux imports simultanés

- **GIVEN** deux imports visant le même schéma vierge
- **WHEN** ils démarrent simultanément
- **THEN** un seul peut initialiser le schéma et l’autre est refusé avec un message clair.

### Requirement: Record dispatch and order status together

L’opération d’expédition SHALL faire passer une commande en préparation à `expediee` et enregistrer son expédition dans la même transaction. MySQL SHALL rejeter une expédition associée à une commande annulée ou à préparer et empêcher qu’une commande liée à une expédition perde son état `expediee`.

#### Scenario: Expédition d’une commande en préparation

- **GIVEN** une commande `en_preparation` avec des dates de filmage et de départ valides
- **WHEN** l’opération d’expédition réussit
- **THEN** la commande est `expediee` et possède exactement une expédition.

#### Scenario: Échec pendant l’enregistrement de l’expédition

- **GIVEN** une commande `en_preparation` et une référence d’envoi déjà utilisée
- **WHEN** l’opération tente d’enregistrer l’expédition avec ce doublon
- **THEN** MySQL annule l’opération, la commande reste `en_preparation` et aucune expédition ne lui est ajoutée.

#### Scenario: État incompatible avec une expédition

- **GIVEN** une commande `annulee`, une commande `a_preparer` et une commande disposant déjà d’une expédition
- **WHEN** une insertion SQL tente d’expédier l’une des deux premières ou une mise à jour tente de remettre la troisième en préparation
- **THEN** MySQL refuse les écritures et préserve les états et les expéditions existants.

### Requirement: Report empty internal aisles in occupancy

La vue `v_occupation_allees` SHALL afficher toutes les allées internes d’un site. Une allée sans travée SHALL apparaître avec des compteurs à zéro. La vue SHALL exclure les axes principaux.

#### Scenario: Allée interne vide et axe principal

- **GIVEN** un site avec une allée interne sans travée, une allée interne occupée et un axe principal
- **WHEN** la vue est interrogée pour ce site
- **THEN** elle retourne les deux allées internes, avec des zéros pour l’allée vide et les compteurs d’occupation attendus pour l’autre.

### Requirement: Start the Windows workshop with one MySQL installation

Le lanceur Windows SHALL résoudre une installation MySQL compatible, puis utiliser le même dossier pour le client et le serveur. Si l’installation, la configuration ou le répertoire de l’atelier manque, il SHALL afficher un message explicite avant de tenter le démarrage.

#### Scenario: Mise à jour mineure de MySQL

- **GIVEN** une installation MySQL 8.4 dont le nom de dossier reflète un autre numéro de correctif
- **WHEN** l’utilisateur ouvre le lanceur Windows avec cette installation
- **THEN** celui-ci démarre ou retrouve le serveur et ouvre le client depuis la même installation.

#### Scenario: Atelier incomplet

- **GIVEN** un répertoire d’atelier absent ou une installation sans le binaire du client ou du serveur
- **WHEN** l’utilisateur ouvre le lanceur
- **THEN** il reçoit un message qui indique le chemin ou le composant manquant et aucun démarrage n’est tenté.
