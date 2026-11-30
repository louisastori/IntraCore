# Proposal

## Why

Le bureau doit afficher un point de départ utilisable dès l’ouverture. Une vue de supervision simple remplace la fenêtre vide et prépare les prochains écrans.

## What Changes

- Ouvrir une démonstration fictive avec sélecteur de sites, plan 2D et inspection des véhicules.
- Permettre de consulter l’état du backend local et d’indiquer sa disponibilité.
- Mettre à jour l’exécutable de développement `IntraCore.exe` à la racine et conserver un démarrage indépendant du backend.

## Capabilities

### New Capabilities

- `desktop-workspace` — présentation et navigation initiales du bureau.

### Modified Capabilities

## Impact

- Dépend des modèles et des transports existants. Le rendu natif reprend la palette sombre et les accents cyan et ambre des maquettes Stitch.
- La démonstration reste disponible pendant les indisponibilités du backend.

## Hors périmètre

- Édition persistante des sites, génération des racks et simulation.
- Assemblage de la distribution Windows autonome.
