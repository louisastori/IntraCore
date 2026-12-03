## ADDED Requirements

### Requirement: Edit rectangular zones directly on the map
Le bureau SHALL permettre de dessiner, sélectionner, déplacer et redimensionner une zone depuis le plan. Les champs X et Y SHALL se trouver dans les réglages avancés. Le dessin et les déplacements SHALL conserver la correspondance avec l’échelle métrique et les limites du bâtiment.

#### Scenario: Ajouter une réception sans coordonnées
- **GIVEN** un site ouvert dans l’éditeur
- **WHEN** la personne choisit **Réception** et trace le rectangle sur le plan
- **THEN** la réception apparaît au bon endroit dans le brouillon et peut être enregistrée sans saisie de X ni de Y.

#### Scenario: Déplacer une zone depuis le plan
- **GIVEN** une zone présente dans le brouillon
- **WHEN** la personne la sélectionne et la déplace au pointeur ou avec les commandes de déplacement
- **THEN** l’aperçu est actualisé et l’enregistrement conserve l’identifiant de la zone.

#### Scenario: Enregistrer un déplacement incompatible
- **GIVEN** une allée est enregistrée à côté d’une zone
- **WHEN** la personne déplace la zone sur l’allée et essaie d’enregistrer
- **THEN** le bureau affiche le refus du backend et laisse la zone modifiable dans le brouillon.

### Requirement: Keep zone interiors separate
Le bureau SHALL refuser toute position où deux intérieurs de zone se chevauchent pendant le dessin, le déplacement, le redimensionnement ou la saisie d’une cote. Le backend SHALL refuser le même chevauchement à l’enregistrement. Les bords peuvent se toucher et une station de filmage peut être entièrement incluse dans l’expédition.

#### Scenario: Une réception est déplacée sur le stockage
- **GIVEN** une zone de réception et une zone de stockage disjointes
- **WHEN** la personne tire la réception sur le stockage
- **THEN** la réception garde sa dernière position valide et le bureau signale le chevauchement.

#### Scenario: Deux zones sont contiguës
- **GIVEN** deux zones partagent un bord sans partager leur intérieur
- **WHEN** la personne enregistre le plan
- **THEN** les deux zones sont enregistrées.

#### Scenario: Une station de filmage dépasse de l’expédition
- **GIVEN** une station entièrement incluse dans l’expédition
- **WHEN** l’agrandissement ferait dépasser une partie de la station en travers d’un bord de l’expédition
- **THEN** le bureau conserve l’emprise précédente.
