# warehouse-state-transport Specification

## Purpose

Permettre au bureau de lire l’état multisite v1 au lancement et de recevoir les instantanés publiés ensuite par le backend.

## Requirements

### Requirement: Read current snapshot
`GET /api/v1/snapshot` SHALL retourner HTTP `200` et l’instantané v1 courant. Le backend SHALL initialiser un état vide lorsqu’aucun instantané n’est fourni.

#### Scenario: Backend sans site configuré
- **GIVEN** le backend est lancé sans données initiales
- **WHEN** un client demande l’instantané
- **THEN** il reçoit la version `"1"` et les tableaux vides `sites` et `vehicles`.

### Requirement: Observe published snapshots
Le WebSocket `/api/v1/snapshot/stream` SHALL envoyer l’état courant dès la connexion, puis le dernier état publié à chaque mise à jour observée. Chaque message SHALL contenir un instantané v1 JSON.

#### Scenario: Mise à jour côté backend
- **GIVEN** deux clients ont reçu l’état initial
- **WHEN** le backend publie un nouvel instantané
- **THEN** les deux clients WebSocket reçoivent cet instantané et la lecture REST retourne le même état.

#### Scenario: Déconnexion du client
- **GIVEN** un client est abonné et le backend ne publie aucune mise à jour
- **WHEN** le client se déconnecte
- **THEN** le backend termine le traitement de cet abonnement.

### Requirement: Asynchronous desktop client
Le client Rust SHALL permettre de lire l’instantané REST et les messages WebSocket via des fonctions asynchrones, en retournant des erreurs de transport ou de décodage à l’appelant.

#### Scenario: Données incompatibles
- **GIVEN** une réponse contient un instantané dont la version est incompatible
- **WHEN** le client tente de le décoder
- **THEN** l’appel échoue avec une erreur de décodage.
