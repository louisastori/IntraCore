# Proposal

## Why

La démonstration doit pouvoir servir de point de départ à un entrepôt configuré. L’utilisateur doit aussi pouvoir ajouter d’autres sites et retrouver leurs dimensions après un redémarrage.

## What Changes

- Charger la démonstration au démarrage d’un espace de travail neuf.
- Ajouter la création, la consultation et la modification des sites dans le backend local et dans le bureau.
- Enregistrer les changements directement dans le site sélectionné, y compris dans la démonstration.
- Publier le nouvel instantané après un enregistrement réussi.

## Capabilities

### New Capabilities

- `site-management` — création et édition persistante de la configuration multisite.

### Modified Capabilities

## Impact

- Dépend de l’instantané v1, des transports locaux et du bureau natif.
- Le stockage local peut être redirigé pour les environnements de développement et de test.

## Hors périmètre

- Édition des racks, allées, zones et obstacles.
- Suppression de sites et partage de configuration entre postes.
