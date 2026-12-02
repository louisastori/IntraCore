# vehicle-kinematics Specification

## Purpose

Calculer la pose et l’emprise d’un véhicule à partir de sa géométrie et d’une commande de mouvement explicitement bornée.

## Requirements

### Requirement: Integrate a constant command deterministically
Le moteur SHALL calculer la translation et la rotation d’une pose v1 à partir d’une durée, d’une vitesse signée et d’un braquage. Le moteur SHALL prendre en charge les essieux directeurs avant et arrière.

#### Scenario: Droite et arc
- **GIVEN** une pose initiale à l’origine et un véhicule configuré
- **WHEN** le véhicule avance de 2 m avec un braquage nul
- **THEN** le résultat est (2 m, 0 m) avec un cap inchangé.
- **WHEN** la même distance est parcourue avec une courbure positive et un essieu directeur avant
- **THEN** le cap augmente selon l’arc. Avec un essieu arrière et le même braquage, son signe s’inverse.

### Requirement: Enforce declared limits by load condition
Le moteur SHALL valider la commande à partir des limites configurées pour l’état à vide ou en charge. La configuration SHALL rejeter tout empattement non positif, cote non finie ou limite de braquage atteignant π/2.

#### Scenario: Vitesse dépassée en charge
- **GIVEN** une vitesse autorisée à vide et supérieure à la limite du profil en charge
- **WHEN** elle est demandée pour le véhicule en charge
- **THEN** le moteur refuse la commande et ne produit pas de nouvelle pose.

### Requirement: Build an oriented footprint from explicit dimensions
Le moteur SHALL calculer quatre coins à partir de l’essieu de référence, de la largeur, de l’empattement, des porte-à-faux et du cap. Une conversion depuis le catalogue SHALL signaler les cotes structurelles manquantes.

#### Scenario: Rotation et changement d’essieu directeur
- **GIVEN** deux véhicules aux mêmes dimensions et dont les essieux directeurs sont différents
- **WHEN** leurs empreintes sont calculées pour le même cap
- **THEN** les quatre coins de chaque rectangle tiennent compte de l’essieu fixe correspondant.
