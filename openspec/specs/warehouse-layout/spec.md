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
