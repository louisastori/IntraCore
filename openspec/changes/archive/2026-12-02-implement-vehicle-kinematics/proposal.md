# Proposal

## Why

Le catalogue fournit des profils sourcés. La simulation a besoin d’un calcul de déplacement et d’emprise qui utilise une géométrie explicitement configurée.

## What Changes

- Ajouter un moteur cinématique Python déterministe pour un véhicule à essieu directeur avant ou arrière.
- Appliquer des limites de vitesse et de braquage distinctes à vide et en charge.
- Calculer une emprise rectangulaire orientée à partir de l’empattement, de la largeur et des porte-à-faux.
- Exclure les commandes de matériel, les règles de circulation et le calcul des enveloppes balayées de ce changement.

## Capabilities

### New Capabilities

- `vehicle-kinematics` calcule le déplacement et l’emprise d’un véhicule de simulation.

### Modified Capabilities

## Impact

- Réutilise les poses v1 et leurs unités. Le moteur est autonome et sera appelé par l’horloge de simulation.
- Les configurations des chariots réels devront fournir l’essieu directeur, les porte-à-faux et les limites associées au point de référence. Les tests emploient des géométries dédiées.
