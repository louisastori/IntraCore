## Context

Identifier les palettes monoproduit reçues dans chaque site et connaître leurs quantités disponibles.

## Goals / Non-Goals

Enregistrer les réceptions, leurs dimensions et leur SKU. Les affectations et mouvements font l’objet du changement de stockage.

## Decisions

- GET et POST /api/v1/sites/{site_id}/pallets utilisent un fichier versionné par site, adjacent au fichier de sites.
- Une palette reçue a un identifiant unique dans le site, un SKU du catalogue, une quantité entière positive et une enveloppe en mètres.
- Les mutations de stock ont lieu dans la boucle serveur locale sans attente entre lecture et écriture atomique.

## Risks / Trade-offs

Les données et les opérations restent locales.
