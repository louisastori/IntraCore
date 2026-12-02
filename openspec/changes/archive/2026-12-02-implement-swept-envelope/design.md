# Design

## Context

Le véhicule est décrit par quatre coins autour de son essieu fixe. La marge de contournement dépend de la rotation et de la distance des coins à cet essieu.

## Goals / Non-Goals

**Objectifs.** Représenter l’ensemble des empreintes entre des poses successives et borner le coût du calcul.

**Hors périmètre.** Détecter les collisions et réserver une zone. Déduire une courbe de position à partir de deux poses.

## Decisions

- Entre deux poses, interpoler linéairement le point de référence et tourner sur le plus court arc angulaire. Le consommateur donne les poses intermédiaires nécessaires pour décrire une trajectoire courbe.
- Calculer l’enveloppe convexe des coins de départ et d’arrivée. La rotation d’un coin à distance `r` peut s’écarter de la corde d’au plus `r × angle² / 8`, par la borne d’erreur de l’interpolation linéaire. Ajouter cette marge, la marge saisie et leur expansion carrée avant le calcul de l’enveloppe.
- Conserver une enveloppe par segment avec son rectangle englobant. Une pose unique produit une empreinte statique. Rejeter une liste vide, une marge négative ou des résultats non représentables.

## Risks / Trade-offs

- L’expansion carrée est conservative. Elle peut inclure une partie d’espace inutilisée, surtout sur un grand pas de rotation. Des poses intermédiaires resserrent les enveloppes.
