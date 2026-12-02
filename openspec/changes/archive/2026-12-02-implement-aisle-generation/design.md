# Design

## Context

Le plan v1 décrit des rectangles dans un repère métrique dont l’origine est en bas à gauche. Le moteur de racks calcule les empreintes des travées à l’intérieur des zones de stockage. Le bureau Rust affiche les deux et peut les modifier depuis le backend local.

Le schéma fourni place la réception à gauche, un axe principal vertical de chaque côté des racks horizontaux, et l’expédition à droite. Les allées transversales débouchent sur les axes principaux. Une croix indique le filmage dans la zone d’expédition. Le tracé « Flux logistique » sous le bâtiment représente l’ordre du flux et reste une annotation du schéma.

## Goals / Non-Goals

**Objectifs.** Reproduire la disposition des couloirs à partir des cotes du plan, calculer les voies virtuelles et les jonctions, protéger le réseau enregistré lors des modifications du site et le rendre lisible dans le bureau.

**Hors périmètre.** OCR ou import CAO, estimation des cotes depuis les pixels, allées obliques, calcul des trajectoires, sens autorisé par catégorie, contrôle des manœuvres, états de supervision et simulation du filmage.

## Decisions

### Décrire les allées par leur axe et leur largeur

Chaque allée porte un identifiant unique dans le site, un type `internal` ou `main`, deux points dans le repère du site et une largeur en mètres. Les deux points définissent un axe horizontal ou vertical de longueur positive. Normaliser l’ordre des points vers les coordonnées croissantes. Centrer l’emprise rectangulaire sur l’axe, en conservant ses extrémités, puis la diviser en deux voies de largeur égale. Donner aux voies un identifiant stable dérivé de l’allée et de leur côté. Le résultat décrit leur position géométrique.

Une paire d’allées perpendiculaires forme une jonction si leurs emprises partagent une surface ou un bord de longueur positive où débouche l’une des allées. L’emprise de jonction contient soit un rectangle, soit le segment de contact. Un contact par un seul point ou un espace entre les deux allées laisse les emprises séparées. Les jonctions portent les deux identifiants d’allée et un identifiant dérivé de la paire triée. Refuser les recouvrements d’aire entre allées parallèles. Le futur graphe pourra utiliser les emprises et distinguer un débouché du partage de surface.

### Valider la géométrie à chaque écriture

Contrôler les bornes du bâtiment et le recouvrement d’aire des allées avec les travées, les obstacles, les zones de réception et d’expédition et les stations de filmage. La zone de stockage reste l’emprise de référence des rangées et peut inclure leurs allées. Autoriser les contacts de bord. Renvoyer les identifiants en conflit dans l’erreur.

Utiliser le même calcul avec les données proposées par les routes de plan, de site ou de racks. Vérifier la configuration résultante avant toute écriture afin que les fichiers du plan, des racks et des allées restent cohérents. Connecter les validations dans l’assemblage ASGI et garder le calcul hors des modules HTTP. Réutiliser l’écriture atomique pour le document d’allées.

### Exposer et afficher le réseau

Le backend expose `GET`, `PUT` et `POST /preview` sous `/api/v1/sites/{site_id}/aisles`. Le `PUT` remplace la liste d’allées du site, ce qui permet aussi d’en retirer. Le corps d’écriture contient `schema_version`, `site_id` et `aisles`. La réponse fournit les allées calculées avec leurs emprises et voies, ainsi que la liste des jonctions. Un site sans configuration retrouve un réseau vide. Le formulaire Rust s’appuie sur le client asynchrone utilisé pour les racks et annule les prévisualisations périmées.

Afficher les allées internes en anthracite avec un contour lisible sur le fond du plan. Afficher les axes principaux en rouge, les travées en vert et les zones de réception et d’expédition en bleu, avec leurs libellés. Ajouter `wrapping` aux catégories du plan et dessiner une croix dans son rectangle. Les plans déjà enregistrés restent lisibles. Un plan contenant la nouvelle catégorie nécessite la version du bureau qui la prend en charge.

## Référence pour la supervision dynamique

| Couleur ou symbole demandé | Signification |
| --- | --- |
| Jaune | Chariot 1B |
| Violet | Chariot 5 |
| Orange | Zone temporairement réservée |
| Rouge vif | Obstacle ou zone bloquée |
| Gris | Emplacement de palette vide |
| Vert foncé | Emplacement de palette occupé |
| Flèche | Sens de déplacement |
| Ligne pointillée | Trajectoire planifiée |
| Cercle | Enveloppe de manœuvre |
| Triangle | Alerte de supervision |

Le flux métier décrit suit la réception depuis l’usine, le stockage, le prélèvement par les 1B avec bras robotisé, le réapprovisionnement de N0 par les chariots 5, le filmage, puis l’expédition vers les magasins. Les emplacements au sol servent au prélèvement et les niveaux hauts à la réserve accessible par les chariots 5. L’affectation monoréférence au rack sera précisée avec le modèle de stockage.

## Risks / Trade-offs

- Les largeurs utilisables, les reculs, les cotes des rangées et la position exacte du filmage devront être fournis pour la reproduction du site de référence. Les tests emploient des cotes fictives propres aux scénarios.
- La jonction décrit un contact géométrique dans la simulation. Les règles de dégagement, de sens et de priorité seront définies avec la navigation et les véhicules.
