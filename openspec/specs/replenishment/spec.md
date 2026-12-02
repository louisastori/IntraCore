# replenishment Specification

## Purpose
Rendre une palette de réserve accessible au niveau N0 lorsque le point de prélèvement est vide.

## Requirements

### Requirement: Replenish empty picking slots from eligible reserve
Pour chaque N0 vide et affecté, le backend SHALL exposer une demande et une proposition de réserve compatible si disponible. Un chariot 5 du site SHALL pouvoir exécuter ce transfert atomiquement.

#### Scenario: Approvisionner depuis la réserve de la même travée
- **GIVEN** un N0 vide et deux palettes compatibles en réserve du même SKU, dont une dans cette travée
- **WHEN** le chariot 5 exécute le transfert
- **THEN** la palette de la même travée occupe le N0 et son ancien emplacement est libre.

### Requirement: Leave unavailable replenishment unchanged
Le backend SHALL refuser l’exécution si le N0 contient déjà une palette, si aucune réserve compatible n’existe ou si le véhicule ne convient pas.

#### Scenario: Réserve trop haute
- **GIVEN** un N0 vide et une palette de réserve plus haute que le gabarit du N0
- **WHEN** le transfert est demandé
- **THEN** la rupture reste visible et la palette demeure à son niveau de réserve.
