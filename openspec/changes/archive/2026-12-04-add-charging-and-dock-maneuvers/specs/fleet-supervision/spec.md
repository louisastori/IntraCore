## ADDED Requirements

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
