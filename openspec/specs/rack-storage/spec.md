# rack-storage Specification

## Purpose
Affecter des références par travée dans une allée et suivre le niveau réellement occupé par chaque palette.

## Requirements

### Requirement: Store distinct product references along an aisle
Le backend SHALL définir une référence par travée, avec des travées adjacentes indépendantes. Chaque niveau SHALL pouvoir accueillir au plus une palette du SKU affecté et de dimensions compatibles. Le stockage et le retrait SHALL être réservés à un chariot 5 du site.

#### Scenario: Une allée avec cent références
- **GIVEN** une rangée de cent travées N0 et N1, et cent SKU avec leurs palettes
- **WHEN** on affecte chaque travée à un SKU puis on place sa palette au N1
- **THEN** les cent SKU sont visibles avec leurs palettes en réserve et les N0 libres.

### Requirement: Preserve valid locations across layout edits
Les refus de placement SHALL conserver l’état précédent. Les changements géométriques du site SHALL conserver les travées affectées et les niveaux occupés avec une enveloppe compatible.

#### Scenario: Retrait d’une travée affectée
- **GIVEN** un N1 occupé dans une travée affectée
- **WHEN** la configuration des racks retire cette travée
- **THEN** l’API refuse et le stock demeure accessible.
