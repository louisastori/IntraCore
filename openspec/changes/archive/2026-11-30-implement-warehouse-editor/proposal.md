# Proposal

## Why

Le site possède déjà ses dimensions et sa configuration locale. Il lui faut un plan modifiable pour placer les zones de réception, d’expédition, de stockage et les obstacles.

## What Changes

- Afficher et éditer des zones rectangulaires sur le plan d’un site.
- Enregistrer chaque plan séparément et vérifier ses limites au moment de la sauvegarde.
- Préparer les emplacements qui serviront aux générateurs de racks et d’allées.

## Capabilities

### New Capabilities

- `warehouse-layout` — édition et stockage d’un plan local par site.

### Modified Capabilities

## Impact

- Dépend de la gestion des sites et du repère métrique existant.
- Le plan et les cotes réels de l’utilisateur serviront ensuite à renseigner le site.

## Hors périmètre

- Import automatisé de fichiers CAO, génération des racks et validation des règles de circulation.
