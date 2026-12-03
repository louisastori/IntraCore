## ADDED Requirements

### Requirement: Guide new site creation without a technical identifier
Le formulaire de création SHALL demander le nom et les dimensions du bâtiment en mètres, accepter la virgule décimale et attribuer l’identifiant automatiquement. Il SHALL proposer le choix entre un plan type et un plan vierge.

#### Scenario: Nouveau site depuis un plan type
- **GIVEN** la personne ouvre **Créer un site** avec un bâtiment compatible
- **WHEN** elle saisit le nom et les trois dimensions
- **THEN** elle peut prévisualiser le plan et créer le site sans saisir d’identifiant ni de coordonnées.
- **THEN** le site s’ouvre avec ses zones, travées, allées et jonctions enregistrées, qui restent accessibles après redémarrage.

#### Scenario: Bâtiment trop petit pour le modèle
- **GIVEN** les dimensions entrées ne permettent pas d’implanter le plan type
- **WHEN** la personne demande l’aperçu
- **THEN** l’application explique le conflit et autorise la création d’un plan vierge avec les mêmes informations.

#### Scenario: Réponse de confirmation perdue
- **GIVEN** le backend a enregistré le site et le bureau a perdu la réponse
- **WHEN** le bureau répète la confirmation du même formulaire
- **THEN** il retrouve le site créé sans ouvrir ni enregistrer un deuxième site.

#### Scenario: Aperçu annulé ou enregistrement incomplet
- **GIVEN** le bureau présente le plan type
- **WHEN** la personne annule ou qu’une écriture échoue
- **THEN** aucun nouveau site n’apparaît dans le catalogue et les sites existants restent accessibles.
