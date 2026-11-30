# Proposal

## Why

L’éditeur définit les zones de stockage du site. La génération de travées à partir de cotes saisies donnera à la navigation et à la gestion des palettes des emplacements identifiables dans le même repère.

## What Changes

- Configurer un ensemble de racks par zone de stockage avec des cotes explicites, une orientation, des rangées, des travées et les hauteurs des niveaux.
- Calculer et prévisualiser les emplacements dans le bureau, puis enregistrer les paramètres par site. Les emplacements du niveau N0 servent au prélèvement et ceux des niveaux supérieurs à la réserve.
- Refuser une configuration si elle dépasse sa zone ou la hauteur du site, ou si elle occupe un espace déjà réservé à une autre fonction.
- Reporter la création des allées, les règles de circulation et la gestion des palettes aux changements prévus dans la feuille de route.

## Capabilities

### New Capabilities

- `warehouse-racks` permet de générer, prévisualiser et conserver des emplacements de stockage paramétriques.

### Modified Capabilities

- `warehouse-layout` protège les configurations de racks lors des modifications du plan et du site.

## Impact

- Routes REST et stockage local Python, rendu du plan et formulaire dans le bureau Rust.
- Le plan et les cotes réels serviront à configurer et à vérifier le premier site. La proposition couvre les zones rectangulaires et les orientations suivant X ou Y. L’examen du plan déterminera si une implantation exige d’autres formes ou orientations.
