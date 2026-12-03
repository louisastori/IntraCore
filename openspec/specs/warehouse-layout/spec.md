# warehouse-layout Specification

## Purpose

Permettre de consulter et de modifier les zones métriques d’un site dans le bureau, avec un enregistrement local par entrepôt.

## Requirements

### Requirement: Editable layout elements
Le plan SHALL contenir des zones rectangulaires identifiées pour la réception, l’expédition, le stockage et les obstacles. Le bureau SHALL permettre d’ajouter, de modifier et de retirer une zone dans le brouillon, puis de prévisualiser son emplacement.

#### Scenario: Modifier une zone
- **GIVEN** un site est sélectionné et son plan est ouvert
- **WHEN** l’utilisateur modifie une coordonnée ou une dimension d’une zone
- **THEN** le plan prévisualise cette zone selon le repère du site.

### Requirement: Per-site storage
Le backend SHALL exposer un plan v1 distinct par site et fournir une liste vide pour un site sans plan enregistré.

#### Scenario: Plan disponible après redémarrage
- **GIVEN** un site et un plan valides
- **WHEN** le plan est enregistré puis le backend redémarré
- **THEN** le même plan est retourné pour ce site.

### Requirement: Respect site boundaries
Le backend SHALL rejeter les identifiants de zones en double, les dimensions non positives et les rectangles hors du périmètre du site. Une réduction des dimensions du site SHALL préserver son plan existant.

#### Scenario: Zone hors limites
- **GIVEN** un plan enregistré
- **WHEN** l’utilisateur soumet un rectangle qui dépasse les limites
- **THEN** le backend retourne une erreur et conserve le plan précédent.

#### Scenario: Réduction incompatible
- **GIVEN** un plan contient une zone proche du bord
- **WHEN** le site est réduit au point de couper cette zone
- **THEN** le backend refuse les nouvelles dimensions et conserve la configuration.

### Requirement: Protect configured rack placements when editing the plan
Une modification du plan ou des dimensions du site SHALL vérifier les configurations de racks enregistrées. Une zone configurée SHALL conserver son identifiant et son type tant que sa configuration est présente.

#### Scenario: Déplacement compatible
- **GIVEN** une zone et une configuration enregistrées
- **WHEN** la zone est déplacée de 2 m suivant X sans provoquer de dépassement ni de recouvrement
- **THEN** les travées sont décalées de 2 m et conservent leurs identifiants.

#### Scenario: Zone configurée supprimée
- **GIVEN** une zone avec une configuration enregistrée
- **WHEN** l’utilisateur tente de supprimer cette zone avant de retirer la configuration
- **THEN** le backend retourne HTTP `409` et garde le plan et la configuration.

#### Scenario: Bâtiment devenu trop bas
- **GIVEN** une configuration dont le niveau supérieur est à 2,8 m
- **WHEN** l’utilisateur réduit la hauteur du bâtiment à 2,7 m
- **THEN** le backend retourne HTTP `409` et conserve les dimensions précédentes.

### Requirement: Show logistical areas and wrapping station
Le plan SHALL prendre en charge une zone de filmage rectangulaire dans le repère du site. Le bureau SHALL afficher la réception et l’expédition en bleu avec leurs libellés, et représenter la station de filmage par une croix dans son emprise.

#### Scenario: Filmage dans la zone d’expédition
- **GIVEN** une zone d’expédition et une station de filmage dessinée à l’intérieur
- **WHEN** le plan est enregistré puis rouvert
- **THEN** une croix repère le filmage dans la zone d’expédition bleue.

### Requirement: Protect aisle geometry when editing the site
Les modifications du plan ou des dimensions du site SHALL préserver toutes les emprises des allées enregistrées.

#### Scenario: Redimensionnement incompatible
- **GIVEN** un axe principal enregistré à proximité d’un bord du bâtiment
- **WHEN** une réduction du bâtiment ferait dépasser l’emprise de cet axe
- **THEN** la modification est refusée et le site et le réseau précédents restent disponibles.

#### Scenario: Obstacle placé sur un axe
- **GIVEN** un axe principal enregistré
- **WHEN** l’utilisateur déplace un obstacle de façon à recouvrir une partie de l’axe
- **THEN** la modification du plan est refusée et le plan précédent reste disponible.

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

### Requirement: Edit a charging area and its parking positions
Le plan SHALL permettre de dessiner et redimensionner une zone de recharge et ses places à la souris. Le plan SHALL afficher les places et leur sens d’accès. Le backend SHALL vérifier que les places sont entièrement dans la zone, distinctes et hors des obstacles et travées.

#### Scenario: Zone de recharge créée sur le plan
- **GIVEN** une surface libre sur le plan d’un site
- **WHEN** l’utilisateur dessine la zone de recharge, ajoute deux places et enregistre
- **THEN** les deux places réapparaissent au rechargement du site, avec l’orientation d’accès choisie.

#### Scenario: Une place dépasse de la zone de recharge
- **GIVEN** une zone de recharge enregistrée avec des places
- **WHEN** l’utilisateur réduit la zone au point de couper une place ou superpose les deux places
- **THEN** le logiciel indique les emplacements en conflit et refuse l’enregistrement sans altérer le plan précédent.

### Requirement: Edit and display reverse docking guides
Le plan SHALL permettre d’ajouter des emplacements de palette avec deux lignes de guidage parallèles, un repère d’arrêt et une flèche de marche arrière. Chaque emplacement SHALL être rattaché à un quai de réception ou d’expédition, porter une orientation et rester dans les limites du quai hors autres emplacements et filmage.

#### Scenario: Repères visibles sur un quai
- **GIVEN** un quai d’expédition sur le plan
- **WHEN** l’utilisateur ajoute deux emplacements et en choisit le côté d’accès à la souris
- **THEN** l’éditeur et la vue du site affichent les lignes, les repères d’arrêt et les flèches dans le bon sens après enregistrement et réouverture.

#### Scenario: Un emplacement coupe la station de filmage
- **GIVEN** une station de filmage présente dans la zone d’expédition
- **WHEN** l’utilisateur soumet un emplacement de palette qui recouvre cette station
- **THEN** le backend refuse le plan et indique les deux éléments concernés.

#### Scenario: Plan antérieur sans marquage ni recharge
- **GIVEN** un site enregistré avant l’ajout de ces éléments
- **WHEN** l’utilisateur ouvre puis enregistre son plan sans ajouter de zone de recharge ou d’emplacement de quai
- **THEN** les zones existantes sont conservées et le plan s’affiche normalement.
