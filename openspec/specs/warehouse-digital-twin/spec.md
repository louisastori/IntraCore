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

### Requirement: Discover and play traffic scenarios from the simulation selector
La page **Simuler une commande** SHALL proposer les scénarios de trafic du site actif dans **Scénario**, en plus des options de commande et de démonstration existantes. **Lancer** SHALL afficher le rejeu sous le sélecteur, avec **Rejouer**, **Lecture/Pause** et **Étape suivante**.

#### Scenario: Ouvrir un essai depuis le raccourci Windows
- **GIVEN** la distribution Windows est ouverte avec **Sites de test** et l’un des deux sites de trafic est actif, sans commande enregistrée
- **WHEN** l’utilisateur ouvre **Simuler une commande**, puis clique sur **Lancer**
- **THEN** le scénario du site est proposé et sélectionné par défaut et le plan s’anime dans la même page, avec le jaune pour les 1B, le violet pour les 5 et une alerte rouge pour le mouvement refusé.

#### Scenario: Examiner et rejouer le refus
- **GIVEN** le scénario **Arrêt avant collision** est lancé
- **WHEN** la lecture atteint le premier mouvement refusé
- **THEN** la lecture s’arrête avec la pose et l’alerte visibles, et **Rejouer** repart du premier pas de simulation.

#### Scenario: Changer de site pendant le calcul
- **GIVEN** un rejeu du site **Flotte simultanée** est en cours de chargement
- **WHEN** l’utilisateur sélectionne un autre site avant la réponse
- **THEN** la réponse ne remplace ni la sélection, ni le plan, ni l’alerte du nouveau site.

#### Scenario: Rejouer une commande dans le même écran
- **GIVEN** le site actif comporte des commandes enregistrées
- **WHEN** l’utilisateur sélectionne une de ses commandes ou la **Démonstration embarquée**
- **THEN** la lecture et les contrôles de rejeu existants restent utilisables. Sur un site qui ne possède ni commande ni scénario de trafic, la démonstration est proposée et le sélecteur n’affiche aucun scénario d’un autre site.

### Requirement: Replay timed heading changes on the route map
Le rejeu SHALL afficher les poses horodatées, la destination et le trajet prévu du véhicule. Les poses intermédiaires SHALL suivre le mouvement validé par le moteur, y compris dans les virages et en marche arrière. La lecture SHALL conserver la pose au moment d’un refus et rendre l’alerte visible.

#### Scenario: Suivre un changement de cap en lecture pas à pas
- **GIVEN** un rejeu contenant un virage pour joindre deux segments perpendiculaires
- **WHEN** l’utilisateur avance étape par étape pendant le virage
- **THEN** les poses successives montrent une translation sur un arc et un cap intermédiaire, avec la destination toujours indiquée sur le plan.

#### Scenario: Rejouer une simulation antérieure
- **GIVEN** un rapport au format antérieur qui contient un chemin sans poses horodatées
- **WHEN** l’utilisateur le rejoue
- **THEN** le rapport reste lisible et ses événements, son chemin et ses statistiques sont toujours affichés.

### Requirement: Replay a reverse pallet placement into a marked dispatch bay
Lorsqu’un quai d’expédition possède des emplacements marqués, la simulation de commande SHALL choisir un emplacement libre et accessible. Le rejeu SHALL montrer l’approche, l’alignement, le recul jusqu’au repère et le dépôt à l’arrêt. La confirmation d’expédition SHALL attendre la réussite du dépôt.

#### Scenario: Dépôt en marche arrière dans un emplacement libre
- **GIVEN** une palette prête à expédier et un quai équipé d’un emplacement libre avec accès dégagé
- **WHEN** la simulation exécute l’expédition
- **THEN** la cible désigne l’emplacement, le recul est visible entre les repères sans retournement du chariot au changement de sens et le dépôt est confirmé à l’arrêt sur la pose de service validée.

#### Scenario: Aucun emplacement compatible accessible
- **GIVEN** un quai aménagé dont tous les emplacements sont occupés ou inaccessibles pour le gabarit du chariot et de la palette
- **WHEN** la simulation tente de terminer la commande
- **THEN** le rapport indique le blocage à l’expédition et ne comptabilise aucun dépôt ou départ réussi.

#### Scenario: Commande vers un quai sans emplacement marqué
- **GIVEN** un site compatible avec la simulation et dont le quai ne possède aucun emplacement marqué
- **WHEN** l’utilisateur simule une commande
- **THEN** la destination et le résultat d’expédition existants restent disponibles.
