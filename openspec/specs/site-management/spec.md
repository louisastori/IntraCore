# site-management Specification

## Purpose

Permettre de créer plusieurs entrepôts et de retrouver les dimensions et les noms modifiés après un redémarrage local.

## Requirements

### Requirement: Seed editable demonstration
Un espace local neuf SHALL ouvrir la configuration de démonstration. L’édition de ce site SHALL garder son identifiant et ses chariots pendant l’enregistrement des nouvelles dimensions.

#### Scenario: Modifier directement la démonstration
- **GIVEN** le site de démonstration est sélectionné et le backend est connecté
- **WHEN** l’utilisateur enregistre un nouveau nom ou des dimensions valides
- **THEN** le plan affiche les données modifiées pour le même site et le redémarrage les conserve.

### Requirement: Create and read configured sites
Le backend SHALL exposer la liste des sites et accepter un site valide dont l’identifiant est unique.

#### Scenario: Ajouter un deuxième entrepôt
- **GIVEN** le catalogue contient le site de démonstration
- **WHEN** l’utilisateur crée un site avec un autre identifiant
- **THEN** le nouveau site rejoint le catalogue, apparaît dans le bureau et reste disponible après redémarrage.

#### Scenario: Identifiant déjà utilisé
- **GIVEN** le catalogue contient un identifiant donné
- **WHEN** un nouveau site est créé avec le même identifiant
- **THEN** l’API retourne HTTP `409` et conserve le catalogue précédent.

### Requirement: Validate edits before committing
Le backend SHALL valider les champs et sauvegarder le nouvel état avant de le publier. Le bureau SHALL signaler un refus et conserver les champs saisis.

#### Scenario: Dimension invalide
- **GIVEN** un site dont les dimensions sont valides
- **WHEN** une édition soumet une longueur inférieure ou égale à zéro
- **THEN** l’API retourne HTTP `422` et l’ancien état reste disponible.

#### Scenario: Enregistrement indisponible
- **GIVEN** un site existant et un stockage indisponible
- **WHEN** une modification valide est soumise au backend
- **THEN** l’API signale l’erreur et l’état publié reste celui d’avant la modification.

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
