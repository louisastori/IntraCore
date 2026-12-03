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

### Requirement: Simulate a stored site order with backend-derived defaults
Le backend SHALL simuler une commande enregistrée d’un site en dérivant de façon déterministe ses paramètres depuis l’état du site, sans modifier les fichiers persistés. Il SHALL renvoyer HTTP 404 pour un site ou une commande introuvable et HTTP 409 en cas de site incomplet ou de dépassement de capacité.

#### Scenario: Simulation réussie d’une commande du site sélectionné
- **GIVEN** un site enregistré doté d’une réception, d’un filmage, d’une expédition, de racks affectés, d’allées connectées, de palettes en stock et d’une commande servable
- **WHEN** le client demande la simulation par défaut de cette commande
- **THEN** le backend retourne HTTP 200 avec un rapport `TwinReplay` contenant les phases réalisées, les trajectoires, les segments du bras simulé et les statistiques exactes, sans modifier le stock ni les prélèvements persistés.

#### Scenario: Commande bloquée par rupture de stock
- **GIVEN** un site complet contenant une commande dont un SKU n’a aucune palette disponible au N0 ni en réserve
- **WHEN** le client demande la simulation par défaut de cette commande
- **THEN** le backend retourne HTTP 200 avec `blocked` renseigné sur l’étape bloquante et `dispatched_orders` égal à `0`.

#### Scenario: Site incomplet ou commande dépassant la capacité palette
- **GIVEN** un site sans zone d’expédition ou sans allée interne, ou une commande excédant la limite de 256 unités sur une palette
- **WHEN** le client demande la simulation par défaut de cette commande
- **THEN** le backend retourne HTTP 409 avec un message explicite en français sans écrire sur disque.

### Requirement: Select and replay site orders from the Windows desktop
La fenêtre **Simulation de commande** du bureau Windows SHALL lister les commandes du site sélectionné (source backend) ainsi que la démonstration embarquée. Elle SHALL exécuter le rejeu hors du thread de rendu, afficher le rapport complet et ignorer toute réponse périmée après changement de site ou de sélection.

#### Scenario: Rejeu d’une commande du site depuis le bureau
- **GIVEN** le backend connecté avec un site sélectionné contenant plusieurs commandes enregistrées
- **WHEN** l’utilisateur ouvre **Simuler une commande**, sélectionne une commande du site et lance la simulation
- **THEN** le bureau rejoue cette commande avec les contrôles **Rejouer**, **Lecture/Pause**, **Étape suivante** et le curseur temporel.

#### Scenario: Site sans commande enregistrée
- **GIVEN** un site sélectionné qui ne possède aucune commande enregistrée
- **WHEN** l’utilisateur ouvre **Simuler une commande**
- **THEN** le bureau indique qu’aucune commande n’est disponible pour ce site et laisse l’option **Démonstration embarquée** immédiatement utilisable.
