# warehouse-digital-twin Specification

## Purpose
Rejouer les six étapes de préparation d’une commande et mesurer ce que la simulation a effectivement réalisé.

## Requirements

### Requirement: Simulate an order from receipt through dispatch
Le backend SHALL rejouer une commande depuis la réception jusqu’à l’expédition, calculer les trajets et la portée, valider la palettisation et produire des événements horodatés et des statistiques reproductibles.

#### Scenario: Commande servie depuis la réserve
- **GIVEN** une palette réceptionnée, une réserve compatible et un N0 vide dans la démonstration
- **WHEN** la simulation est exécutée
- **THEN** le rapport contient la réception, le stockage, le réapprovisionnement, le prélèvement, le filmage et l’expédition, et le nombre exact d’articles servis.

### Requirement: Stop unfulfillable orders and preserve site data
Une rupture, un stockage invalide, une prise inaccessible ou une palette inadmissible SHALL interrompre la commande sans la déclarer expédiée. L’exécution SHALL conserver les données enregistrées.

#### Scenario: Palette de préparation trop petite
- **GIVEN** une commande qui dépasse la palette autorisée
- **WHEN** le scénario est exécuté
- **THEN** le rapport indique l’étape bloquante et aucune expédition.

### Requirement: Replay demonstration on the standalone desktop
Le bureau Windows SHALL exécuter la démonstration et afficher les événements, les zones du plan, le stock et les statistiques dans une vue rejouable.

#### Scenario: Démonstration sur un poste autonome
- **GIVEN** le ZIP Windows extrait et le backend local connecté
- **WHEN** l’utilisateur active Simuler une commande
- **THEN** il peut consulter et rejouer le scénario depuis le bureau.
