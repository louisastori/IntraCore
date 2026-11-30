# Proposal

## Why

IntraCore doit pouvoir être ouvert sur un PC Windows x64 où Python, uv et Rust ne sont pas installés. Le dossier de distribution regroupe le point d’entrée de bureau et les composants du backend local.

## What Changes

- Produire un dossier Windows autonome avec `IntraCore.exe` à sa racine et son backend embarqué.
- Démarrer automatiquement le backend fourni lorsqu’on ouvre l’exécutable du dossier autonome.
- Documenter la construction du dossier et de son archive ZIP.

## Capabilities

### New Capabilities

- `windows-standalone` — démarrage et fermeture du bureau avec un backend embarqué.

### Modified Capabilities

## Impact

- Dépend du bureau natif, de l’API locale et de la gestion des sites.
- Ajoute PyInstaller à l’environnement de construction Windows. Le lancement de la distribution utilise ses exécutables et ses fichiers inclus.

## Hors périmètre

- Installateur signé, mise à jour automatique et publication distante.
