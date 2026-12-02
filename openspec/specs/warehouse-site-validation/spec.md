# warehouse-site-validation Specification

## Purpose

Présenter les problèmes de géométrie et de liaison entre les éléments enregistrés pour aider à préparer la navigation simulée.

## Requirements

### Requirement: Describe geometry conflicts with affected elements
Le backend SHALL signaler les violations d’emprise et les recouvrements d’aire des zones du plan, avec des références vers les éléments concernés. Le contact de bords et une station de filmage entièrement contenue dans l’expédition SHALL être acceptés.

#### Scenario: Zones incompatibles et station correctement placée
- **GIVEN** un obstacle recouvre une partie de la réception et une station de filmage est entièrement contenue dans l’expédition
- **WHEN** l’utilisateur vérifie le plan
- **THEN** le rapport contient une erreur identifiant l’obstacle et la réception, et ne signale aucun recouvrement pour la station de filmage.

### Requirement: Report missing and disconnected site elements
Le backend SHALL signaler l’absence de réception, d’expédition, de travées ou d’axe principal, et présenter les groupes d’allées qui ne se rejoignent pas. Il SHALL signaler les zones de réception ou d’expédition qui ne partagent aucun bord de longueur positive avec une allée.

#### Scenario: Un réseau et une zone restent isolés
- **GIVEN** deux groupes d’allées séparés et une zone de réception au contact d’un de ces groupes par un coin uniquement
- **WHEN** le rapport est calculé
- **THEN** les références d’allées distinguent les deux groupes et un avertissement identifie la réception.

#### Scenario: Site en préparation
- **GIVEN** un site sans zones, sans travées et sans allées enregistrées
- **WHEN** le rapport est calculé
- **THEN** quatre avertissements indiquent les éléments absents et le site reste consultable et modifiable.

### Requirement: Open a read-only report for the selected site
Le bureau SHALL afficher un rapport de validation pour le site sélectionné. Les résultats SHALL rester propres au site de la demande et le diagnostic SHALL conserver toutes les données enregistrées.

#### Scenario: Changement de site pendant la vérification
- **GIVEN** un rapport est demandé pour le premier site
- **WHEN** l’utilisateur sélectionne le deuxième site et le premier rapport arrive
- **THEN** le bureau n’affiche pas le premier rapport sur le deuxième site.
