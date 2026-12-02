# Design

## Context

Le moteur d’enveloppes conserve un polygone convexe et des bornes par segment. Les plans et racks exposent les emprises occupées au sol.

## Goals / Non-Goals

**Objectifs.** Comparer les véhicules au même sous-pas et retourner des événements stables.

**Hors périmètre.** Déterminer le véhicule prioritaire, interrompre un équipement réel ou reconstruire un mouvement continu depuis des poses non synchronisées.

## Decisions

- Utiliser d’abord les rectangles englobants, puis projeter les polygones convexes sur les normales de leurs arêtes. Un intervalle strictement séparé exclut la collision. Un contact de bord compte comme une collision. [Méthode des axes séparateurs de David Eberly](https://www.geometrictools.com/Documentation/MethodOfSeparatingAxes.pdf)
- Comparer chaque enveloppe aux obstacles et aux autres véhicules du même sous-pas. Le consommateur prépare des enveloppes synchronisées et inclut les véhicules immobiles.
- Convertir les obstacles, les stations de filmage et les travées en empreintes fixes. Utiliser l’emprise du bâtiment pour signaler les sorties. Émettre au plus un événement par paire et par sous-pas.

## Risks / Trade-offs

- Des enveloppes conservatives d’un même sous-pas peuvent se recouvrir alors que les véhicules traversent cette portion à des instants différents. Des sous-pas plus courts réduisent cette marge.
