# Design

## Context

L’instantané v1 porte la flotte initiale. Les profils provisoires du catalogue peuvent être incomplets pour le déplacement. Une session reçoit des paramètres cinématiques explicites.

## Goals / Non-Goals

**Objectifs.** Calculer une suite de poses reproductible avec un pas fixe et consulter le résultat.

**Hors périmètre.** Conduire du matériel, persister les poses simulées, démarrer une boucle selon l’heure du PC ou arbitrer un conflit de circulation.

## Decisions

- L’horloge définit un pas strictement positif en millisecondes et un numéro de pas entier. Le temps simulé se calcule avec le produit du numéro par le pas.
- Un moteur pur reçoit l’état du site, les paramètres par véhicule et les commandes du prochain pas. Une commande absente laisse le véhicule immobile. Il calcule toutes les poses avant de renvoyer le nouvel instantané. Une erreur laisse l’état de départ utilisable.
- Les routes `GET`, `POST`, `DELETE` sous `/api/v1/sites/{site_id}/simulation` consultent, ouvrent ou ferment une session en mémoire. `POST /step` exige l’identifiant de session et le numéro du dernier pas consulté. Le backend valide puis remplace l’état en une opération asynchrone sans attente intermédiaire.
- Les poses initiales proviennent du site sélectionné. Les commandes et les profils doivent viser des véhicules de ce site. Les métadonnées d’API identifient la session.

## Risks / Trade-offs

- Les sessions conservent leur état de départ en mémoire. Configurer un nouveau scénario ouvre une nouvelle session. Les vérifications d’occupation seront ajoutées avant la conduite automatisée du MVP.
