# fleet-supervision Specification

## Purpose
Voir les poses et les décisions de trafic d’une session locale depuis le poste Windows.

## Requirements

### Requirement: Apply monitored traffic decisions before moving
Une session avec contrôle de trafic SHALL appliquer les contrôles géométriques et les réservations avant de modifier une pose. Le backend SHALL exposer les motifs des mouvements refusés et l’état du site concerné.

#### Scenario: Une demande rencontre un obstacle
- **GIVEN** une session complète avec un obstacle sur la demande d’un chariot
- **WHEN** le prochain pas est appliqué
- **THEN** la pose du chariot reste identique et la supervision indique l’obstacle.

### Requirement: Render only the selected site with the fleet legend
Le bureau SHALL afficher les derniers états de la session du site sélectionné. Il SHALL utiliser le jaune et le violet pour les catégories, l’orange pour les emprises réservées, les flèches pour le cap et un triangle pour les alertes.

#### Scenario: Télémétrie pendant un changement de site
- **GIVEN** le premier site affiche une session et une nouvelle lecture est en cours
- **WHEN** l’utilisateur sélectionne un autre site
- **THEN** la réponse de l’ancien site ne remplace pas l’affichage du nouveau.
