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
