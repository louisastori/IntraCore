## Why

Créer un entrepôt demande actuellement de nommer un identifiant technique puis de reporter des coordonnées pour chaque zone. Le bureau doit permettre de partir du nom, des dimensions du bâtiment et du dessin du plan.

## What Changes

- Dans **Créer un site**, demander le nom, la longueur, la largeur et la hauteur en mètres. L’application attribue l’identifiant.
- Prévisualiser un **Plan type** avec l’organisation fournie par l’utilisateur, réception à gauche, stockage au centre, axes de circulation, filmage et expédition à droite. Proposer aussi **Plan vierge**.
- Dans **Modifier le plan**, dessiner et déplacer les zones directement sur le plan. Garder la saisie précise des cotes dans **Réglages avancés**.
- Empêcher les chevauchements pendant l’édition et à l’enregistrement. Autoriser les bords communs et la station de filmage entièrement incluse dans l’expédition.

## Capabilities

### New Capabilities

### Modified Capabilities

- `site-management` — Création guidée et aperçu du plan type.
- `warehouse-layout` — Dessin et déplacement des zones sans saisie de coordonnées.

## Impact

Le parcours réutilise le plan, les racks et les allées v1 ainsi que leur validation dans le backend Python. Le modèle proposé est un point de départ pour la simulation. Les cotes d’exploitation doivent provenir du plan réel. La topologie du modèle suit le croquis transmis et les données s’enregistrent dans les formats déjà utilisés par les sites.
