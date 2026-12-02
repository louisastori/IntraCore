# Proposal

## Why

IntraCore contrôle déjà les modifications de zones, de racks et d’allées à l’enregistrement. Avant de configurer la navigation, il faut aussi pouvoir vérifier l’ensemble du plan enregistré et retrouver les éléments à corriger.

## What Changes

- Ajouter un diagnostic géométrique par site qui détecte les recouvrements entre zones incompatibles et réutilise les contrôles d’emprise déjà présents.
- Signaler les groupes d’allées séparés et les zones logistiques qui ne touchent aucun couloir. Signaler les éléments manquants dans un site en préparation.
- Afficher le rapport en français depuis le bureau avec les éléments concernés par chaque anomalie. La consultation laisse le site enregistré intact.
- Laisser au futur moteur de navigation les règles de sens, les enveloppes des véhicules et les autorisations de circulation.

## Capabilities

### New Capabilities

- `warehouse-site-validation` établit et présente un diagnostic géométrique du site enregistré.

### Modified Capabilities

## Impact

- Le diagnostic lit les contrats du bâtiment, des zones, des racks et des allées. Il ajoute une lecture REST et une commande dans le bureau.
- La validation du site de référence à l’échelle interviendra après saisie de ses cotes. La station de filmage imbriquée dans l’expédition est un cas valide à couvrir.
