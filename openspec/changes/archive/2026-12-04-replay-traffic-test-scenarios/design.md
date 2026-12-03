# Design

## Context

Le rejeu de commande repose sur `TwinPanel` et `TwinReplay`. Les poses et décisions de trafic proviennent de `TrafficController` dans `simulation_sessions.py`. Le cadre de navigation du bureau peut afficher les deux types de contenu sous la même page.

## Goals / Non-Goals

- Calculer une série finie de pas reproductibles à partir des données du site sélectionné et de son plan.
- Conserver la supervision en direct et le cycle de vie de ses sessions dans leurs routes actuelles. La préparation des données concerne uniquement l’espace de test Windows.

## Decisions

- Charger les scénarios depuis un document JSON versionné par site à côté de l’état du backend, indexé par l’identifiant du site. Chaque entrée contient un identifiant, un libellé, un nombre maximal de pas entre 1 et 48 et une option d’arrêt au premier refus. L’absence de document correspond à une liste vide. Ce document dédié permet de conserver la compatibilité des instantanés de site existants.
- Ajouter `GET /api/v1/sites/{site_id}/simulation/scenarios` pour découvrir les options et `POST /api/v1/sites/{site_id}/simulation/scenarios/{scenario_id}/replay` pour calculer un rejeu JSON versionné. La réponse comprend le site et le scénario, la durée du pas de 250 ms, la pose initiale et les poses et décisions de trafic classées par pas. Une demande pour un site ou scénario inconnu reçoit HTTP 404. Un jeu de données incompatible reçoit une erreur explicite. Calculer le rejeu hors de la boucle réseau et borner le nombre de pas côté backend.
- Réutiliser la construction du moteur et le calcul d’un pas du pilotage existant avec un état de simulation local à la requête. Chaque rejeu repart du site enregistré et de ses obstacles. La variante **Arrêt avant collision** utilise une barrière permettant plusieurs pas d’approche et garde la trame produite par le premier refus. Le calcul à la demande permet d’utiliser le plan du site et de relire une séquence identique tout en laissant la supervision en direct indépendante.
- Ajouter le scénario de trafic comme option dans `TwinPanel`. Garder la récupération de la liste de trafic indépendante du chargement des commandes. Pour un site d’essai sans commande, sélectionner le scénario disponible dès le chargement de la liste, puis attendre **Lancer**. Associer chaque réponse au site et à la sélection qui l’ont demandée. Utiliser les primitives du plan et les couleurs de la supervision pour dessiner les poses et les refus. La lecture avance à la vitesse simulée, s’arrête sur la dernière trame et conserve son alerte jusqu’à un nouveau rejeu ou une nouvelle sélection.
- Versionner la préparation des deux jeux d’essai. Préparer les fichiers de site, véhicules, allées et obstacle sur une copie de l’espace de test, avec le document de scénarios de chaque site. Tester les deux cas dans le paquet Windows avec le raccourci unique avant de le pointer sur le nouveau jeu de données.

## Risks / Trade-offs

- Un écran de simulation peut recevoir une réponse après un changement de site. Invalider les demandes et le contenu du site quitté au changement de sélection et tester la réponse tardive.
- Le mouvement et ses alertes dépendent du plan du site. Tester la configuration initiale générée, les distances d’approche et l’absence de contact au pas du refus. Les dimensions utilisées sont celles du profil simulé.
- Un calcul borné garde le rejeu de ces essais courts disponible en mémoire. La limite de pas est validée au chargement du scénario.

## Migration Plan

Déployer le bureau et le backend ensemble dans un paquet Windows local. Préparer le profil **Sites de test** hors du dossier utilisé par les instances ouvertes, puis mettre à jour le raccourci après vérification. Pour revenir au comportement précédent, le lanceur peut rouvrir le paquet et le jeu de données précédents.
