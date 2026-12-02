# Warehouse Racks

## ADDED Requirements

### Requirement: Keep aisle space clear when configuring racks
Le backend SHALL refuser une configuration de racks dont une travée recouvre une allée déjà enregistrée. Le bureau SHALL afficher les empreintes des travées enregistrées en vert.

#### Scenario: Rangée déplacée vers une allée enregistrée
- **GIVEN** une allée enregistrée et une rangée de travées visibles en vert à côté de cette allée
- **WHEN** un changement de décalage place une travée dans l’emprise de l’allée
- **THEN** le changement de racks est refusé et l’implantation précédente est conservée.
