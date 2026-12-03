# Design

## Context

Le plan v1 enregistre des rectangles par site dans `LayoutFiles`. L’éditeur Rust permet déjà de les tracer et de les modifier à la souris. `VehicleKinematics` intègre vitesse signée et braquage, puis `TrafficController` vérifie l’emprise balayée. Les rapports `TwinEvent` contiennent actuellement un chemin 2D et une durée globale. La supervision de patrouille expose une pose par pas et le chemin demandé pour ce pas.

## Goals / Non-Goals

- Partager les données du plan et la géométrie des chariots entre l’éditeur, la supervision et le rejeu, avec le backend comme source des poses et des décisions de mouvement.
- Traiter la recharge comme un état de simulation avec une durée propre au site. Les historiques d’usage, l’énergie consommée et la modélisation électrique sont hors périmètre.

## Decisions

- Étendre la collection du plan avec `charging`, `charging_bay` et `dock_bay`. Chaque emplacement dispose d’un identifiant, d’un parent, d’une emprise métrique et d’un côté d’accès. L’éditeur déplace les emplacements avec la zone parente en conservant leurs décalages. Le backend valide limites, absence de recouvrement, type de parent et protection des éléments configurés avant l’écriture atomique. Les plans actuels restent lisibles sans ces nouveaux éléments. L’éditeur utilise les gestes de dessin, déplacement et redimensionnement existants et dérive les lignes de guidage à partir de l’emprise et du côté d’accès.
- Utiliser le graphe d’allées pour la route de référence et les zones aménagées pour ses raccordements. Calculer les tronçons droits et les raccordements en arc en tenant compte de l’essieu, de l’empattement, du braquage maximal et du profil en charge ou à vide. Un changement avant/arrière conserve le cap physique, avec une vitesse signée qui passe par zéro. Pour un chariot 1B, réserver le recul à l’aire de manœuvre prévue et respecter les sens du graphe dans les allées. Passer chaque pas par le contrôle des enveloppes et des réservations avant de publier sa pose.
- Envoyer une cible identifiée, des segments futurs et des échantillons de pose horodatés. Les segments distinguent déplacement avant, recul et refus. Le bureau trace la destination et le chemin prévus en pointillés, avec un trajet refusé en rouge, et anime uniquement entre poses acceptées issues de l’intégration. La lecture prend en compte le passage de −π à π. Le même rendu sert à la supervision et aux rapports lorsque les poses détaillées sont disponibles. En leur absence, conserver le rendu des chemins de rejeu existants.
- Ajouter une commande de fin de journée à la session simulée existante. Affecter une place atteignable par ordre stable des chariots et des places, en tenant compte du gabarit et des places déjà attribuées. Une affectation réserve la place jusqu’à sa libération à la reprise de service ou à la fermeture de session. Une fois le chariot arrêté sur la pose de service, le temps simulé détermine le passage de **En charge** à **Charge terminée**. Une session dépourvue de place atteignable expose un motif et conserve une pose autorisée. Garder les affectations et les états de charge dans la session du site.
- Pour le dépôt, distinguer le repère au sol de la palette et la pose de service du chariot. Le scénario calcule l’alignement à partir du profil et de la position de la charge, vérifie le passage du véhicule et de la palette et enregistre le dépôt simulé après l’arrêt. L’occupation initiale des emplacements est fournie au scénario, puis gérée en mémoire pendant le rejeu. Le parcours logistique existant reste disponible pour un quai dépourvu de marquage. Cette extension ajoute au rapport des poses horodatées et les événements de manœuvre sans changer le sens des phases ni l’état du stock enregistré.

## Risks / Trade-offs

- Un angle géométriquement joignable peut ne pas admettre l’arc du profil. Valider le passage entre les poses, conserver le motif du refus et utiliser une emprise dégagée dans la démonstration.
- Le gabarit de charge et la position des fourches influencent la pose du dépôt. Utiliser des cotes explicites par profil et des valeurs fictives pour la démonstration. Un emplacement apparemment assez grand peut être inaccessible selon l’orientation.
- Les places de recharge restent occupées après charge tant que le chariot y stationne. Une place terminée devient réutilisable lorsque sa pose est libérée dans la session.
- Une destination ou réponse appartient à un site et une session. Ignorer les télémétries périmées après bascule de site ou arrêt de session.

## Migration Plan

Distribuer ensemble le backend et le bureau mis à jour. Ajouter une copie de démonstration aménagée dans **Sites de test** du raccourci Windows, avec un quai, une zone de recharge et une jonction dégagée pour le virage progressif. Les modifications de plans réels passent par l’éditeur et son enregistrement habituel. La démonstration utilise un dossier de données isolé afin de pouvoir revenir au paquet local précédent sans conversion des sites de travail.
