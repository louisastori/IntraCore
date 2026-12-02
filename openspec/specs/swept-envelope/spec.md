# swept-envelope Specification

## Purpose

Représenter de façon conservative l’espace traversé par les dimensions du véhicule entre les poses déclarées.

## Requirements

### Requirement: Cover intermediate vehicle footprints
Le moteur SHALL produire un polygone convexe et des bornes par segment de poses. Le polygone SHALL couvrir les empreintes intermédiaires suivant l’interpolation déclarée, avec la marge additionnelle demandée.

#### Scenario: Translation et rotation
- **GIVEN** deux poses et une géométrie à porte-à-faux
- **WHEN** la position et le cap changent entre les poses
- **THEN** les quatre coins de chaque empreinte intermédiaire restent dans l’enveloppe.

### Requirement: Preserve exact straight and static cases
Une translation sans rotation et sans marge SHALL produire l’enveloppe convexe exacte de l’empreinte déplacée. Une pose unique SHALL être prise en charge.

#### Scenario: Chariot à l’arrêt
- **GIVEN** une seule pose
- **WHEN** l’enveloppe est demandée sans marge
- **THEN** ses quatre coins correspondent à ceux de l’empreinte statique.
