# Design

## Context

Une réservation comprend une enveloppe et une fenêtre simulée en millisecondes.

## Goals / Non-Goals

**Objectifs.** Préserver les engagements existants en cas de conflit et obtenir les identifiants qui bloquent la demande.

**Hors périmètre.** Modifier une pose, donner une priorité à une catégorie et réserver des créneaux sur du matériel.

## Decisions

- Tenir un registre mémoire par site. Les fenêtres sont semi-ouvertes `[start_ms, end_ms[` de durée strictement positive.
- Un remplacement d’un véhicule est évalué contre toutes les réservations des autres véhicules. Déclarer un conflit si temps et polygone se recouvrent. Conserver l’ancien état si au moins un conflit survient.
- Avancer l’heure du registre de façon monotone, expirer les fenêtres terminées et refuser les nouvelles fenêtres qui commencent dans le passé. Permettre une libération explicite.

## Risks / Trade-offs

- Des enveloppes conservatrices peuvent réserver plus d’espace que le véhicule en occupera. Les sous-pas peuvent réduire cette marge.
