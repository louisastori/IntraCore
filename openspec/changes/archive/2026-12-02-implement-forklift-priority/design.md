# Design

## Context

Le registre d’occupation connaît les engagements encore valides. Une vérification géométrique fournit les contacts simulés des candidats.

## Goals / Non-Goals

**Objectifs.** Donner une priorité stable aux 5 sans déplacer un véhicule ni supprimer un engagement d’un autre véhicule.

**Hors périmètre.** Détecter les cycles d’attente et sélectionner une manœuvre de reprise.

## Decisions

- Valider les identifiants uniques et toutes les fenêtres avant de modifier le registre.
- Classer les propositions par rôle, 5 puis 1B, et par identifiant à égalité. Les propositions avec des contacts détectés retournent un refus avec les motifs transmis.
- Présenter les autres propositions au registre d’occupation. Retourner pour chaque demande son acceptation ou ses véhicules bloquants. Les engagements précédents restent valides jusqu’à libération ou échéance.

## Risks / Trade-offs

- Le contrôle géométrique doit être calculé pour la même scène que les demandes. Le registre représente les engagements, indépendamment de la priorité.
