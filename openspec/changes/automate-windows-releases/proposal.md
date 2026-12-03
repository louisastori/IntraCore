## Why

GitHub Actions teste déjà le backend Python et le bureau Rust. Le workflow a réussi pour le commit de `v0.1.0`. La construction, la vérification et la mise à disposition du ZIP Windows sont aujourd’hui réalisées depuis le poste de développement.

## What Changes

- Ajouter la validation stricte OpenSpec aux contrôles de GitHub Actions et les réutiliser lors d’une livraison.
- Construire le ZIP Windows x64 dans GitHub Actions, vérifier que le backend embarqué répond après extraction et calculer son empreinte SHA-256.
- Autoriser un essai manuel qui produit le ZIP comme artefact GitHub Actions.
- Publier le ZIP et son empreinte sur GitHub Releases lorsqu’un tag de version `vX.Y.Z` est poussé sur un commit de `main` dont les contrôles réussissent.

## Capabilities

### New Capabilities

- `windows-release-automation` — Construction, validation et publication du ZIP Windows depuis GitHub Actions.

### Modified Capabilities

- `repository-quality-checks` — Validation OpenSpec et réutilisation des contrôles sur le commit livré.

## Impact

Le changement porte sur les workflows GitHub Actions, le contrôle du ZIP extrait et les commandes de livraison du README. Il réutilise le script `scripts/build-windows.ps1` et le format du ZIP Windows autonome. Le dépôt GitHub est la destination proposée pour le bureau Windows. Le serveur MySQL local et la migration vers une plateforme d’hébergement sont hors périmètre.
