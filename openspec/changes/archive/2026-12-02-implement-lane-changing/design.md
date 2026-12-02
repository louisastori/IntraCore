# Design

## Context

Les voies reçoivent des identifiants correspondant au côté bas ou haut sur l’axe transversal. La gauche et la droite dépendent de l’orientation et du sens du véhicule.

## Goals / Non-Goals

**Objectifs.** Produire un chemin régulier entre les centres des voies et signaler les demandes qui dépassent les possibilités configurées.

**Hors périmètre.** Réserver l’espace, produire les commandes de vitesse, tester les collisions ou commander un véhicule réel.

## Decisions

- Déterminer le côté à partir de la direction longitudinale et du signe de la normale gauche. La trajectoire reste dans le sens demandé.
- Interpoler le déplacement latéral avec `3t² - 2t³` pour une progression longitudinale linéaire de 0 à 1. Les tangentes aux extrémités sont parallèles à l’allée. Restituer les poses et leur cap.
- Comparer la courbure maximale `6 |décalage| / distance²` à `tan(braquage_maximal) / empattement` pour l’état chargé ou à vide. Vérifier les centres de départ et d’arrivée avec la demi-largeur et la marge saisie.
- Garder le nombre de segments de restitution explicite et borné. Renvoyer une absence de trajectoire si la plage manque de longueur, de largeur ou de capacité de braquage.

## Risks / Trade-offs

- La marge aux centres de voie ne représente pas les coins d’un chariot qui tourne. Le contrôle de l’emprise balayée reste nécessaire avant d’exécuter ce mouvement dans la simulation.
