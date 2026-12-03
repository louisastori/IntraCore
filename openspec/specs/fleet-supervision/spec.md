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

### Requirement: Drive a simulated fleet traffic session for a site
Le backend SHALL permettre d’ouvrir, faire avancer pas à pas et fermer une session de trafic simulée (`traffic_enabled: true`) sur un site à partir de sa flotte et de profils cinématiques de simulation. Tous les contrôles de collision et de priorité 5/1B SHALL s’appliquer sans actionner d’équipement réel ni écrire sur disque.

#### Scenario: Ouverture et avancement d’une session pilotée
- **GIVEN** un site enregistré doté d’au moins un véhicule et d’allées configurées, sans session active
- **WHEN** le client ouvre une session pilotée puis demande un pas d’avancement
- **THEN** le backend retourne une télémétrie `FleetSupervision` dont `tick` s’incrémente, les véhicules avancent selon leurs limites cinématiques et les réservations spatiales sont exposées.

#### Scenario: Session déjà ouverte sur le site
- **GIVEN** une session de simulation déjà active sur le site (ouverte par le bureau ou un outil externe)
- **WHEN** le client tente d’ouvrir une nouvelle session sans fermer la précédente
- **THEN** le backend retourne HTTP 409 sans interrompre la session existante.

#### Scenario: Site sans véhicule
- **GIVEN** un site enregistré ne contenant aucun véhicule dans l’instantané
- **WHEN** le client demande l’ouverture d’une session pilotée
- **THEN** le backend refuse la requête avec HTTP 409 et un motif explicite en français.

### Requirement: Control simulated robot movement from desktop supervision
Lorsque **Superviser la simulation** est actif dans le bureau Windows pour le site sélectionné, le bureau SHALL permettre de démarrer une session pilotée si aucune session n’est active, de basculer entre lecture automatique et pause, d’exécuter un pas unique (**Pas suivant**) et d’arrêter la session. Toutes les requêtes réseau SHALL rester hors du thread de rendu et les réponses d’un site précédent SHALL être ignorées après changement de site.

#### Scenario: Observation en direct des déplacements de robots dans le bureau autonome
- **GIVEN** le bureau Windows connecté au backend local sur un site complet
- **WHEN** l’utilisateur active **Superviser la simulation** puis clique sur **Démarrer les robots**
- **THEN** les chariots 1B (jaune) et 5 (violet) se déplacent sur le plan avec leurs caps, trajets en pointillés, réservations oranges et cercles d’emprise, et l’utilisateur peut mettre en pause ou arrêter la session.

#### Scenario: Session externe déjà active
- **GIVEN** un outil externe pilote déjà une session sur le site sélectionné
- **WHEN** l’utilisateur active **Superviser la simulation**
- **THEN** le bureau affiche la télémétrie en direct en mode observation et n’écrase pas la session externe sans action explicite d’arrêt.
