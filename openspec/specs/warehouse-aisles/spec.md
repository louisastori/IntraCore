# warehouse-aisles Specification

## Purpose

Configurer et conserver les couloirs de circulation d’un site, avec leurs deux voies virtuelles et les jonctions issues de la géométrie du plan.

## Requirements

### Requirement: Generate metric aisle footprints and lanes
Le backend SHALL générer l’emprise rectangulaire de chaque axe principal ou allée interne à partir de deux extrémités alignées sur X ou Y et d’une largeur positive en mètres. Chaque allée SHALL fournir deux voies de même largeur, avec des identifiants stables. Le backend SHALL rejeter les identifiants en double, les axes obliques ou de longueur nulle et les cotes non finies.

#### Scenario: Allée interne horizontale
- **GIVEN** une allée de largeur 2 m dont les extrémités sont (5 m, 8 m) et (12 m, 8 m)
- **WHEN** le backend calcule le réseau
- **THEN** l’emprise couvre X de 5 m à 12 m et Y de 7 m à 9 m, avec deux voies larges de 1 m.
- **WHEN** l’ordre des extrémités est inversé
- **THEN** l’emprise, les positions des voies et leurs identifiants restent inchangés.

### Requirement: Compute orthogonal junctions
Le backend SHALL créer une jonction pour chaque paire d’allées perpendiculaires dont les emprises partagent une surface ou un bord de longueur positive où débouche l’une des allées. L’identifiant SHALL rester identique quand l’ordre de saisie change. Une paire dont les emprises se touchent seulement par un coin SHALL rester sans jonction.

#### Scenario: Débouché sur les deux axes principaux
- **GIVEN** une allée interne horizontale dont chaque extrémité touche un bord d’un axe principal vertical
- **WHEN** le backend calcule le réseau
- **THEN** il renvoie deux jonctions distinctes, chacune associant cette allée à l’axe principal qu’elle rejoint.

#### Scenario: Croisement au milieu de deux allées
- **GIVEN** deux allées perpendiculaires dont les emprises se recouvrent
- **WHEN** le réseau est calculé dans les deux ordres de saisie
- **THEN** les deux calculs renvoient le même identifiant de jonction et le même rectangle de recouvrement.

### Requirement: Validate geometry before saving aisles
Le backend SHALL refuser une allée hors du site ou recouvrant une travée, un obstacle, une zone de réception ou d’expédition, une station de filmage ou une allée parallèle. Un contact de bord avec ces emprises SHALL être autorisé. Une allée SHALL pouvoir se trouver dans l’emprise d’une zone de stockage si elle reste en dehors des travées.

#### Scenario: Couloir entre des travées
- **GIVEN** deux rangées de travées avec un espace libre au sein d’une même zone de stockage
- **WHEN** une allée est configurée dans cet espace sans chevauchement de travée
- **THEN** son emprise est acceptée.
- **WHEN** l’allée est élargie jusqu’à recouvrir une travée
- **THEN** le changement est refusé et le réseau enregistré demeure accessible.

### Requirement: Preview and retain aisles for each site
Le bureau SHALL permettre d’ajouter, d’éditer, de supprimer et de prévisualiser les allées d’un site avant enregistrement. Il SHALL distinguer les axes principaux en rouge des allées internes en anthracite sur le plan. Le réseau enregistré SHALL rester accessible pour le même site après redémarrage.

#### Scenario: Prévisualiser les couloirs du plan
- **GIVEN** un site ouvert dans le bureau
- **WHEN** l’utilisateur prévisualise un axe principal et une allée interne
- **THEN** les deux types apparaissent dans leur couleur et l’état enregistré reste inchangé.
- **WHEN** l’utilisateur les enregistre et redémarre le bureau
- **THEN** les mêmes couloirs et jonctions réapparaissent sur le site concerné.
