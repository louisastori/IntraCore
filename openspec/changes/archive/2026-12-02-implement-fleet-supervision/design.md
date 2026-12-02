# Design

## Context

Les sessions de l’horloge acceptent des profils cinématiques explicites. Le site et les cotes réelles restent configurables. La légende de supervision suit la demande de l’utilisateur.

## Goals / Non-Goals

**Objectifs.** Contrôler les mouvements proposés, publier les motifs et afficher une session existante depuis le bureau.

**Hors périmètre.** Créer des chariots et des tournées depuis le bureau, afficher l’inventaire et exécuter des commandes de matériel.

## Decisions

- Étendre l’ouverture d’une session par l’option `traffic_enabled`. Ce mode requiert un profil pour chaque véhicule. Utiliser les emprises fixes du site à l’ouverture.
- Valider les commandes puis découper les rotations en sous-pas synchronisés. Couvrir les arcs des essieux par une marge de courbure. Comparer les candidats aux emprises fixes et aux véhicules à leur position initiale. Arbitrer les demandes restantes par priorité et réservation. Publier les poses des mouvements acceptés seulement. Les cycles donnent lieu à un signal et à la libération permise des réservations futures.
- Ajouter `GET /api/v1/sites/{site_id}/simulation/supervision` avec l’instantané, les emprises de la dernière décision, les chemins et les alertes. Une réponse vide indique qu’aucune session du site n’est ouverte.
- Actualiser la vue Rust uniquement pendant la supervision. Ignorer les réponses d’un autre site ou d’une ouverture antérieure. Porter les couleurs et les symboles au plan et au panneau de flotte.

## Risks / Trade-offs

- Vérifier les candidats contre les poses initiales des autres véhicules est conservateur. Un mouvement peut attendre le pas suivant.
- La supervision lit une session locale ouverte par API. L’orchestration complète d’un scénario sera ajoutée avec l’intégration.
