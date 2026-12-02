# store-orders Specification

## Purpose
Enregistrer les demandes des magasins par site et les lignes d’articles à préparer.

## Requirements

### Requirement: Save independent store orders
Le backend SHALL enregistrer une commande pour un magasin avec des quantités positives de références connues. Il SHALL continuer à la restituer après redémarrage uniquement dans le site d’origine.

#### Scenario: Commande avec deux références
- **GIVEN** deux articles au catalogue
- **WHEN** une commande les demande et le service redémarre
- **THEN** les références et quantités restent accessibles sur le même site.

### Requirement: Preserve existing orders after rejected requests
Un identifiant de commande en double, un SKU inconnu, une ligne dupliquée ou une quantité invalide SHALL être refusé sans modifier la commande précédente.

#### Scenario: Ligne dupliquée
- **GIVEN** une commande dont deux lignes demandent le même SKU
- **WHEN** sa création est demandée
- **THEN** le serveur ne crée pas de commande.
