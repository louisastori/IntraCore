# Design

## Context

Le backend dispose déjà du repère métrique du bâtiment, des emprises des zones et travées et du réseau d’allées avec ses jonctions. Les écritures refusent les configurations qui coupent ces emprises. Un site incomplet et certaines superpositions de zones peuvent néanmoins être enregistrés pendant son édition.

## Goals / Non-Goals

**Objectifs.** Produire un rapport reproductible à partir du site enregistré, identifier les éléments concernés et l’afficher dans le bureau.

**Hors périmètre.** Modifier le plan automatiquement, empêcher l’édition des sites incomplets, valider la circulation d’un véhicule, certifier le bâtiment ou importer un plan coté.

## Decisions

### Contrôles géométriques

Réutiliser les contrôles de limites et de recouvrement des modules de plan, de racks et d’allées. Comparer les zones rectangulaires avec la même tolérance en mètres. Les contacts de bord sont autorisés. Une station de filmage entièrement contenue dans l’expédition est autorisée. Un autre recouvrement d’aire de deux zones est signalé dans le rapport.

Vérifier que le site contient une zone de réception, une zone d’expédition, au moins une travée et un axe principal. Signaler chaque catégorie manquante par un avertissement. Le filmage reste facultatif selon le site.

### Connexions entre les zones et le réseau

Calculer les composantes d’allées à partir des jonctions géométriques enregistrées. Deux axes colinéaires qui partagent une extrémité rejoignent la même composante. Un simple contact par un coin ne relie pas deux couloirs. Lorsque plusieurs groupes subsistent, indiquer les allées de chacun.

Pour la réception et l’expédition, rechercher un bord de longueur positive partagé avec l’emprise d’une allée. La liaison ainsi vérifiée décrit uniquement la disposition du plan.

### Rapport par site

`GET /api/v1/sites/{site_id}/validation` retourne `schema_version`, `site_id` et une liste de diagnostics triée. Chaque diagnostic fournit un code stable, une gravité (`error` ou `warning`), un message en français et des références typées vers les éléments impliqués. Les violations d’emprise sont des erreurs. Les absences et défauts de liaison sont des avertissements. Le backend construit le rapport en mémoire et ne change aucun fichier.

Le client Rust charge le rapport en arrière-plan lorsqu’on sélectionne **Vérifier le plan**. Le rapport affiche ses messages et les éléments concernés. Refermer le rapport ou changer de site invalide les réponses en cours.

## Risks / Trade-offs

- Une liaison géométrique ne tient pas compte du gabarit, du sens ou de la manœuvre des chariots. Ces contrôles dépendront du graphe et des modèles de véhicules.
- Le site de référence sera vérifié avec ses cotes métriques. Les tests emploient des cotes fictives pour couvrir les cas.
