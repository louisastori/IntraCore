# Proposal

## Why

Les applications ont besoin d’une représentation commune des sites et de la flotte avant d’échanger des données. Un contrat versionné fixe les noms, les unités et les règles de validation utiles aux changements suivants.

## What Changes

- Définir les sites, leurs dimensions, les catégories de chariot et les poses en coordonnées locales.
- Représenter un état multisite avec des identifiants stables et des références vérifiables de la flotte vers les sites.
- Publier un schéma JSON v1 et un exemple commun aux tests Python et Rust.

## Capabilities

### New Capabilities

- `warehouse-state` — structure versionnée et validée d’un instantané multisite de la flotte.

### Modified Capabilities

## Impact

- Le backend Python valide les données avec Pydantic. Le frontend Rust lit le contrat via Serde.
- Le schéma et l’exemple seront stockés sous `contracts/`. Le changement `implement-api-communication` utilisera ce contrat pour le transport.

## Hors périmètre

- Persistance et édition de sites, gestion du catalogue constructeur et simulation.
- Routes HTTP, échanges WebSocket et écran de supervision.

## Conventions retenues

- Identifiants techniques en minuscules ASCII, lettres et chiffres séparables par des tirets. Les noms affichés acceptent Unicode.
- Coordonnées en mètres dans le repère de chaque site, angles en radians et catégorie représentée par `1B` ou `5`.
