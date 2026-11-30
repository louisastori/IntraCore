# Design

## Context

Le backend expose sa santé et le frontend ouvre une fenêtre native. Le contrat d’instantané prépare le premier échange de données entre eux. [Spécification de l’état multisite](specs/warehouse-state/spec.md)

## Goals / Non-Goals

Le backend assure la validation métier. Le frontend dispose d’une représentation typée des documents reçus. L’instantané reste un objet de données indépendant de sa future API, des fichiers de sites et de la simulation.

## Decisions

- Le module `intracore.domain` contient des modèles Pydantic immuables. Les dimensions sont finies et strictement positives. Les poses utilisent des coordonnées locales et des valeurs numériques finies. Le nom de site s’affiche en Unicode. Les identifiants stables suivent le motif `^[a-z0-9]+(-[a-z0-9]+)*$`.
- La longueur est portée par l’axe local X et la largeur par Y. L’origine désigne un coin du site et l’angle est mesuré dans le sens trigonométrique depuis X. La validation géométrique des limites de site appartient aux changements géométriques.
- `WarehouseSnapshot` exige la version `"1"` et deux listes. Le backend vérifie les identifiants et références à partir d’ensembles, en temps linéaire. Les tableaux JSON correspondent à des tuples immuables en Python et à des vecteurs Rust.
- Le schéma JSON généré depuis le modèle de validation Python porte l’identifiant `urn:intracore:warehouse-snapshot:1`. Les tests comparent le fichier suivi à la sortie du modèle. Les règles qui relient des éléments entre eux sont exécutées par le backend.
- `frontend/src/domain.rs` représente les types d’échange, avec Serde pour leur lecture et leur écriture. Les deux projets testent une fixture JSON commune dans `contracts/examples/`. Serde JSON est utilisé dans les tests Rust.

## Risks / Trade-offs

- Deux représentations typées peuvent diverger. Une fixture partagée couvre les noms et les types échangés et un test garde le schéma JSON aligné sur la validation Python.
- Ajouter une propriété requise ou changer une unité exige une version de contrat distincte et des tests de compatibilité.
