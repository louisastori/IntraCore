# Design

## Context

Le bureau affiche une démonstration et sait lire l’état de simulation via le transport local. La gestion des sites ajoute l’édition et la persistance.

## Goals / Non-Goals

Le fichier local stocke l’instantané validé. La démonstration sert d’état initial en l’absence de fichier. Les règles de génération géométrique restent dans les changements suivants.

## Decisions

- Le démarrage Uvicorn charge un instantané via le cycle de vie FastAPI. Sur Windows, le fichier de développement se trouve dans `%LOCALAPPDATA%\IntraCore\sites-v1.json`. La variable `INTRACORE_STATE_FILE` permet de choisir un autre emplacement. L’exemple v1 sert de valeur initiale dans le dépôt, avec la possibilité de fournir un fichier de démonstration différent lors du packaging.
- `GET /api/v1/sites` liste les sites. `POST /api/v1/sites` crée un site valide. `PUT /api/v1/sites/{site_id}` remplace un site en gardant son identifiant. Les écritures retournent l’instantané résultant pour que le bureau l’applique immédiatement.
- Le backend sérialise les écritures avec un verrou asynchrone. Il écrit d’abord dans un fichier voisin, remplace le fichier de destination et publie ensuite l’état. Le test d’erreur vérifie que l’état reste disponible si l’écriture échoue.
- Le bureau ouvre un formulaire avec l’identifiant, le nom et les trois dimensions. La sauvegarde passe par le thread réseau. Le rendu reste réactif et garde le formulaire ouvert en cas de refus. Les sites de démonstration reprennent les dimensions enregistrées par le backend.

## Risks / Trade-offs

- La persistance sur un fichier convient à l’exécution locale d’un processus. Les futures mises à jour du stockage devront définir une stratégie pour les écritures depuis plusieurs processus ou postes.
- Un fichier invalide est signalé au démarrage afin de préserver les données existantes.
