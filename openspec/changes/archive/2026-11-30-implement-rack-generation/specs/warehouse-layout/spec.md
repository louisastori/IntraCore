# Warehouse Layout

## ADDED Requirements

### Requirement: Protect configured rack placements when editing the plan
Une modification du plan ou des dimensions du site SHALL vérifier les configurations de racks enregistrées. Une zone configurée SHALL conserver son identifiant et son type tant que sa configuration est présente.

#### Scenario: Déplacement compatible
- **GIVEN** une zone et une configuration enregistrées
- **WHEN** la zone est déplacée de 2 m suivant X sans provoquer de dépassement ni de recouvrement
- **THEN** les travées sont décalées de 2 m et conservent leurs identifiants.

#### Scenario: Zone configurée supprimée
- **GIVEN** une zone avec une configuration enregistrée
- **WHEN** l’utilisateur tente de supprimer cette zone avant de retirer la configuration
- **THEN** le backend retourne HTTP `409` et garde le plan et la configuration.

#### Scenario: Bâtiment devenu trop bas
- **GIVEN** une configuration dont le niveau supérieur est à 2,8 m
- **WHEN** l’utilisateur réduit la hauteur du bâtiment à 2,7 m
- **THEN** le backend retourne HTTP `409` et conserve les dimensions précédentes.
