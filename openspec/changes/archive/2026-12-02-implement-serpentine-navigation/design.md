# Design

## Context

Le graphe relie les voies aux axes principaux. Le plan de référence montre des allées internes parallèles et un axe principal à chaque extrémité.

## Goals / Non-Goals

**Objectifs.** Donner aux 1B un ordre vérifiable et un filtre de sens. Signaler les parcours qui n’ont pas de liaison entre deux allées.

**Hors périmètre.** Déclencher des mouvements, vérifier les gabarits et choisir le côté de prélèvement.

## Decisions

- La configuration fournit la liste ordonnée de toutes les allées internes parallèles du site, le sens du premier passage et la voie utilisée pour le parcours. L’alternance s’applique aux deux voies de chaque allée.
- Le sens positif augmente la coordonnée longitudinale. Le filtre refuse les arcs de voie internes qui diminuent la coordonnée dans une allée positive ou l’augmentent dans une allée négative. Les liaisons et les axes principaux restent dans le graphe pour les transitions.
- Le parcours traverse la voie choisie entre ses accès aux axes principaux les plus éloignés. Quand une voie a moins de deux accès, prendre ses extrémités. Relier une sortie à l’entrée suivante par un chemin dont les nœuds intermédiaires sont sur des axes principaux. Retourner une absence de parcours quand la transition est impossible.

## Risks / Trade-offs

- Les ateliers avec plusieurs familles d’allées orientées différemment demanderont des parcours distincts. La configuration actuelle correspond à un bloc de rangées parallèles.
