# developer-bootstrap Specification

## Purpose

Permettre aux développeurs de reproduire l’environnement de travail sous Windows et de vérifier les deux applications dès le premier changement.

## Requirements

### Requirement: Monorepo layout
Le dépôt Git SHALL fournir deux projets aux manifestes et aux tests distincts dans `backend/` et `frontend/`, avec des emplacements communs pour les contrats, la configuration et la documentation.

#### Scenario: Vérification de l’arborescence
- **GIVEN** le monorepo est initialisé
- **WHEN** le développeur inspecte les fichiers du projet
- **THEN** chaque application possède son manifeste et son répertoire de tests, les emplacements `contracts/schemas/` et `contracts/events/` sont présents, et `configuration/` contient les emplacements des sites, des standards, des véhicules Jungheinrich et des produits.

### Requirement: Reproducible Windows setup
Le README principal SHALL préciser les prérequis Windows, les versions de référence et les commandes d’installation qui utilisent les fichiers de verrouillage de chaque projet.

#### Scenario: Installation depuis une copie propre
- **GIVEN** une copie du projet sous Windows avec les prérequis documentés, sans environnement de projet ni binaires compilés
- **WHEN** le développeur suit l’installation du README
- **THEN** le backend peut démarrer et le frontend se compile sans modification de leurs fichiers de verrouillage.

#### Scenario: Verrouillage périmé
- **GIVEN** un manifeste a été modifié et le fichier de verrouillage correspondant exige une mise à jour
- **WHEN** le développeur lance la commande d’installation verrouillée du projet concerné
- **THEN** la commande échoue avec un code de sortie non nul sans réécrire le fichier de verrouillage.

### Requirement: Initial checks and operating instructions
Chaque projet SHALL contenir au moins un test automatisé exécutable. Le README principal SHALL documenter le lancement des applications, l’exécution des tests, le formatage, l’analyse statique, la vérification interactive de la fenêtre et les limites du socle.

#### Scenario: Exécution des vérifications documentées
- **GIVEN** les dépendances de développement sont installées et les deux applications sont arrêtées
- **WHEN** le développeur lance les commandes de test, de vérification du formatage et d’analyse statique du README
- **THEN** chaque suite exécute au moins un test et toutes les commandes de vérification se terminent avec le code `0`.

### Requirement: Simulation-only scope
Le socle SHALL fonctionner sans matériel industriel et ne SHALL exposer aucune commande d’actionnement d’équipement réel.

#### Scenario: Exécution sans équipement connecté
- **GIVEN** le poste de développement est déconnecté du matériel industriel après l’installation des dépendances
- **WHEN** le développeur démarre les deux applications et vérifie le périmètre de leurs interfaces et dépendances
- **THEN** la fenêtre s’ouvre, le backend répond à `GET /health`, et aucune interface ni aucun adaptateur ne permet d’envoyer une commande à un équipement réel.
