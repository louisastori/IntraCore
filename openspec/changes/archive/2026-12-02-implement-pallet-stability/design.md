## Context

Évaluer l’appui, la charge transmise et le centre de masse statique d’une palette simulée.

## Goals / Non-Goals

Analyser une disposition existante et proposer un mode de placement qui écarte les supports dont la capacité est dépassée ou inconnue. Les efforts dynamiques et les déformations restent hors périmètre.

## Decisions

- POST /api/v1/pallet-packing/stability évalue une disposition. Le calcul propage la masse verticale par fraction de surface de contact du haut vers le bas et expose les masses supportées.
- Refuser un appui incomplet, une intersection, un débordement, une orientation non permise, une masse totale excessive ou une charge au-dessus d’un support sans capacité suffisante. La capacité inconnue n’autorise pas d’empilement sur l’article.
- POST /api/v1/pallet-packing/stable cherche une solution en écartant les placements qui induisent une surcharge. Les positions et charges décrivent un modèle rigide statique.

## Risks / Trade-offs

Les données et les opérations restent locales.
