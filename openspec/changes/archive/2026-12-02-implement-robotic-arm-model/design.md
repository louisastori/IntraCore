## Context

Décrire la géométrie tridimensionnelle d’un bras de simulation monté sur un chariot 1B.

## Goals / Non-Goals

Ajouter un modèle 3R paramétrable avec deux segments, des limites d’axes et une charge simulée admissible. La cinématique et l’interface sont ajoutées par les étapes qui consomment ce modèle.

## Decisions

- Le repère du véhicule utilise X vers l’avant, Y vers la gauche et Z vers le haut. Le montage est une translation configurée. L’axe de base pivote selon Z et les deux bras pivotent dans le plan radial vertical.
- Les longueurs, rayons, montage, charge et limites sont fournis par configuration typée. Le modèle expose les capsules dans la configuration géométrique de référence et valide les configurations articulaires.
- La démonstration future utilise des valeurs fictives déclarées. Référence théorique des architectures articulées [Modern Robotics](https://modernrobotics.northwestern.edu/nu-gm-book-resource/2-2-degrees-of-freedom-of-a-robot/).

## Risks / Trade-offs

Les données et les opérations restent locales.
