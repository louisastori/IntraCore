# backend-health Specification

## Purpose

Permettre à un développeur ou à un outil local de vérifier que le processus backend IntraCore répond sur HTTP.

## Requirements

### Requirement: Local backend startup
Le backend SHALL démarrer sous Windows comme processus autonome et écouter sur l’adresse de boucle locale selon la commande documentée.

#### Scenario: Démarrage avec le frontend arrêté
- **GIVEN** les dépendances sont installées et le port local est libre
- **WHEN** le développeur exécute la commande de lancement du README avec le frontend arrêté
- **THEN** le processus reste actif et répond sur `http://127.0.0.1:8000`.

### Requirement: Health response
Le backend SHALL répondre à `GET /health` avec le statut HTTP `200` et l’objet JSON `{"status":"ok"}` lorsque le processus répond.

#### Scenario: Santé du processus sans données métier
- **GIVEN** le backend est lancé avec la configuration locale par défaut et aucun site n’est configuré
- **WHEN** un client envoie `GET /health`
- **THEN** il reçoit HTTP `200` et un corps JSON contenant uniquement la clé `status` avec la valeur `ok`.

#### Scenario: Méthode hors contrat
- **GIVEN** le backend répond sur HTTP
- **WHEN** un client envoie `POST /health`
- **THEN** il reçoit HTTP `405`.
