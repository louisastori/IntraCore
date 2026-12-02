# pallet-inventory Specification

## Purpose
Identifier les palettes monoproduit reçues dans chaque site et connaître leurs quantités disponibles.

## Requirements

### Requirement: Receive single reference pallets independently per site
Une réception SHALL créer une palette identifiée et associée à un seul SKU existant avec une quantité entière positive et des dimensions positives finies. L’inventaire par site SHALL persister.

#### Scenario: Réception d’une palette
- **GIVEN** une référence connue et deux sites
- **WHEN** une palette de cette référence est reçue dans le premier site puis le serveur redémarre
- **THEN** elle est visible avec sa quantité dans le premier site uniquement.

### Requirement: Refuse invalid receipt atomically
Une réception SHALL être refusée si son identifiant existe déjà sur le site, sa quantité est invalide ou son SKU est inconnu.

#### Scenario: Deuxième réception de la même palette
- **GIVEN** une palette déjà enregistrée
- **WHEN** le même identifiant est soumis avec une quantité différente
- **THEN** la quantité de la palette d’origine demeure identique.
