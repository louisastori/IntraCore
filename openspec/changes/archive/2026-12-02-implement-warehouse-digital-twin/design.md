## Context

Rejouer les six étapes de préparation d’une commande et mesurer ce que la simulation a effectivement réalisé.

## Goals / Non-Goals

Intégrer réception, réserve, réapprovisionnement, prise d’articles, palettisation, filmage et expédition dans une simulation à événements. Ajouter dans le bureau une démonstration rejouable avec plan, événements et mesures. Donner aussi accès au scénario d’un site configuré via l’API.

## Decisions

- Le scénario clone l’inventaire et applique des actions à temps logique à partir du plan, des modèles et des paramètres SI fournis. Le 5 suit le graphe bidirectionnel et le 1B l’itinéraire dirigé. La prise utilise la géométrie N0 et la cinématique du bras, le dépôt utilise le placement stable.
- Les mouvements de ce scénario sont séquentiels et mesurés sur le graphe des voies. Les manœuvres continues et les interactions entre chariots restent accessibles dans la supervision de trafic. Le centre de la voie le plus proche sert de point d’accès aux zones.
- Une étape impossible expose son motif et ne programme aucune expédition. Les statistiques distinguent les trajets simulés, les palettes, les unités et les commandes. La démonstration fournie a des cotes fictives et ne modifie pas les sites persistés.

## Risks / Trade-offs

Les données et les opérations restent locales.
