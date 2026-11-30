# windows-standalone Specification

## Purpose

Permettre de lancer le bureau et le backend IntraCore depuis un dossier Windows x64 autonome.

## Requirements

### Requirement: Standalone Windows startup
Le dossier Windows x64 SHALL inclure `IntraCore.exe`, le backend et leurs dépendances d’exécution. L’ouverture du bureau SHALL lancer le backend inclus sans installation de Python, uv ou Rust sur le poste utilisateur.

#### Scenario: Démarrer depuis le dossier extrait
- **GIVEN** le dossier autonome a été extrait sur Windows x64
- **WHEN** l’utilisateur ouvre `IntraCore.exe` depuis ce dossier
- **THEN** le bureau affiche la démonstration et se connecte au backend embarqué sur la boucle locale.

### Requirement: Packaged backend lifecycle
Le backend embarqué SHALL utiliser un port libre réservé sur la boucle locale. Sa durée de vie SHALL suivre la fermeture normale de la fenêtre qui l’a lancé.

#### Scenario: Application locale déjà démarrée
- **GIVEN** un autre processus écoute sur le port de développement `8000`
- **WHEN** l’utilisateur ouvre la version autonome et ferme sa fenêtre
- **THEN** elle utilise son propre port et termine uniquement le backend qu’elle a démarré.

#### Scenario: Backend embarqué indisponible
- **GIVEN** le backend inclus ne répond pas
- **WHEN** l’utilisateur ouvre le bureau
- **THEN** la démonstration reste affichée et la connexion est indiquée comme indisponible.
