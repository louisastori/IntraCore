## Context

Le formulaire Rust demande un identifiant et trois dimensions. Le plan est dessiné dans le panneau central, mais l’édition des zones utilise un formulaire distinct avec quatre valeurs métriques par zone. Le backend sauvegarde les sites, les zones, les racks et les allées dans leurs fichiers v1 et valide leurs dépendances.

## Goals / Non-Goals

- Créer un site et disposer d’un plan utilisable pour la simulation à partir de quatre champs.
- Donner un aperçu à l’échelle avant la création et expliquer comment choisir le plan vierge lorsque le modèle ne tient pas.
- Modifier le plan au pointeur, avec des commandes de déplacement accessibles au clavier et des tailles exprimées en mètres.
- L’import d’un plan et le paramétrage détaillé du matériel font partie de parcours distincts.

## Decisions

- **Plan type** est le choix initial. Après saisie de dimensions positives et finies, il propose la réception à gauche, deux axes principaux, des travées et allées au centre, une station de filmage et l’expédition à droite. Les cotes fictives du modèle sont déclarées, et les moteurs existants calculent les emprises et vérifient leurs jonctions. Si le bâtiment est trop petit pour ces cotes, le formulaire explique le conflit et permet de conserver la saisie en choisissant **Plan vierge**.
- Le bureau envoie un brouillon non persistant au backend pour obtenir l’aperçu. Au moment de créer le site, le backend attribue un identifiant, recalcule et valide le même plan, puis sauvegarde les fichiers existants. Le site entre dans le catalogue et est publié sur le WebSocket après la réussite de ces écritures. En cas d’échec, la saisie reste disponible. Répéter une confirmation dont la réponse a été perdue réutilise le même identifiant de création.
- Le canevas d’édition partage la projection métrique du plan. L’utilisateur choisit un type de zone et trace sa taille au pointeur. Une zone sélectionnée peut être déplacée au pointeur ou au clavier, redimensionnée et retirée. La sélection suit l’identifiant de la zone. Le moteur de validation existant s’applique à l’enregistrement.
- Les données restent en mètres dans l’API v1. Le formulaire de création accepte la virgule décimale. Les champs de coordonnées sont accessibles dans **Réglages avancés**.
- Le canevas conserve la dernière géométrie valide pendant un déplacement ou un redimensionnement qui entre dans une autre zone. Le backend contrôle les mêmes paires avant d’enregistrer le plan. Deux bords peuvent se toucher. Une station entièrement incluse dans l’expédition est autorisée.

## Risks / Trade-offs

- Les cotes d’un modèle générique servent à la simulation. Les dimensions et règles de l’entrepôt réel se renseignent ensuite à partir des mesures du site.
- Le dessin est limité à des zones rectangulaires pour préserver les interactions avec les racks, les allées et la validation géométrique.
