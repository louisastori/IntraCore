# Design

## Context

Les décisions identifient les véhicules qui bloquent une demande et les contacts géométriques éventuels.

## Goals / Non-Goals

**Objectifs.** Identifier le groupe bloqué et annuler un engagement futur sans déplacer le chariot.

**Hors périmètre.** Déclencher une marche arrière, confirmer la reprise et retirer une emprise actuellement occupée.

## Decisions

- Construire le graphe orienté des véhicules en attente et retenir les composantes connexes fortes cycliques. Un blocage par un véhicule qui n’attend pas ne constitue pas un cycle.
- Examiner d’abord les 1B puis les 5 dans chaque cycle, avec un départage par identifiant. Le premier véhicule dont des engagements futurs peuvent être libérés donne lieu à une demande de nouveau trajet.
- Conserver les fenêtres déjà commencées. Un cycle sans réservation future à libérer reste signalé.

## Risks / Trade-offs

- Libérer des réservations futures ne suffit pas à prouver qu’un ou plusieurs mouvements peuvent reprendre. Le même contrôle de trafic s’applique aux nouvelles propositions.
