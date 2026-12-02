## Context

Calculer la position d’un outil et les configurations articulaires qui atteignent un point dans le repère du 1B.

## Goals / Non-Goals

Ajouter la cinématique directe et inverse de position du bras 3R. L’orientation de l’outil et la dynamique des moteurs restent hors périmètre.

## Decisions

- POST /api/v1/robotic-arm/forward prend le modèle et les angles et rend les capsules et l’outil. POST /inverse prend le modèle, un point et une référence articulaire facultative.
- Résoudre le plan radial du bras 2R par la loi des cosinus avec les deux signes du coude et des rayons. Filtrer selon les butées et vérifier par cinématique directe. Traiter les solutions singulières avec une valeur de référence dans les butées.
- Référence [Modern Robotics, cinématique inverse des chaînes ouvertes](https://modernrobotics.northwestern.edu/nu-gm-book-resource/inverse-kinematics-of-open-chains/).

## Risks / Trade-offs

Les données et les opérations restent locales.
