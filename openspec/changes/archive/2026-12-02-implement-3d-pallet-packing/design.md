## Context

Placer les unités d’une commande sur un support 3D de dimensions et de charge configurables.

## Goals / Non-Goals

Retourner les boîtes placées et l’identité des unités restantes. Les contributions de charge entre articles sont ajoutées au contrôle de stabilité.

## Decisions

- POST /api/v1/pallet-packing reçoit la limite de palette et au plus 256 unités identifiées avec leurs produits.
- Tester les origines au bord des placements précédents, les rotations permises et l’appui horizontal complet. Choisir la position réalisable la plus basse puis la plus proche de l’origine. Respecter l’ordre d’entrée pour pouvoir repartir d’une séquence de prélèvement.
- Cette heuristique de points candidats est inspirée des principes décrits par [Crainic et al.](https://iris.polito.it/handle/11583/1497436) et peut laisser une unité non placée.

## Risks / Trade-offs

Les données et les opérations restent locales.
