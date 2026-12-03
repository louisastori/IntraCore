## ADDED Requirements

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
