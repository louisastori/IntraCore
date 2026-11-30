# Design

## Context

Le plan v1 enregistre des rectangles dans un repère métrique partagé avec la flotte. Une zone `rack_area` représente une emprise de stockage. La simulation a besoin des travées et niveaux qu’elle contient, avec des identifiants stables et des coordonnées calculées dans ce même repère.

## Goals / Non-Goals

**Objectifs.** Générer les emplacements en Python, les prévisualiser dans le bureau Rust et conserver les paramètres propres à chaque zone. Une édition incompatible du plan conserve les données précédentes.

**Hors périmètre.** Import de plans, orientations obliques, géométrie des allées, validation des dégagements de circulation, capacité de charge et affectation des palettes.

## Decisions

### Décrire une implantation par ses cotes

Une configuration comporte l’orientation (`x` ou `y`), le nombre de rangées et de travées par rangée, la longueur et la profondeur d’une travée, l’écart entre travées, l’écart entre rangées, les décalages X et Y depuis le coin bas gauche de la zone et la liste des hauteurs des niveaux en mètres. Les deux écarts et les décalages sont non négatifs. Les dimensions sont strictement positives. Les comptes sont des entiers positifs. Les valeurs sont saisies à partir des cotes du site. La liste des hauteurs commence à 0 et augmente strictement. La dernière hauteur doit rester dans la hauteur du bâtiment.

Pour une orientation X, la longueur des travées suit X et les rangées se répètent sur Y. L’orientation Y échange ces deux axes. À partir du coin de la zone et des décalages, ajouter `indice_travée × (longueur + écart_travées)` selon l’axe des travées et `indice_rangée × (profondeur + écart_rangées)` selon l’autre axe. La réponse fournit les empreintes des travées et leurs niveaux ordonnés. Les identifiants de travée associent l’identifiant de la zone aux indices de rangée et de travée à partir de 1. Les niveaux sont identifiés par N0, N1 et les indices suivants au sein de chaque travée.

Vérifier l’emprise de la configuration avant de produire les positions. Comparer les empreintes des travées avec celles des autres configurations et des zones de réception, d’expédition et d’obstacle. Des bords qui se touchent sans intersection d’aire sont autorisés. Limiter le nombre d’emplacements générés à 10 000 par site pour borner les calculs et la réponse, en vérifiant les produits des compteurs avant la génération.

### Préserver le plan v1

Sous `/api/v1/sites/{site_id}/rack-patterns`, `GET` retourne les paramètres et leurs résultats pour le site. `POST /{zone_id}/preview` calcule le résultat avec les autres configurations enregistrées du site. `PUT /{zone_id}` applique les mêmes contrôles et sauvegarde la configuration, puis renvoie le résultat. `DELETE /{zone_id}` retire la configuration. Les réponses incluent l’identifiant du site et de la zone concernés. Les entrées invalides retournent une erreur HTTP `422`, les conflits avec le plan ou les configurations existantes une erreur HTTP `409` et les sites ou zones inexistants une erreur HTTP `404`.

Persister les paramètres dans un document local v1 par site, distinct du contrat de plan. Réutiliser l’écriture atomique. Lors d’une écriture du plan ou d’un changement des dimensions du site, revalider les configurations enregistrées contre l’état proposé avant écriture. Une zone configurée doit être libérée de sa configuration avant de pouvoir être retirée ou changer de type. Un déplacement compatible recalcule les positions à partir de l’origine actualisée.

### Utiliser le calcul du backend dans le bureau

Le bureau ouvre le formulaire de racks depuis une zone de stockage enregistrée. Il charge les paramètres de la zone, affiche la prévisualisation renvoyée par le backend et conserve les saisies lors d’un refus. Le rendu utilise le repère du plan et le client asynchrone existants. Un changement de zone ou de paramètres invalide toute prévisualisation antérieure. Le backend recalcule le résultat lors de l’enregistrement.

## Risks / Trade-offs

- Une salle ou un rack oblique peut nécessiter une extension après lecture du plan réel.
- Les écarts constituent des entrées géométriques de simulation. Le futur changement de circulation déterminera les règles de largeur et de croisement à appliquer aux allées.
- Une modification des paramètres peut retirer des positions. Les contraintes liées aux palettes entreront en vigueur avec la gestion effective du stockage.
