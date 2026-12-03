## ADDED Requirements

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
