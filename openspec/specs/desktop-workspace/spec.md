# desktop-workspace Specification

## Purpose

Donner à l’utilisateur un point d’entrée Windows qui affiche une démonstration de supervision et permet de parcourir les données de sites et de flotte.

## Requirements

### Requirement: Visible demo on launch
Le bureau SHALL ouvrir la vue de supervision sur un site fictif prédéfini. Cette vue SHALL rester utilisable lorsque le backend local est arrêté.

#### Scenario: Premier lancement en mode démo
- **GIVEN** le backend est arrêté
- **WHEN** l’utilisateur ouvre `IntraCore.exe`
- **THEN** la fenêtre affiche le site de démonstration et ses chariots sur un plan 2D, avec un indicateur de connexion.

### Requirement: Browse sites and vehicles
Le bureau SHALL permettre de choisir un site et d’inspecter une pose de véhicule du site sélectionné.

#### Scenario: Changement de site
- **GIVEN** la démonstration présente plusieurs sites
- **WHEN** l’utilisateur sélectionne un autre site
- **THEN** le plan, les dimensions et la liste des véhicules correspondent au nouveau site.

### Requirement: Read backend data
Le bureau SHALL permettre de choisir les données du backend séparément de la démonstration. Le réseau SHALL rester hors du thread de rendu et le bureau SHALL signaler l’absence de données ou la perte de connexion.

#### Scenario: Source backend vide
- **GIVEN** le backend a envoyé un instantané sans site
- **WHEN** l’utilisateur choisit la source backend
- **THEN** le bureau indique que cette source ne contient aucun site et permet de revenir à la démonstration.

### Requirement: Open site actions in the main window

Le bureau SHALL afficher une page centrale active par action du panneau **Sites** dans la fenêtre principale. La colonne **Sites**, la source des données et l’état de connexion SHALL rester accessibles. **Vue d’ensemble** SHALL ramener au plan et à la flotte du site sélectionné.

#### Scenario: Ouvrir les actions du site dans la zone centrale

- **GIVEN** un site sélectionné et les données nécessaires aux actions disponibles
- **WHEN** la personne choisit successivement **Créer un site**, **Modifier le site**, **Modifier le plan**, **Configurer les racks**, **Configurer les allées**, **Vérifier le plan**, **Superviser la simulation** et **Simuler une commande**
- **THEN** chaque action affiche son écran au centre et remplace l’écran précédent, dans la même fenêtre Windows et sans empiler de panneau flottant.

#### Scenario: Revenir au plan après consultation

- **GIVEN** la page **Vérifier le plan** ouverte pour un site
- **WHEN** la personne choisit **Vue d’ensemble**
- **THEN** le plan et la flotte du même site reviennent au centre et la navigation indique la page active.

#### Scenario: Action indisponible hors connexion

- **GIVEN** un site affiché en mode démonstration et un backend indisponible
- **WHEN** la personne consulte la colonne **Sites**
- **THEN** la vue d’ensemble reste accessible et les actions qui exigent le backend conservent leurs conditions d’accès.

### Requirement: Preserve drafts across navigation decisions

Si une modification non enregistrée existe, le bureau SHALL demander dans la page de l’enregistrer, de l’abandonner ou de rester avant tout changement de page, de site ou de source. L’enregistrement SHALL être confirmé avant de quitter la page. Un échec SHALL conserver le brouillon et afficher l’erreur.

#### Scenario: Quitter un plan modifié

- **GIVEN** un brouillon de plan modifié
- **WHEN** la personne sélectionne **Configurer les allées**
- **THEN** le bureau garde le plan au centre et demande une décision. Choisir de rester conserve le brouillon. Choisir de l’abandonner ouvre les allées sans enregistrer le plan.

#### Scenario: Échec d’enregistrement pendant une transition

- **GIVEN** un brouillon de site modifié, un autre site demandé et un backend qui refuse l’enregistrement
- **WHEN** la personne choisit d’enregistrer avant de changer de site
- **THEN** la page d’édition du premier site reste ouverte avec les champs saisis et l’erreur.

### Requirement: Keep the selected page and site during asynchronous loads

Une réponse asynchrone SHALL actualiser uniquement le contenu correspondant à la demande et au site concernés. La sélection de la page centrale SHALL rester sous le contrôle de l’utilisateur.

#### Scenario: Un résultat arrive après un changement de page

- **GIVEN** une vérification de site en cours de chargement
- **WHEN** la personne ouvre la simulation et que le résultat de la vérification arrive ensuite
- **THEN** la simulation reste affichée et le résultat de vérification ne remplace pas sa page.
