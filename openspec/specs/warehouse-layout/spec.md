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
