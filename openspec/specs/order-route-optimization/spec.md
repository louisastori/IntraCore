# order-route-optimization Specification

## Purpose
Préparer une séquence de prélèvement compatible avec le serpent et le placement de la commande.

## Requirements

### Requirement: Plan useful stops along admissible directed paths
Le backend SHALL orienter ses trajets selon la politique 1B, choisir les emplacements N0 utiles et indiquer les quantités non couvertes. La proposition SHALL conserver le stock.

#### Scenario: Deux travées dans une allée à sens positif
- **GIVEN** deux articles disponibles dans la même allée et un départ en amont
- **WHEN** la commande est planifiée
- **THEN** les arrêts suivent le sens positif et les unités proposées correspondent aux quantités disponibles.

### Requirement: Plan stable packing in visit order
Le backend SHALL appliquer la palettisation stable dans l’ordre demandé par l’itinéraire et identifier les unités proposées qui ne rentrent pas.

#### Scenario: Deux unités et une seule place
- **GIVEN** une tournée de deux unités et une palette qui n’en accepte qu’une
- **WHEN** la préparation est calculée
- **THEN** une unité est placée et l’autre reste explicitement non placée.
