# Design

## Context

`frontend/src/desktop.rs` reçoit les événements du backend et appelle séparément les éditeurs et rapports. Plusieurs modules construisent leur propre `egui::Window`. `desktop/view.rs` affiche le plan dans le panneau central et gère la colonne des sites. La supervision est actuellement un état activé sur la carte de ce panneau.

## Goals / Non-Goals

- Faire de l’en-tête et de la colonne **Sites** le cadre commun des pages. La vue d’ensemble et les pages des huit actions utilisent la même zone centrale.
- Garder les validations des éditeurs et les protections du site actif. Faire défiler les formulaires longs dans la zone centrale et garder les commandes d’enregistrement à portée.
- Limiter les modifications à l’interface et à son assemblage. Les évolutions de la simulation de commande et du pilotage des chariots sont couvertes par `desktop-site-simulations`.

## Decisions

- Le bureau conserve une page active avec son contexte de site. Chaque clic émet une action de navigation. Un seul rendu central affiche la vue d’ensemble ou le contenu de l’éditeur, du rapport ou de la simulation sélectionnée. Les composants des huit actions rendent leur contenu dans un `egui::Ui` fourni par le cadre commun. Les formulaires et commandes existants servent de composants de page.
- Afficher le nom de la page et, pour une action liée à un site, le site concerné. Dans la colonne, réutiliser les libellés existants, indiquer l’action active et ajouter **Vue d’ensemble**. La création peut être ouverte indépendamment du site sélectionné. Les autres actions utilisent le site ou les préconditions déjà exigées, par exemple un plan avec une zone de racks.
- Utiliser un seul passage de navigation pour un changement de page, de site ou de source. Si l’éditeur contient des modifications, conserver la destination demandée et proposer dans le contenu **Enregistrer**, **Abandonner** et **Rester**. Terminer l’enregistrement à partir des réponses du backend et appliquer la destination seulement après succès. La fermeture d’un brouillon sans modification revient directement à la destination.
- Séparer les réponses backend du choix de page. Garder les identifiants de demande et le site lors du chargement, et ignorer pour l’affichage une réponse appartenant à une page quittée ou à un autre site. Conserver les mécanismes de vérification, de relecture et de supervision existants sous leurs pages respectives.
- Réutiliser la hiérarchie visuelle du bureau, avec une commande principale visible pour chaque action et un défilement dans la page à la taille minimale actuelle. La version d’essai Windows est accessible depuis le raccourci unique de l’utilisateur après vérification.

## Risks / Trade-offs

- Les éditeurs flottants ont des contraintes de taille différentes. Tester le plan et les formulaires de racks et d’allées à la taille minimale de la fenêtre, ainsi qu’au format agrandi.
- La création guidée et la future simulation par site touchent une partie des mêmes modules. Reprendre les composants de création guidée disponibles au moment de l’application et conserver l’interface des pages adaptée aux contrôles de simulation à venir.
