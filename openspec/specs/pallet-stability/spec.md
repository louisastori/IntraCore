# pallet-stability Specification

## Purpose
Évaluer l’appui, la charge transmise et le centre de masse statique d’une palette simulée.

## Requirements

### Requirement: Evaluate support and top loading
Le moteur SHALL rapporter les appuis incomplets et les charges transmises à chaque article. Il SHALL considérer comme inadmissible toute charge positive sur un article dont la capacité est absente ou inférieure.

#### Scenario: Charge répartie sur deux supports
- **GIVEN** deux articles au sol supportant chacun la moitié d’un colis de 8 kg
- **WHEN** la stabilité est évaluée
- **THEN** le rapport attribue 4 kg à chaque support et indique les capacités insuffisantes.

### Requirement: Choose admissible placements when requested
Le placement stable SHALL éviter les configurations que l’évaluation juge inadmissibles et SHALL signaler les colis qu’il ne parvient pas à placer.

#### Scenario: Palette au sol et article fragile
- **GIVEN** un espace permettant uniquement de superposer deux colis et le premier avec une capacité de charge nulle
- **WHEN** le placement stable est demandé
- **THEN** le deuxième reste non placé.
