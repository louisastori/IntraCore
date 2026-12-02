# warehouse-racks Specification

## Purpose

Calculer des emplacements de prélèvement et de réserve à partir des cotes d’une zone de stockage, puis retrouver ces emplacements dans le plan du site.

## Requirements

### Requirement: Generate deterministic rack bays
Le backend SHALL générer le nombre demandé de travées dans chaque rangée, en utilisant les dimensions, écarts, décalages et l’orientation fournis en entrée. Chaque travée SHALL avoir un identifiant déterministe dans le site.

#### Scenario: Travées alignées sur X
- **GIVEN** une zone dont le coin bas gauche est (10 m, 20 m), deux rangées de trois travées de 2 m par 1 m, des écarts de 0,5 m entre travées et 2 m entre rangées, et des décalages de 1 m suivant X et 0,5 m suivant Y
- **WHEN** la génération est demandée suivant X
- **THEN** elle renvoie six empreintes de 2 m sur X et 1 m sur Y, aux abscisses 11 m, 13,5 m et 16 m et aux ordonnées 20,5 m et 23,5 m.

#### Scenario: Travées alignées sur Y
- **GIVEN** les mêmes cotes qu’au scénario précédent et une zone assez grande pour les deux orientations
- **WHEN** la génération est demandée suivant Y
- **THEN** elle renvoie six empreintes de 1 m sur X et 2 m sur Y, aux abscisses 11 m et 14 m et aux ordonnées 20,5 m, 23 m et 25,5 m.

### Requirement: Distinguish picking and reserve levels
Chaque travée SHALL contenir un emplacement de prélèvement N0 à 0 m et un emplacement de réserve pour chaque hauteur supérieure explicitement fournie. Le backend SHALL rejeter les hauteurs hors du site, répétées ou désordonnées.

#### Scenario: Trois niveaux
- **GIVEN** les hauteurs 0 m, 1,4 m et 2,8 m dans un site haut de 4 m
- **WHEN** le backend génère une travée
- **THEN** la travée contient N0 pour le prélèvement, puis N1 et N2 pour la réserve, aux hauteurs indiquées.

### Requirement: Preserve valid rack placement
Le backend SHALL rejeter une empreinte qui dépasse sa zone ou recouvre une autre travée, un obstacle, une zone de réception ou une zone d’expédition. Le backend SHALL accepter un contact de bords sans recouvrement. Le nombre d’emplacements générés SHALL rester inférieur ou égal à 10 000 par site.

#### Scenario: Réduction de la surface libre
- **GIVEN** une implantation valide déjà enregistrée et un plan contenant un obstacle
- **WHEN** une nouvelle implantation place une travée sur l’obstacle
- **THEN** l’API retourne un conflit et conserve l’implantation précédente.

### Requirement: Preview and retain per-site patterns
Le bureau SHALL permettre de prévisualiser, d’enregistrer et de retirer une configuration de racks pour une zone de stockage enregistrée. Une prévisualisation SHALL conserver les données enregistrées. Les paramètres et emplacements enregistrés SHALL rester accessibles pour le même site après redémarrage.

#### Scenario: Prévisualiser puis enregistrer
- **GIVEN** une zone sans configuration et un autre site ouvert auparavant
- **WHEN** l’utilisateur prévisualise six travées, puis ferme le formulaire
- **THEN** les six travées sont visibles pendant la prévisualisation et aucun emplacement n’est enregistré.
- **WHEN** l’utilisateur enregistre ensuite une configuration valide et redémarre le bureau
- **THEN** la configuration et les emplacements réapparaissent sur le site concerné uniquement.

### Requirement: Keep aisle space clear when configuring racks
Le backend SHALL refuser une configuration de racks dont une travée recouvre une allée déjà enregistrée. Le bureau SHALL afficher les empreintes des travées enregistrées en vert.

#### Scenario: Rangée déplacée vers une allée enregistrée
- **GIVEN** une allée enregistrée et une rangée de travées visibles en vert à côté de cette allée
- **WHEN** un changement de décalage place une travée dans l’emprise de l’allée
- **THEN** le changement de racks est refusé et l’implantation précédente est conservée.
