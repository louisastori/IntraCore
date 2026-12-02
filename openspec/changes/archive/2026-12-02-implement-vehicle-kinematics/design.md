# Design

## Context

La pose v1 expose une position plane et un cap en radians. Les profils constructeur documentent des cotes nominales. Le rayon extérieur Wa du tableau ne donne pas directement le rayon de courbure au point de référence choisi pour le moteur.

## Goals / Non-Goals

**Objectifs.** Intégrer un déplacement de durée finie, contrôler la commande selon la charge et calculer la géométrie orientée du chariot.

**Hors périmètre.** Glissement, inertie, accélération, variation de braquage pendant un pas, collisions, contraintes d’allée et manœuvres automatiques.

## Decisions

### Définir les paramètres et le point de référence

La pose représente le centre de l’essieu fixe. Le cap vise l’avant du chariot et croît dans le sens trigonométrique. La géométrie décrit l’essieu directeur, l’empattement, la largeur et les deux porte-à-faux mesurés depuis les essieux. Une conversion depuis le catalogue exige ces cotes explicites. Le profil de mouvement contient des limites de vitesse avant et arrière et de braquage au sol, distinctes pour le véhicule à vide et en charge.

### Intégrer une commande constante

La commande donne une vitesse longitudinale signée et un braquage signé. Avec un essieu directeur avant, la courbure au point de référence vaut `tan(braquage) / empattement`. Avec un essieu arrière, le signe s’inverse. Pour une vitesse et un braquage constants, intégrer l’arc exactement à l’aide du cap médian et du sinus cardinal. Le cas de courbure nulle produit un segment droit. Ramener le cap dans l’intervalle `[-π, π[`. Refuser une durée négative, des données non finies et des commandes qui dépassent les limites renseignées. [Modèle de voiture cinématique de LaValle, chapitre 13](https://msl.cs.uiuc.edu/~lavalle/planning/ch13.pdf)

### Exposer l’emprise

Former quatre coins dans le repère du véhicule. Les abscisses extrêmes dépendent de l’emplacement de l’essieu fixe, de l’empattement et des porte-à-faux. Les ordonnées valent la demi-largeur de part et d’autre de l’axe longitudinal. Faire pivoter et translater les coins avec la pose v1. Le moteur reste indépendant des routes REST et du bureau.

## Risks / Trade-offs

- Le rectangle représente la géométrie déclarée pour la simulation. Les limites et dimensions réelles restent à renseigner pour chaque variante.
- Les performances nominales du catalogue et le rayon extérieur Wa restent des données constructeur. Les limites de braquage de l’essieu sont des entrées séparées.
