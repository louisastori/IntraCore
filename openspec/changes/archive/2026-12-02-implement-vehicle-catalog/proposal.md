# Proposal

## Why

Les chariots de démonstration portent déjà un identifiant de modèle. Le futur moteur de déplacement devra pouvoir le relier à une fiche configurée qui décrit les dimensions et les performances documentées du véhicule.

## What Changes

- Ajouter un catalogue de profils et une lecture REST pour lister les références et consulter une fiche.
- Proposer deux profils de référence provisoires, Jungheinrich ECE 225 et ETV 216, à partir de fiches constructeur identifiant la configuration. Permettre l’ajout de profils documentés dans la configuration locale.
- Afficher dans le bureau la variante, les valeurs disponibles en unités SI, leur provenance et les champs dont la cote reste à préciser.
- Reporter la création de chariots, la cinématique, les gabarits de passage et la mise en service des profils réels à leurs étapes respectives.

## Capabilities

### New Capabilities

- `vehicle-catalog` permet de consulter des profils de véhicules et leurs caractéristiques sourcées.

### Modified Capabilities

## Impact

- Réutilise les identifiants de modèle et les rôles de simulation de l’instantané v1. Ajoute des fichiers de catalogue versionnés, un schéma Python, un client Rust et le paquet des profils de référence dans le ZIP autonome.
- Le choix des variantes réelles reste à confirmer avec les fiches des chariots de l’entrepôt. Les configurations provisoires sont affichées comme telles.
