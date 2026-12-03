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

### Requirement: Replay configured traffic scenarios in isolation
Le backend SHALL lister les scénarios de trafic du site et calculer un rejeu borné à partir de ses poses enregistrées. Chaque pas SHALL exposer les poses, les trajets acceptés ou refusés et les alertes comme en supervision. Le rejeu SHALL préserver les fichiers et toute session de supervision active.

#### Scenario: Quatre chariots avancent au même pas
- **GIVEN** le site d’essai **Flotte simultanée** avec deux chariots 1B et deux chariots 5 dans des allées distinctes
- **WHEN** le scénario est lancé
- **THEN** le rejeu contient une pose initiale et 48 pas de 250 ms, et chacun des quatre chariots change de position à chaque pas sur un trajet accepté sans alerte.

#### Scenario: Le chariot s’arrête en approchant d’un obstacle
- **GIVEN** le site d’essai **Arrêt avant collision** avec un 1B à distance d’un obstacle sur sa trajectoire
- **WHEN** le scénario est lancé
- **THEN** le rejeu présente d’abord au moins un pas accepté suivi d’un trajet refusé, se termine au premier refus et conserve au dernier pas la pose du pas précédent avec une alerte identifiant le chariot et l’obstacle.

#### Scenario: Rejeu demandé en présence d’une session active
- **GIVEN** une session de supervision active sur un site d’essai
- **WHEN** l’utilisateur calcule deux fois le même scénario à partir de la même configuration enregistrée
- **THEN** les deux rejeux sont identiques et la session active conserve son identifiant, son pas et ses poses.

#### Scenario: Scénario absent pour le site
- **GIVEN** un site existant sans scénario de trafic configuré
- **WHEN** le client demande la liste, puis essaie d’exécuter un identifiant de scénario
- **THEN** la liste est vide et la demande d’exécution renvoie HTTP 404.

### Requirement: Show the destination and progressive changes of heading
Pour chaque trajet planifié, la supervision SHALL afficher la destination, le trajet à venir et le sens de déplacement. Les changements de cap SHALL être calculés et horodatés selon la cinématique du chariot. Le moteur SHALL conserver la dernière pose acceptée si l’emprise balayée est bloquée et indiquer le motif du refus.

#### Scenario: Virage de 90 degrés avec une emprise suffisante
- **GIVEN** un chariot simulé et un virage dégagé reliant deux axes perpendiculaires
- **WHEN** la supervision exécute la manœuvre
- **THEN** la destination et le trajet sont visibles avant l’arrivée, le cap passe par au moins une valeur intermédiaire avant de s’aligner sur le second axe, et toute pose publiée respecte les limites du profil configuré.

#### Scenario: Encombrement uniquement au milieu du virage
- **GIVEN** un virage dont les poses de départ et d’arrivée sont libres, mais dont l’emprise balayée rencontre un obstacle
- **WHEN** le mouvement est contrôlé
- **THEN** le chariot s’arrête à la dernière pose acceptée, et la supervision indique le trajet refusé et l’obstacle sans animer un déplacement refusé.

### Requirement: Simulate the end-of-shift return to charging
La commande **Fin de journée** SHALL affecter une place de recharge libre et accessible à chaque chariot simulé qui peut y accéder. L’interface SHALL montrer la place cible et l’état du chariot. La charge simulée SHALL commencer une fois le chariot arrêté sur sa place et se terminer après la durée simulée configurée.

#### Scenario: Arrivée et charge sur une place libre
- **GIVEN** deux chariots disponibles et deux places de recharge accessibles
- **WHEN** l’utilisateur active **Fin de journée** et laisse avancer le temps simulé
- **THEN** les chariots suivent deux destinations distinctes, s’arrêtent sur leurs places respectives et passent de **Vers la recharge** à **En charge** puis **Charge terminée**.

#### Scenario: La zone de recharge est pleine
- **GIVEN** toutes les places compatibles sont réservées ou occupées
- **WHEN** un autre chariot doit rejoindre la recharge
- **THEN** le logiciel l’indique **En attente de place** et ne lui affecte aucune de ces places. Quand une place est libérée et accessible, le chariot peut recevoir une destination.

#### Scenario: Destination inaccessible ou zone absente
- **GIVEN** un site sans zone de recharge accessible
- **WHEN** l’utilisateur demande la fin de journée
- **THEN** la supervision indique la raison et le chariot reste sur sa dernière pose autorisée.
