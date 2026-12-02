# Warehouse Layout

## ADDED Requirements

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
